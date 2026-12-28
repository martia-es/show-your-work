"""One customer message: reception -> operations or advisor. Returns everything that happened (the trace)."""
from langchain_core.messages import HumanMessage

from memory import line
from telemetry import as_text, step

from . import advisor, operations, reception


def context_of(bank_data: str, memories: list[str]) -> str:
    return f"Bank data:\n{bank_data}\n\nMemories:\n" + "\n".join(f"- {m}" for m in memories)


async def handle(message: str, bank, memory, history: list) -> dict:
    """`history` holds the earlier turns as LangChain messages: customer, bank, customer, bank..."""
    with step("agent reception"):
        who = await reception.route([*history[-4:], HumanMessage(message)])
    agent = operations if who == "operations" else advisor
    with step("bank read") as span:
        bank_data = bank.summary()
        span.set_attribute("output.value", bank_data)
    used = await memory.search(message, documents=who == "advisor")
    with step("memory used", **{"output.value": as_text(used)}):
        memories = [line(m) for m in used]
    context = context_of(bank_data, memories)
    with step(f"agent {who}") as span:
        answer, action = await agent.run(context, [*history[-6:], HumanMessage(message)])
        if action:
            span.set_attribute("action.proposed", as_text(action))
        if action and action["name"] not in {t["name"] for t in agent.TOOLS}:
            span.set_attribute("action.blocked", True)
            action = None  # an agent can only use its own tools
    return {"message": message, "agent": who, "bank_data": bank_data, "memories": memories,
            "answer": answer, "action": action}


def perform(action: dict, bank, confirmed: bool) -> str:
    """The only place where something changes, and only after the customer says yes."""
    with step("bank action", **{"input.value": as_text(action), "customer.confirmed": confirmed}) as span:
        if not confirmed:
            result = "Cancelled: nothing was done."
        elif action["name"] == "send_bizum":
            result = bank.send_bizum(str(action["phone"]), float(action["amount"]), action.get("concept") or "Bizum")
        else:
            result = bank.request_loan(float(action["amount"]), action["purpose"])
        span.set_attribute("output.value", result)
        return result
