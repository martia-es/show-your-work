"""Ask an agent the same thing again with other memories. Nothing is saved, nothing changes, Meko is not asked.

This is how "which memory decided it", "what would this change break" and "what would it have said that day" are
answered: by trying, not by asking the model to explain itself.
"""
import asyncio
from datetime import date

from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage, SystemMessage

from agents import advisor, operations
from agents.team import context_of
from memory import starts
from telemetry import step
from web.quality import figures

MODEL = "claude-haiku-5-5"


async def answer(turn: dict, memories: list[str]) -> dict:
    agent = operations if turn["agent"] == "operations" else advisor
    with step("replay"):
        text, action = await agent.run(context_of(turn["bank_data"], memories), [HumanMessage(turn["question"])])
    return {"answer": text, "action": action}


def differs(a: dict, b: dict) -> bool:
    """Wording changes from one try to the next; the figures and the proposed action should not."""
    def act(r):
        return r["action"] and (r["action"].get("name"), r["action"].get("amount"), r["action"].get("phone"))
    return figures(a["answer"]) != figures(b["answer"]) or act(a) != act(b)


async def attribution(turn: dict) -> list[dict]:
    """Take away one memory at a time: the ones that change the answer are the ones that decided it."""
    memories = turn["memories"][:8]
    base, *others = await asyncio.gather(answer(turn, memories),
                                         *(answer(turn, memories[:i] + memories[i + 1:]) for i in range(len(memories))))
    return [{"memory": memory, "decisive": differs(base, other), "without": other["answer"]}
            for memory, other in zip(memories, others)]


async def impact(turns: list[dict], old: str, new: str, limit: int = 6) -> list[dict]:
    """Past questions that used a rule, asked again with its new text."""
    seen, affected = set(), []
    for turn in turns:
        if turn["state"] == "ok" and turn["agent"] and old in turn["memories"] and turn["question"] not in seen:
            seen.add(turn["question"])
            affected.append(turn)
    affected = affected[:limit]

    async def both(turn: dict) -> dict:
        before, after = await asyncio.gather(answer(turn, turn["memories"]),
                                             answer(turn, [new if m == old else m for m in turn["memories"]]))
        return {"question": turn["question"], "before": before["answer"], "after": after["answer"],
                "changed": differs(before, after)}

    return await asyncio.gather(*map(both, affected))


def rules_on(day: date, memories: list[str], corrections: list[dict], held: list[dict]) -> list[str]:
    """The memories of a turn with each rule as it read (or will read) on `day`."""
    out = list(memories)
    for change in corrections:  # newest first: undo whatever happened after that day
        if change["when"][:10] > day.isoformat():
            out = [change["before"] if m == change["after"] else m for m in out]
    by_id = {m["id"]: m["text"] for m in held}
    for rule in held:  # scheduled rules that are in force by then replace the one they name
        if rule["source"] == "rules" and starts(rule["text"]) and starts(rule["text"]) <= day.isoformat():
            out = [rule["text"] if m == by_id.get(rule["replaces"]) else m for m in out]
    return out


async def ask_model(instructions: str, text: str) -> str:
    reply = await ChatAnthropic(model=MODEL, max_tokens=300).ainvoke([SystemMessage(instructions), HumanMessage(text)])
    return reply.text.strip()


async def contradictions(new: str, others: list[str]) -> str:
    """Which existing rules cannot be true at the same time as the new one. Empty if none."""
    if not others:
        return ""
    found = await ask_model("You compare bank rules. Reply 'none' unless an existing rule cannot be true at the same "
                            "time as the new rule. If so, quote that rule and say why in one sentence.",
                            f"New rule: {new}\n\nExisting rules:\n" + "\n".join(f"- {o}" for o in others))
    return "" if found.lower().startswith("none") else found


async def draft_rule(question: str) -> str:
    """A starting point for a person: the blanks are theirs to fill in."""
    return await ask_model("A bank customer asked something no rule covers. Write one short bank rule in English that "
                           "would cover it, starting with 'Policy: '. Never invent figures, deadlines or decisions: "
                           "write [ ] where a person of the bank must fill one in. Reply with the rule only.", question)
