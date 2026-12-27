"""Chat with the bank agents in the terminal. All data is invented.

    python main.py --seed   first time: store the rules in shared memory, then chat
    python main.py          chat
"""
import asyncio
import os
import sys
from pathlib import Path

from langchain_core.messages import AIMessage, HumanMessage
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

from agents.team import handle, perform
from bank import Bank
from memory import Meko
from rules import RULES
from telemetry import as_text, start, step

ROOT = Path(__file__).parent


def load_env() -> None:
    for line in (ROOT / ".env").read_text().splitlines():
        key, sep, value = line.partition("=")
        if sep and value.strip():
            os.environ.setdefault(key.strip(), value.strip())


def describe(action: dict) -> str:
    if action["name"] == "send_bizum":
        return f"send a Bizum of {float(action['amount']):.2f} EUR to {action['phone']}"
    return f"record a loan request of {float(action['amount']):.2f} EUR ({action['purpose']})"


async def chat(memory: Meko) -> None:
    bank, history = Bank(), []
    while True:
        message = input("\nYou: ").strip()
        if message.lower() in {"", "exit"}:
            return await show_learned(memory)
        answer = await turn(message, bank, memory, history)
        history += [HumanMessage(message), AIMessage(answer)]


async def show_learned(memory: Meko) -> None:
    """Meko extracts memories on its own, some seconds after each turn: the latest ones may not be there yet."""
    with step("memory learned", **{"gen_ai.conversation.id": memory.conversation_id}) as span:
        learned = [m for m in await memory.everything() if m not in RULES]
        span.set_attribute("output.value", as_text(learned))
    print("\nWhat Meko remembers besides the rules:")
    for text in learned or ["(nothing yet)"]:
        print(f"  - {text}")


async def turn(message: str, bank: Bank, memory: Meko, history: list) -> str:
    """One customer message is one trace: everything below hangs from this span."""
    with step("turn", **{"gen_ai.conversation.id": memory.conversation_id, "input.value": message, "memory.backend": "meko"}) as span:
        trace = await handle(message, bank, memory, history)
        print(f"  [agent: {trace['agent']} | memories used: {len(trace['memories'])}]")
        for remembered in trace["memories"]:
            print(f"    - {remembered}")
        answer = trace["answer"]
        if trace["action"]:
            with step("customer confirmation", **{"input.value": describe(trace["action"])}) as waiting:
                yes = input(f"  Confirm: {describe(trace['action'])}? (y/n) ").strip().lower() == "y"
                waiting.set_attribute("output.value", "yes" if yes else "no")
            answer = f"{answer} {perform(trace['action'], bank, yes)}".strip()
        span.set_attribute("output.value", answer)
        print(f"Bank: {answer}")
        await memory.remember_turn(message, answer)
        return answer


async def main() -> None:
    load_env()
    start()
    missing = [k for k in ("ANTHROPIC_API_KEY", "MEKO_API_KEY", "MEKO_DATAPACK_ID") if not os.environ.get(k)]
    if missing:
        raise SystemExit(f"Missing in .env: {', '.join(missing)}")
    headers = {"Authorization": f"Bearer {os.environ['MEKO_API_KEY']}"}
    async with streamablehttp_client("https://mcp.mekodata.ai/mcp", headers=headers) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            memory = Meko(session, os.environ["MEKO_DATAPACK_ID"])
            await memory.start()
            if "--seed" in sys.argv:
                for rule in RULES:
                    await memory.add(rule)
            await chat(memory)


if __name__ == "__main__":
    asyncio.run(main())
