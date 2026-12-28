"""Everything the dashboard writes or tries out. Each one leaves its own trace."""
import asyncio
import hashlib
import json
from datetime import date
from pathlib import Path

import replay
from memory import EMPLOYEE, connect, starts
from telemetry import as_text, step

from .traces import corrections, held_by_meko, read, recorded

REPORTS = Path(__file__).parents[1] / "data" / "reports"


def with_meko(work):
    """Runs `work(memory)` on a new connection, then records what Meko holds."""
    async def run():
        async with connect() as memory:
            result = await work(memory)
            await memory.snapshot()
            return result
    return asyncio.run(run())


def rule_text(text: str, start: str) -> str:
    """A rule as it will be stored, or a ValueError saying what is wrong."""
    text = " ".join(text.split())
    if start:
        day = date.fromisoformat(start)
        if day <= date.today():
            raise ValueError("A start date must be in the future. Leave it empty to change the rule now.")
        text = f"Policy: [from {day.isoformat()}] " + text.removeprefix("Policy: ")
    if not text.startswith("Policy: ") or len(text) > 1000:
        raise ValueError("A rule must start with 'Policy: ' and be at most 1000 characters.")
    if "[ ]" in text:
        raise ValueError("Fill in every [ ] before saving.")
    return text


def rule_held(memory_id: str) -> str:
    """Only a bank rule that is on the page can be changed."""
    before = next((m["text"] for m in held_by_meko(read()) if m["id"] == memory_id and m["source"] == "rules"), "")
    if not before:
        raise ValueError("That is not a bank rule.")
    return before


def preview(memory_id: str, text: str, start: str, turns: list[dict]) -> dict:
    """What saving this would change: past answers, and rules it cannot live with. Nothing is saved."""
    before, after = rule_held(memory_id), rule_text(text, start)
    plain = after if not starts(after) else "Policy: " + after.split("] ", 1)[1]

    async def run():
        async with connect() as memory:
            similar = [m["text"] for m in await memory.rules(plain, 6) if m["text"] != before]
        return await asyncio.gather(replay.impact(turns, before, plain), replay.contradictions(plain, similar))

    with step("impact preview", **{"input.value": after}) as span:
        changes, clash = asyncio.run(run())
        span.set_attribute("output.value", as_text({"answers": changes, "contradiction": clash}))
    return {"answers": changes, "contradiction": clash}


def save_rule(memory_id: str, text: str, start: str) -> None:
    before, after = rule_held(memory_id), rule_text(text, start)
    if after == before:
        return

    async def work(memory):
        with step("rule corrected" if not start else "rule scheduled", **{"input.value": before, "output.value": after}):
            if start:  # the old rule stays in force until that day
                await memory.add(after, {"replaces": memory_id}, agent_id=EMPLOYEE)
            else:
                await memory.update(memory_id, after)

    with_meko(work)


def add_rule(text: str, question: str) -> None:
    rule = rule_text(text, "")

    async def work(memory):
        with step("rule added", **{"input.value": question, "output.value": rule}):
            await memory.add(rule, {"from_question": question}, agent_id=EMPLOYEE)

    with_meko(work)


def draft(question: str) -> str:
    with step("rule draft", **{"input.value": question}):
        return asyncio.run(replay.draft_rule(question))


def requests(spans: list[dict]) -> list[dict]:
    """Loan requests customers confirmed, newest first, with what a person decided."""
    decided = {d["request"]: d for d in recorded(spans, "loan decision")}
    out = []
    for action in reversed(recorded(spans, "bank action")):
        if action.get("output.value", "").startswith("Loan request"):
            asked = json.loads(action["input.value"])
            out.append({"id": action["span"], "when": action["when"], "amount": float(asked["amount"]),
                        "purpose": asked.get("purpose", ""), "decision": decided.get(action["span"])})
    return out


def decide(request_id: str, verdict: str, reason: str) -> None:
    reason = " ".join(reason.split())[:300]
    asked = next((r for r in requests(read()) if r["id"] == request_id and not r["decision"]), None)
    if not asked or verdict not in ("approved", "rejected") or not reason:
        raise ValueError("Choose a pending request and give a reason.")
    text = (f"Bank decision: the loan request of {asked['amount']:.0f} EUR for {asked['purpose']} by customer Ana Test "
            f"was {verdict} by a person of the bank on {date.today().isoformat()}. Reason: {reason}")

    async def work(memory):
        with step("loan decision", request=request_id, verdict=verdict, reason=reason):
            await memory.add(text, {"kind": "loan_decision"}, notebook=memory.customers_id, agent_id=EMPLOYEE)

    with_meko(work)


def which_memory(turn: dict) -> None:
    with step("attribution", **{"traced": turn["id"]}) as span:
        span.set_attribute("output.value", as_text(asyncio.run(replay.attribution(turn))))


def on_day(turn: dict, day: str) -> None:
    when = date.fromisoformat(day)
    spans = read()
    memories = replay.rules_on(when, turn["memories"], corrections(spans), held_by_meko(spans))
    with step("time machine", **{"traced": turn["id"], "day": day}) as span:
        result = asyncio.run(replay.answer(turn, memories))
        span.set_attribute("output.value", as_text({"answer": result["answer"], "action": result["action"],
                                                    "changed": [m for m in memories if m not in turn["memories"]]}))


def report(turn: dict) -> None:
    """The answer and its evidence as one file, kept in Meko with its fingerprint."""
    rules = "\n".join(f"- [{m['source']}] {m['text']} (id {m.get('id') or '-'}, updated {m.get('updated') or '-'})" for m in turn["used"])
    checks = "\n".join(f"- {state.upper()} {name}: {detail}" for name, state, detail in turn["checks"])
    body = (f"# Audit report\n\nTrace: {turn['id']}\nWhen: {turn['start']}\nAgent: {turn['agent']}\n\n"
            f"## Customer asked\n{turn['question']}\n\n## The bank answered\n{turn['answer']}\n\n"
            f"## Bank data at that moment\n{turn['bank_data']}\n\n## Memories used\n{rules}\n\n## Quality checks\n{checks}\n").encode()
    fingerprint = hashlib.sha256(body).hexdigest()

    async def work(memory):
        with step("audit report", **{"traced": turn["id"], "sha256": fingerprint}) as span:
            kept = await memory.archive(f"report-{turn['id'][2:14]}.md", body)
            if kept.get("content_hash") != fingerprint:
                raise RuntimeError("Meko did not keep the same file")
            span.set_attribute("artifact", kept["artifact_id"])

    with_meko(work)
    REPORTS.mkdir(parents=True, exist_ok=True)
    (REPORTS / f"{turn['id']}.md").write_bytes(body)


def learning() -> None:
    """Meko's own view of which searches found little."""
    async def work(memory):
        await memory._call("selflearning_status", conversation_id=memory.conversation_id)

    with_meko(work)
