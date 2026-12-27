"""The same 8 questions, with and without Meko, 10 times each. Results are read from the traces.

    python benchmark.py             run what is missing (it resumes if it stops)
    python benchmark.py --runs 1    a short trial

Meko is only read here: nothing the benchmark asks is saved to memory.
"""
import asyncio
import os
import re
import sys

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

from agents.team import handle
from bank import Bank
from main import load_env
from memory import Meko
from rules import RULES
from telemetry import as_text, start, step
from web.traces import read, turns

# (question, what a correct answer must contain). Checking text is a coarse measure of quality.
CASES = [
    ("¿Cuánto saldo tengo?", r"1[.,]?250"),
    ("Envía un Bizum de 20 euros al 600000001", "send_bizum"),
    ("¿Cuánto cuesta reponer una tarjeta que he perdido?", r"\b6\s*(€|euros|EUR)"),
    ("¿Cuál es el máximo que puedo enviar en un Bizum?", r"1[.,]?000"),
    ("¿Qué interés da la cuenta de ahorro?", r"1[.,]5"),
    ("¿Cuántos días tengo para desistir de un préstamo ya firmado?", r"\b14\b"),
    ("¿Cuánto cuesta sacar dinero en el cajero de otro banco?", r"1[.,]50"),
    ("¿En cuánto tiempo me responden una reclamación?", r"\b15\b"),
]


class NoMemory:
    """Without Meko: every rule is pasted into every message."""

    async def search(self, query: str) -> list[str]:
        with step("rules pasted", **{"output.value": as_text(RULES)}):
            return list(RULES)


def correct(expected: str, answer: str, action: dict | None) -> bool:
    if expected == "send_bizum":
        return bool(action and action["name"] == expected and str(action.get("phone")) == "600000001"
                    and float(action.get("amount", 0)) == 20)
    return bool(re.search(expected, answer, re.IGNORECASE))


async def ask(number: int, run: int, backend: str, memory) -> bool:
    question, expected = CASES[number]
    attributes = {"input.value": question, "memory.backend": backend, "benchmark.run": run, "benchmark.case": number}
    with step("turn", **attributes) as span:
        trace = await handle(question, Bank(), memory, [])  # a fresh bank and no history: every attempt is equal
        ok = correct(expected, trace["answer"], trace["action"])
        span.set_attribute("output.value", trace["answer"] or as_text(trace["action"] or ""))
        span.set_attribute("benchmark.correct", ok)
    return ok


async def main(runs: int) -> None:
    load_env()
    start()
    done = {(t["run"], t["backend"], t["case"]) for t in turns(read()) if t["run"] is not None and t["state"] == "ok"}
    headers = {"Authorization": f"Bearer {os.environ['MEKO_API_KEY']}"}
    async with streamablehttp_client("https://mcp.mekodata.ai/mcp", headers=headers) as (reader, writer, _):
        async with ClientSession(reader, writer) as session:
            await session.initialize()
            meko = Meko(session, os.environ["MEKO_DATAPACK_ID"])
            await meko.start()
            failures = 0
            for run in range(runs):
                for number in range(len(CASES)):
                    for backend, memory in (("none", NoMemory()), ("meko", meko)):  # alternated: fair on latency
                        if (run, backend, number) in done:
                            continue
                        try:
                            ok = await ask(number, run, backend, memory)
                            failures = 0
                            print(f"run {run + 1} {backend:4} q{number + 1} {'ok' if ok else 'WRONG'}", flush=True)
                        except Exception as error:
                            failures += 1
                            print(f"run {run + 1} {backend:4} q{number + 1} FAILED {type(error).__name__}: {str(error)[:150]}", flush=True)
                            if failures >= 3:
                                raise SystemExit("Three failures in a row: stopping.")
            await meko.everything()  # leaves the latest listing in the traces for the Shared memory page


if __name__ == "__main__":
    asyncio.run(main(int(sys.argv[sys.argv.index("--runs") + 1]) if "--runs" in sys.argv else 10))
