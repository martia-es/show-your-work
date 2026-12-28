"""Reads data/spans.jsonl and groups the spans: one customer message = one trace."""
import csv
import io
import json
import statistics
from datetime import datetime
from pathlib import Path

SPANS = Path(__file__).resolve().parent.parent / "data" / "spans.jsonl"


def seconds(span: dict) -> float:
    return (when(span["end_time"]) - when(span["start_time"])).total_seconds()


def when(text: str) -> datetime:
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


def read(path: Path = SPANS) -> list[dict]:
    if not path.exists():
        return []
    spans = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            raw = json.loads(line)
        except json.JSONDecodeError:
            continue  # the chat may be writing this line right now
        spans.append({**raw, "id": raw["context"]["span_id"], "trace": raw["context"]["trace_id"]})
    return spans


def turns(spans: list[dict]) -> list[dict]:
    """Newest first. Traces without a `turn` span (storing the rules, ending the chat) are not customer messages."""
    out = []
    for root in (s for s in spans if s["name"] == "turn"):
        mine = sorted((s for s in spans if s["trace"] == root["trace"]), key=lambda s: s["start_time"])

        def first(name: str) -> dict:
            return next((s["attributes"] for s in mine if s["name"] == name), {})

        search = first("meko memory_search").get("output.value")
        try:
            memories = [m["memory"] for m in json.loads(search)["results"]] if search else []
        except (json.JSONDecodeError, KeyError):
            memories = []
        if not search:  # without Meko the rules are pasted whole
            memories = json.loads(first("rules pasted").get("output.value", "[]"))
        agent = next((s["name"].removeprefix("agent ") for s in mine
                      if s["name"] in ("agent operations", "agent advisor")), "")
        action = first("bank action")
        failed = any(s.get("status", {}).get("status_code") == "ERROR" for s in mine)
        state = "error" if failed else "ok"
        out.append({
            "id": root["trace"], "start": root["start_time"], "seconds": seconds(root), "spans": mine,
            "question": root["attributes"].get("input.value", ""), "answer": root["attributes"].get("output.value", ""),
            "agent": agent, "state": state, "memories": memories,
            "conversation": root["attributes"].get("gen_ai.conversation.id", ""),
            "backend": root["attributes"].get("memory.backend", "meko"), "run": root["attributes"].get("benchmark.run"),
            "case": root["attributes"].get("benchmark.case"), "correct": root["attributes"].get("benchmark.correct"),
            "input_tokens": sum(s["attributes"].get("gen_ai.usage.input_tokens", 0) for s in mine),
            "output_tokens": sum(s["attributes"].get("gen_ai.usage.output_tokens", 0) for s in mine),
            "bank_data": first("bank read").get("output.value", ""),
            "proposed": first(f"agent {agent}").get("action.proposed", ""),
            "result": action.get("output.value", ""),
            "tokens": sum(s["attributes"].get("gen_ai.usage.total_tokens", 0) for s in mine),
        })
    return sorted(out, key=lambda t: t["start"], reverse=True)


def held_by_meko(spans: list[dict]) -> list[dict]:
    """The last full listing of the notebook that was recorded (when a chat ends or a rule is corrected)."""
    for span in sorted(spans, key=lambda s: s["start_time"], reverse=True):
        if span["name"] == "meko memory_get_all":
            try:
                return [{"id": m["id"], "text": m["data"]} for m in json.loads(span["attributes"]["output.value"])["memories"]]
            except (json.JSONDecodeError, KeyError):
                continue
    return []


def corrections(spans: list[dict]) -> list[dict]:
    """Every rule corrected from the dashboard, the newest first."""
    done = [s for s in spans if s["name"] == "rule corrected" and s.get("status", {}).get("status_code") != "ERROR"]
    return [{"when": s["start_time"], "before": s["attributes"]["input.value"], "after": s["attributes"]["output.value"]}
            for s in sorted(done, key=lambda s: s["start_time"], reverse=True)]


# Claude Haiku 5.5, USD per million tokens
INPUT_PRICE, OUTPUT_PRICE = 0.10, 0.50


def cost_of(t: dict) -> float:
    return (t["input_tokens"] * INPUT_PRICE + t["output_tokens"] * OUTPUT_PRICE) / 1_000_000


def run_figures(mine: list[dict]) -> dict:
    return {"tokens": sum(t["tokens"] for t in mine) / len(mine), "seconds": statistics.median(t["seconds"] for t in mine),
            "cost": sum(cost_of(t) for t in mine) / len(mine) * 1000, "quality": sum(bool(t["correct"]) for t in mine) / len(mine)}


def agent_tokens(mine: list[dict]) -> dict:
    """Tokens of the model calls, by the agent span they hang from."""
    found = {}
    for turn in mine:
        agents = {s["id"]: s["name"].removeprefix("agent ") for s in turn.get("spans", []) if s["name"].startswith("agent ")}
        for span in turn.get("spans", []):
            name = agents.get(span.get("parent_id"))
            if name:
                found[name] = found.get(name, 0) + span["attributes"].get("gen_ai.usage.total_tokens", 0)
    return found


def as_csv(all_turns: list[dict]) -> str:
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["run", "case", "mode", "input_tokens", "output_tokens", "seconds", "correct", "state"])
    for t in sorted((t for t in all_turns if t["run"] is not None), key=lambda t: (t["run"], t["case"], t["backend"])):
        writer.writerow([t["run"] + 1, t["case"] + 1, t["backend"], t["input_tokens"], t["output_tokens"],
                         round(t["seconds"], 3), int(bool(t["correct"])), t["state"]])
    return out.getvalue()


def compare(all_turns: list[dict]) -> dict:
    """Benchmark figures per mode. Only the pairs that both modes finished without error are counted."""
    finished = {(t["run"], t["case"], t["backend"]): t for t in all_turns if t["run"] is not None and t["state"] == "ok"}
    pairs = [(run, case) for run, case, backend in finished if backend == "none" and (run, case, "meko") in finished]
    out = {}
    for backend in ("none", "meko"):
        mine = [finished[run, case, backend] for run, case in pairs]
        if not mine:
            return {}
        seconds_each = sorted(t["seconds"] for t in mine)
        cost = sum(t["input_tokens"] * INPUT_PRICE + t["output_tokens"] * OUTPUT_PRICE for t in mine) / 1_000_000
        out[backend] = {
            "tasks": len(mine), "runs": len({run for run, _ in pairs}),
            "tokens": sum(t["tokens"] for t in mine), "tokens_per_task": sum(t["tokens"] for t in mine) / len(mine),
            "median_seconds": (seconds_each[(len(mine) - 1) // 2] + seconds_each[len(mine) // 2]) / 2,
            "cost_per_1000": cost / len(mine) * 1000, "quality": sum(bool(t["correct"]) for t in mine) / len(mine),
            "model_seconds": sum(seconds(s) for t in mine for s in t.get("spans", []) if "Chat" in s["name"]) / len(mine),
            "search_seconds": sum(seconds(s) for t in mine for s in t.get("spans", []) if s["name"] == "meko memory_search") / len(mine),
            "by_run": [run_figures([t for (r, _), t in zip(pairs, mine) if r == run]) for run in sorted({r for r, _ in pairs})],
            "agents": agent_tokens(mine),
            "cases": {case: [t for (_, c), t in zip(pairs, mine) if c == case] for _, case in pairs},
        }
    return out
