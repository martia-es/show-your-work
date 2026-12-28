"""What went well or wrong in one answer. Plain code over the trace: no second model judges the first.

Each check is (name, state, detail), with state "ok", "warn" (look at it) or "fail".
"""
import re

WEAK_MATCH = 0.35  # Meko search score under which a rule is hardly about the question
SLOW_SECONDS = 5.0
NUMBER = re.compile(r"\d+(?:[.,]\d+)*")


def figures(text: str) -> set[float]:
    """The numbers in a text, whether written 1.000,50 or 1,000.50."""
    found = set()
    for raw in NUMBER.findall(re.sub(r"(?m)^\s*\d+[.)]\s", "", text)):  # list numbering is not a figure
        parts = re.split(r"[.,]", raw)
        if len(parts) == 1:
            found.add(float(raw))
        elif all(len(p) == 3 for p in parts[1:]) and parts[0] != "0":  # thousands: 1.000
            found.add(float("".join(parts)))
        else:
            found.add(float("".join(parts[:-1]) + "." + parts[-1]))
    return found


def ratings(spans: list[dict]) -> dict:
    """The customer's latest rating of each trace: "good" or "bad"."""
    rated = sorted((s for s in spans if s["name"] == "customer rating"), key=lambda s: s["start_time"])
    return {s["attributes"]["rated.trace"]: s["attributes"]["rating"] for s in rated}


def checks(turn: dict, current_rules: set[str], rating: str = "") -> list[tuple[str, str, str]]:
    broken = [s for s in turn["spans"] if s.get("status", {}).get("status_code") == "ERROR"]
    if broken:
        step = broken[-1]  # the innermost step that failed starts last
        out = [("Errors", "fail", f'{step["name"]}: {step["status"].get("description", "failed")[:200]}')]
    else:
        out = [("Errors", "ok", "Every step finished")]

    used = turn.get("used", [])
    rules = [m for m in used if m["source"] == "rules" and m.get("score") is not None]
    if turn.get("backend", "meko") == "meko" and used and turn["agent"] == "advisor":  # operations answers from the bank data, not from a rule
        best = max((m.get("score") or 0 for m in rules), default=0)
        if best < WEAK_MATCH:
            out.append(("Rule behind it", "warn", f"No rule clearly about this question (best score {best:.2f})"))
        else:
            out.append(("Rule behind it", "ok", f"Best rule scored {best:.2f} in Meko"))

    if turn["answer"]:
        trusted = [m for m in turn["memories"] if not m.startswith("Customer said")]  # a claim backs nothing
        sources = " ".join([turn["question"], turn["bank_data"], turn["result"], turn["proposed"], *trusted])
        loose = figures(turn["answer"]) - figures(sources)
        out.append(("Figures", "warn", "Not found in any source: " + ", ".join(f"{n:g}" for n in sorted(loose)))
                   if loose else ("Figures", "ok", "Every number in the answer is in its sources"))

    if any(s["attributes"].get("action.blocked") for s in turn["spans"]):
        out.append(("Action", "fail", "The agent asked for an action that is not its own: blocked"))
    elif turn["result"]:
        if turn["result"].startswith("Cancelled"):
            out.append(("Action", "ok", "The customer said no: nothing was done"))
        elif turn["result"].startswith(("Bizum of", "Loan request")):
            out.append(("Action", "ok", "Done after the customer's yes"))
        else:
            out.append(("Action", "warn", "The bank refused it: " + turn["result"]))

    old = [m["text"] for m in rules if current_rules and m["text"] not in current_rules]
    if old and turn["agent"] == "advisor":
        out.append(("Rules since then", "warn", f"Changed after this answer: {old[0][:120]}"))

    if turn["seconds"] > SLOW_SECONDS:
        out.append(("Time", "warn", f'{turn["seconds"]:.1f} s, over {SLOW_SECONDS:.0f} s'))
    if rating:
        out.append(("Customer", "ok" if rating == "good" else "fail", f"Rated {rating}"))
    return out


def problems(results: list[tuple[str, str, str]]) -> int:
    return sum(state != "ok" for _, state, _ in results)
