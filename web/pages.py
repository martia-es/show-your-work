"""The parts of the dashboard that show and use what Meko knows: rules, requests and the evidence of one answer."""
import json
from datetime import date
from html import escape
from pathlib import Path
from urllib.parse import urlencode

from memory import starts

from .traces import when
from .views import page, pill

SOURCES = {"rules": ("Bank rule", "ok"), "customer": ("Customer said", "warn"), "decision": ("Bank decision", "ok"),
           "document": ("Bank document", "")}


def button(label: str, action: str, fields: dict, secondary: bool = True) -> str:
    hidden = "".join(f'<input type="hidden" name="{k}" value="{escape(v)}">' for k, v in fields.items())
    return (f'<form class="inline" method="post" action="{action}">{hidden}'
            f'<button class="btn{" secondary" if secondary else ""}">{label}</button></form>')


def card(title: str, body: str) -> str:
    return f'<div class="card"><h2>{title}</h2>{body}</div>'


def table(heads: list[str], rows: str, foot: str = "") -> str:
    head = "".join(f"<th>{h}</th>" for h in heads)
    return (f'<div class="tablewrap"><table><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table>'
            f'{f"<div class=foot>{foot}</div>" if foot else ""}</div>')


def day(text: str) -> str:
    return f"{when(text):%d %b %H:%M}" if text else "-"


def in_short(turn: dict, changes: list[dict], attribution: list[dict]) -> str:
    """The answer explained in a few plain sentences."""
    lines = [f'The <b>{escape(turn["agent"] or "?")}</b> agent answered.']
    rules = sorted((m for m in turn["used"] if m["source"] == "rules"), key=lambda m: -(m.get("score") or 0))
    decisive = [a["memory"] for a in attribution if a["decisive"]]
    main = decisive[0] if decisive else (rules[0]["text"] if rules and turn["agent"] == "advisor" else "")
    if main:
        lines.append(("Removing this memory changes the answer: " if decisive else "Closest rule: ") + f"<i>{escape(main)}</i>")
        item = next((m for m in turn["used"] if m["text"] in main), {})
        change = next((c for c in changes if c["after"] == main), None)
        if change:
            lines.append(f'A person of the bank changed it on {day(change["when"])}. Before it said: <i>{escape(change["before"])}</i>')
        elif item.get("updated"):
            lines.append(f'Written by {escape(item.get("agent") or "the bank")}, last changed {day(item["updated"])}.')
    elif turn["agent"] == "operations":
        lines.append("It used the data of the bank account, not a rule.")
    if turn["result"]:
        lines.append(escape(turn["result"]))
    return card("In short", "".join(f"<p>{text}</p>" for text in lines))


def evidence(turn: dict, spans_found: dict, changes: list[dict]) -> str:
    """The tools to prove why: which memory decided it, another day, and a report to keep."""
    ident = turn["id"]
    attribution = spans_found.get("attribution") or []
    body = in_short(turn, changes, attribution)
    if turn["state"] != "ok" or not turn["agent"]:
        return body

    rows = "".join(f'<tr><td>{pill("Decided it", "warn") if a["decisive"] else pill("Did not change it")}</td><td>{escape(a["memory"])}</td>'
                   f'<td>{escape(a["without"]) or "(proposed an action)"}</td></tr>' for a in attribution)
    body += card("Which memory decided it?",
                 (table(["Verdict", "Memory taken away", "Answer without it"], rows,
                        "Compared by figures and proposed action, not by wording.") if rows else
                  "<p>Asks the agent again once per memory, leaving that one out.</p>")
                 + button("Try without each memory", "/attribution", {"trace": ident}))

    travel = spans_found.get("time machine")
    then = ""
    if travel:
        changed = "".join(f"<li>{escape(m)}</li>" for m in travel["changed"]) or "<li>The same rules as then</li>"
        then = (f'<p><b>With the rules of {escape(travel["day"])}:</b> {escape(travel["answer"]) or "(proposed an action)"}</p>'
                f"<ul>{changed}</ul>")
    body += card("Time machine", then + '<form class="inline" method="post" action="/time">'
                 f'<input type="hidden" name="trace" value="{escape(ident)}"><input type="date" name="day" required value="{date.today()}" aria-label="Day">'
                 '<button class="btn secondary">Answer with the rules of that day</button></form>'
                 "<p><small>Knows the changes made from this web and the rules scheduled from it.</small></p>")

    kept = spans_found.get("audit report")
    saved = (f'<p>Kept in Meko. Fingerprint (SHA-256): <span class="mono">{escape(kept["sha256"])}</span></p>'
             f'<a href="/report?{urlencode({"id": ident})}" target="_blank">Open the report</a> ' if kept else
             "<p>One file with the question, the answer, the rules and the checks. Any later edit changes its fingerprint.</p>")
    return body + card("Audit report", saved + button("Save report to Meko", "/report", {"trace": ident}))


def memory_page(held: list[dict], changes: list[dict], uses: dict, unanswered: list[str], quality: dict | None,
                editing: str = "", error: str = "", shown: dict | None = None) -> str:
    """`shown` is what the employee is about to save: its text, date and, if asked for, what it would change."""
    shown = shown or {}

    def row(memory: dict) -> str:
        rule = memory["source"] == "rules"
        if rule and memory["id"] == editing:
            result = ""
            if "answers" in shown:
                answers = "".join(f'<tr><td>{pill("Changes", "warn") if a["changed"] else pill("Same", "ok")}</td><td>{escape(a["question"])}</td>'
                                  f'<td>{escape(a["before"])}</td><td>{escape(a["after"])}</td></tr>' for a in shown["answers"])
                clash = shown.get("contradiction")
                result = ((f'<div class="alert"><b>Contradiction:</b> {escape(clash)}</div>' if clash else "<p>No contradiction with similar rules.</p>")
                          + (table(["Result", "Past question", "Now", "With the new rule"], answers, "Nothing has been saved yet.")
                             if answers else "<p>No past question used this rule.</p>"))
            return (f'<tr><td colspan="5"><form method="post" action="/memory"><input type="hidden" name="id" value="{escape(memory["id"])}">'
                    f'<textarea name="text" rows="4" aria-label="Rule">{escape(shown.get("text", memory["text"]))}</textarea>'
                    f'<p><label>In force from <input type="date" name="from" value="{escape(shown.get("from", ""))}"></label> <small>Empty: now.</small></p>'
                    '<button class="btn secondary" name="do" value="preview">Preview impact</button> '
                    '<button class="btn" name="do" value="save">Save to Meko</button> <a href="/memory">Cancel</a></form>'
                    f"{result}</td></tr>")
        label, tone = SOURCES[memory["source"]]
        later = pill(f'From {starts(memory["text"])}') if starts(memory["text"]) > date.today().isoformat() else ""
        written = next((c["when"] for c in changes if c["after"] == memory["text"]), memory.get("updated", ""))
        edit = f'<a class="btn secondary" href="/memory?{escape(urlencode({"edit": memory["id"]}))}">Edit</a>' if rule else ""
        return (f'<tr><td>{escape(memory["text"])} {later}</td><td>{pill(label, tone)}</td>'
                f'<td><small>{escape(memory.get("agent") or "-")}<br>{day(written)}</small></td>'
                f'<td class="num">{uses.get(memory["text"], 0)}</td><td>{edit}</td></tr>')

    body = f'<div class="alert">{escape(error)}</div>' if error else ""
    if unanswered:
        rows = "".join(f'<tr><td>{escape(q)}</td><td>{button("Draft a rule", "/draft", {"question": q})}</td></tr>' for q in unanswered)
        body += table(["Questions no rule clearly answers", ""], rows)
    if "draft" in shown:
        body += card("Proposed rule", f'<form method="post" action="/learn"><input type="hidden" name="question" value="{escape(shown["question"])}">'
                     f'<textarea name="text" rows="3" aria-label="New rule">{escape(shown["draft"])}</textarea>'
                     '<button class="btn">Approve and save to Meko</button> <a href="/memory">Discard</a></form>')
    strong = "no searches counted yet" if not quality or quality.get("pct") is None else f'{quality["pct"]}% strong of {quality["searches"]} searches'
    body += card("Meko self-learning", f"<p>Search quality measured by Meko: {escape(strong)}.</p>" + button("Refresh", "/learning", {}))
    if changes:
        done = "".join(f'<tr><td class="mono">{day(c["when"])}</td><td>{escape(c["before"])}</td><td>{escape(c["after"])}</td></tr>' for c in changes)
        body += table(["Corrected", "Before", "After"], done)
    ordered = sorted(held, key=lambda m: (m["source"] != "rules", m["text"]))
    rows = "".join(map(row, ordered)) or '<tr><td colspan="5">Nothing recorded yet. It is written when a chat ends.</td></tr>'
    body += table(["Memory in Meko", "Kind", "Written by", "Used by answers", ""], rows,
                  "Two notebooks: bank rules, which only the bank writes, and what customers say.")
    return page("Shared memory", "Shared memory", body)


def loans_page(requests: list[dict], error: str = "") -> str:
    def row(r: dict) -> str:
        if r["decision"]:
            d = r["decision"]
            act = f'{pill(d["verdict"].title(), "ok" if d["verdict"] == "approved" else "err")} {escape(d["reason"])}'
        else:
            act = (f'<form class="inline" method="post" action="/loans"><input type="hidden" name="request" value="{escape(r["id"])}">'
                   '<input name="reason" required maxlength="300" placeholder="Reason" aria-label="Reason">'
                   '<button class="btn" name="verdict" value="approved">Approve</button>'
                   '<button class="btn secondary" name="verdict" value="rejected">Reject</button></form>')
        return f'<tr><td class="mono">{day(r["when"])}</td><td class="num">{r["amount"]:,.0f} EUR</td><td>{escape(r["purpose"])}</td><td>{act}</td></tr>'

    body = f'<div class="alert">{escape(error)}</div>' if error else ""
    rows = "".join(map(row, requests)) or '<tr><td colspan="4">No requests yet. Ask for a loan in <a href="/chat">Chat</a>.</td></tr>'
    body += table(["Asked", "Amount", "Purpose", "Decision of a person"], rows,
                  "The decision and its reason go to Meko: every agent can tell the customer in another chat.")
    return page("Loan requests", "Loan requests", body)
