"""HTML of the dashboard, with MemTrace's look. Everything that comes from the chat, Meko or the model is escaped."""
import json
import statistics
from html import escape
from urllib.parse import urlencode

from .quality import problems
from .traces import cost_of, seconds, when

MARKS = {"ok": ("Pass", "ok"), "warn": ("Review", "warn"), "fail": ("Fail", "err")}
STATES = {"ok": ("OK", "ok"), "error": ("Error", "err")}
ICONS = {"send": "M22 2L11 13M22 2l-7 20-4-9-9-4z", "chart": "M4 4v16h16M8 15l4-5 3 3 5-6", "home": "M3 11l9-8 9 8v10a1 1 0 0 1-1 1h-5v-7H9v7H4a1 1 0 0 1-1-1z", "chat": "M4 5h16v11H9l-5 4z",
         "mem": "M5 6c0-4 14-4 14 0v12c0 4-14 4-14 0zM5 6c0 4 14 4 14 0M5 12c0 4 14 4 14 0",
         "audit": "M9 11l3 3L22 4M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11",
         "search": "M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14zM21 21l-5-5", "bot": "M5 8h14v11H5zM12 4v4M9 13h.01M15 13h.01",
         "spark": "M12 3l2 6 6 2-6 2-2 6-2-6-6-2 6-2z"}
LOGO = ('<svg aria-hidden="true" width="22" height="22" viewBox="0 0 32 32"><rect x="2" y="4" width="18" height="6" rx="3" fill="#00b3ad"/>'
        '<rect x="9" y="13" width="21" height="6" rx="3" fill="#ff6b4a"/><rect x="5" y="22" width="13" height="6" rx="3" fill="#00b3ad" opacity=".5"/></svg>')
CSS = """
@font-face{font-family:"Jakarta";src:url(/font/sans.woff2) format("woff2");font-weight:200 800}
@font-face{font-family:"JBMono";src:url(/font/mono.woff2) format("woff2")}
:root{--bg:#f2faf9;--card:#fff;--ink:#0a2321;--muted:#4d6a67;--faint:#6f8a87;--soft:#ebf5f4;--soft2:#f6fbfa;--line:#d6e9e7;--line2:#e5f1ef;
--accent:#00857f;--tint:#e6f8f7;--atext:#00605c;--mono:"JBMono",ui-monospace,Menlo,monospace}
*{box-sizing:border-box}body{margin:0;display:flex;min-height:100vh;background:var(--bg);color:var(--ink);font:500 14px/1.5 "Jakarta",system-ui,sans-serif}
a{color:var(--atext);text-decoration:none}a:hover{text-decoration:underline}h1,h2{margin:0;letter-spacing:-.02em;line-height:1.3}small{color:var(--muted);font-size:12px}
.mono{font-family:var(--mono);font-size:12px}svg{flex:none}
aside{width:220px;flex-shrink:0;background:var(--card);border-right:1px solid var(--line);padding:0 10px 10px;display:flex;flex-direction:column;gap:2px}
.brand{display:flex;align-items:center;gap:9px;height:52px;padding:0 6px;font-weight:800;font-size:16px;letter-spacing:-.02em}
.project{display:flex;gap:10px;align-items:center;padding:9px 10px;border:1px solid var(--line);border-radius:8px;background:var(--soft);margin-bottom:6px;line-height:1.25}
.avatar{width:30px;height:30px;border-radius:6px;background:var(--accent);color:#fff;display:flex;align-items:center;justify-content:center;font-size:11px;font-weight:800}
.heading{font-size:11px;font-weight:700;letter-spacing:.07em;text-transform:uppercase;color:var(--faint);padding:14px 10px 4px}
.nav{display:flex;align-items:center;gap:10px;height:34px;padding:0 10px;border-radius:6px;color:var(--muted);font-weight:700}
.nav:hover{background:var(--soft2);text-decoration:none}.nav.on{background:var(--tint);color:var(--ink)}
.about{margin-top:auto;padding:10px 6px 0;border-top:1px solid var(--line)}
.main{flex:1;min-width:0;display:flex;flex-direction:column}
.topbar{height:52px;display:flex;align-items:center;justify-content:space-between;gap:12px;padding:0 20px;background:var(--card);border-bottom:1px solid var(--line)}
.topbar h1{font-size:16px;font-weight:800;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.content{padding:16px 20px;display:flex;flex-direction:column;gap:12px}
.card{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:14px 16px;min-width:0}.card h2{font-size:16px;font-weight:700}
.kpis{display:flex;flex-wrap:wrap;background:var(--card);border:1px solid var(--line);border-radius:8px}
.kpis>div{flex:1;min-width:130px;padding:10px 16px;border-left:1px solid var(--line2)}.kpis>div:first-child{border:0}
.kpis small{display:block;text-transform:uppercase;letter-spacing:.04em;font-weight:600;font-size:11px}.kpis b{font-size:22px;font-weight:800}
.toolbar{display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap;align-items:center}
.seg{display:inline-flex;background:var(--soft);border-radius:6px;padding:3px;gap:2px}.seg a{padding:3px 10px;border-radius:4px;color:var(--muted);font-weight:700;font-size:12px}
.seg a.on{background:var(--card);color:var(--ink);box-shadow:0 0 0 1px var(--line)}
.search{display:flex;align-items:center;gap:8px;border:1px solid var(--line);border-radius:6px;background:var(--card);padding:0 10px;width:min(300px,100%)}
.search input{border:0;outline:0;font:inherit;height:32px;width:100%;background:transparent}
.tablewrap{background:var(--card);border:1px solid var(--line);border-radius:8px;overflow-x:auto}
table{width:100%;border-collapse:collapse}th{background:var(--soft2);text-align:left;font-size:11px;letter-spacing:.05em;text-transform:uppercase;color:var(--muted);padding:9px 14px;border-bottom:1px solid var(--line)}
td{padding:11px 14px;border-bottom:1px solid var(--line2);vertical-align:middle}tbody tr:hover{background:var(--soft2)}
td .title{display:block;color:var(--ink);font-weight:700}tr.flag td:first-child{box-shadow:inset 3px 0 0 #b98a3a}
.num{text-align:right;font-family:var(--mono);font-size:12px;white-space:nowrap}th.num{font-family:inherit;font-size:11px}
.foot{padding:9px 14px;background:var(--soft2);color:var(--muted);font-size:12px}
.pill{display:inline-flex;align-items:center;gap:6px;border-radius:4px;padding:1px 8px;font-size:12px;font-weight:700;white-space:nowrap;background:var(--soft);color:var(--muted)}
.pill.ok{background:#dcfce7;color:#15803d}.pill.warn{background:#fef3c7;color:#92400e}.pill.err{background:#ffe4e9;color:#be123c}.pill.dot:before{content:"";width:6px;height:6px;border-radius:50%;background:currentColor}
.btn{display:inline-flex;align-items:center;gap:6px;height:30px;padding:0 12px;border-radius:6px;border:1px solid var(--accent);background:var(--accent);color:#fff;font:700 12px "Jakarta",system-ui;cursor:pointer;white-space:nowrap}
.btn:hover{text-decoration:none;filter:brightness(1.08)}.btn.secondary{background:var(--card);color:var(--ink);border-color:var(--line)}
.header{display:flex;justify-content:space-between;gap:16px;flex-wrap:wrap;align-items:center}.header h2{font-size:20px;font-weight:800}
.boxes{display:flex;gap:8px;flex-wrap:wrap}.box{border:1px solid var(--line);border-radius:6px;padding:6px 12px;line-height:1.3}
.box small{display:block;font-size:10px;font-weight:700;letter-spacing:.05em;text-transform:uppercase}.box b{font-size:16px;font-weight:800}
.alert{background:#fef3c7;border:1px solid #f3dc9b;border-radius:8px;padding:10px 14px;color:#6b3a0c}
.split{display:grid;grid-template-columns:minmax(0,45fr) minmax(0,55fr);gap:10px;align-items:start}
.kind{width:20px;height:20px;border-radius:4px;display:inline-flex;align-items:center;justify-content:center;flex:none}
.wf{display:grid;grid-template-columns:minmax(0,190px) minmax(0,1fr) 52px;gap:8px;align-items:center;height:30px;padding:0 6px;border-radius:6px;color:var(--ink)}
a.wf:hover{background:rgba(10,35,33,.04);text-decoration:none}.wf.on{background:var(--tint);box-shadow:inset 0 0 0 1px var(--accent)}
.wf .name{display:flex;align-items:center;gap:6px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.wf .lane{position:relative;height:14px;background:var(--soft2);border-radius:4px;overflow:hidden}.wf .lane i{position:absolute;top:0;bottom:0;min-width:3px;border-radius:4px}
.wf .time{text-align:right;color:var(--muted)}.wf.head{height:22px}.wf .ticks{display:flex;justify-content:space-between;background:none;color:var(--muted);font-size:11px}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(380px,1fr));gap:12px}
.keys{display:flex;gap:16px;margin:4px 0 10px}.keys small{display:flex;align-items:center;gap:6px}.keys i{width:10px;height:10px;border-radius:3px}
.legend{display:flex;gap:14px;flex-wrap:wrap;border-top:1px solid var(--line2);margin-top:10px;padding-top:10px}.legend small{display:flex;align-items:center;gap:6px}
.legend i{width:9px;height:9px;border-radius:2px;display:inline-block}
details.io{border-bottom:1px solid var(--line);padding:12px 0}details.io summary{cursor:pointer;display:flex;align-items:center;gap:8px;font-weight:700;font-size:15px;list-style:none}
details.io summary:before{content:"›";color:var(--muted);font-size:18px;width:10px}details.io[open] summary:before{content:"⌄"}
.message{margin-top:10px}.role{font-size:10px;font-weight:800;letter-spacing:.07em;text-transform:uppercase;color:var(--faint);margin-bottom:3px}
.message pre{margin:0;white-space:pre-wrap;overflow-wrap:anywhere;font:500 13px/1.6 "Jakarta",system-ui;background:var(--soft2);border:1px solid var(--line2);border-radius:6px;padding:10px 12px}
.doc{border:1px solid var(--line);border-radius:6px;padding:10px 12px;margin-top:8px}.doc .top{display:flex;justify-content:space-between;gap:10px;align-items:center;margin-bottom:6px;flex-wrap:wrap}
.kv{display:grid;grid-template-columns:230px minmax(0,1fr);font:12px var(--mono);margin-top:10px}.kv span{padding:6px 0;border-bottom:1px solid var(--line2);overflow-wrap:anywhere}.kv span:nth-child(odd){color:var(--muted)}
textarea{width:100%;font:13px/1.6 var(--mono);padding:12px;border:1px solid var(--line);background:var(--soft2);border-radius:6px;margin:6px 0 10px}
:root{--bg:#f2faf9;--ink:#0a2321;--muted:#4d6a67;--line:#d6e9e7;--line2:#e5f1ef;--soft:#ebf5f4;--soft2:#f6fbfa;--accent:#00857f;--tint:#e6f8f7;--atext:#00605c}
.card,.kpis,.tablewrap,.box2{border:0;border-radius:14px;box-shadow:0 2px 14px rgba(10,35,33,.06)}
aside{border:0;padding:8px 16px 16px}.topbar{background:transparent;border:0;padding:0 24px;height:64px}.content{padding:4px 24px 24px;gap:16px}
.heading{font-weight:600}.nav{height:40px;border-radius:8px;font-weight:600}.nav.on{background:var(--tint);color:var(--ink);font-weight:700}
.project{order:9;margin:8px 0 0;border:0}.about{order:8;margin-top:auto;border:0}
.hello{font-size:22px;font-weight:800}.board{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:16px}
.board.lower{grid-template-columns:minmax(0,1fr) minmax(0,2fr) minmax(0,1fr)}.tiles{display:grid;grid-template-columns:1fr 1fr;gap:16px}
.box2{background:#fff;padding:18px;min-width:0;display:flex;flex-direction:column;gap:8px}.box2>small:first-child{color:var(--ink);font-weight:700;font-size:13px}
.row2{display:flex;justify-content:space-between;align-items:center;gap:8px}.big{font-size:28px;font-weight:800}
small.good{color:#2e7d4f;font-weight:700}small.bad{color:#c0392b;font-weight:700}small.flat{font-weight:700}
.mini{display:block;background:var(--soft2);border-radius:10px;padding:10px 12px;color:var(--ink)}a.mini:hover{text-decoration:none;background:var(--soft)}.mini>b{display:block;font-size:22px}
.clip{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.scroll{max-height:390px;overflow-y:auto}
.meter{flex:1;height:5px;border-radius:3px;background:var(--line2)}.meter i{display:block;height:100%;border-radius:3px}
.keys{margin:0}.keys.center{justify-content:center}.keys i{border-radius:50%}.soft{background:var(--accent);color:#fff;border-radius:6px;padding:7px 14px;font-size:12px;font-weight:700}
.chat{display:flex;flex-direction:column;height:calc(100vh - 92px);min-height:420px;max-width:860px;width:100%;margin:0 auto;background:var(--card);border-radius:16px;box-shadow:0 2px 14px rgba(10,35,33,.08);overflow:hidden}
.chathead{display:flex;align-items:center;gap:10px;padding:12px 16px;border-bottom:1px solid var(--line2)}.chathead>div{flex:1;line-height:1.3}.chathead small{display:block}
.msgs{flex:1;min-height:0;overflow-y:auto;display:flex;flex-direction:column-reverse;background:var(--soft2)}.talk{display:flex;flex-direction:column;gap:14px;padding:18px 16px;margin-bottom:auto}
.msg{display:flex;gap:8px;align-items:flex-start}.msg.me{justify-content:flex-end}.col{display:flex;flex-direction:column;gap:4px;align-items:flex-start;max-width:78%}
.face{width:32px;height:32px;flex:none;border-radius:50%;background:var(--accent);color:#fff;display:flex;align-items:center;justify-content:center;font-size:11px;font-weight:800}.face.you{background:#ff6b4a}
.bubble{padding:10px 14px;border-radius:16px;white-space:pre-wrap;overflow-wrap:anywhere}
.bubble.me{max-width:78%;background:var(--accent);color:#fff;border-top-right-radius:4px}.bubble.them{background:var(--card);border:1px solid var(--line);border-top-left-radius:4px}
.bubble hr{border:0;border-top:1px solid var(--line2);margin:8px 0}.choice{display:flex;gap:8px;margin-top:10px}
.why{display:flex;gap:10px;flex-wrap:wrap;align-items:flex-start;font-size:12px;color:var(--faint)}.why summary{cursor:pointer}.why ul{margin:6px 0;padding-left:18px;color:var(--muted)}
.chips{display:flex;gap:8px;flex-wrap:wrap;margin-top:6px}.chip{border:1px solid var(--accent);background:var(--card);color:var(--atext);border-radius:999px;padding:6px 12px;font:600 12px "Jakarta",system-ui;cursor:pointer}.chip:hover{background:var(--tint)}
.send{display:flex;gap:8px;padding:12px 16px;border-top:1px solid var(--line2)}.send input{flex:1;min-width:0;height:42px;border:1px solid var(--line);border-radius:999px;padding:0 18px;font:inherit;background:var(--soft2)}
.round{width:42px;height:42px;flex:none;border:0;border-radius:50%;background:var(--accent);display:flex;align-items:center;justify-content:center;cursor:pointer}.round:disabled{opacity:.4;cursor:default}
.typing{display:flex;gap:4px;padding:15px 14px}.typing i{width:7px;height:7px;border-radius:50%;background:var(--faint);animation:blink 1.2s infinite}
.typing i:nth-child(2){animation-delay:.2s}.typing i:nth-child(3){animation-delay:.4s}@keyframes blink{0%,60%,100%{opacity:.25}30%{opacity:1}}
.checkhead{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-bottom:6px}.grow{flex:1}
.check{display:grid;grid-template-columns:70px 130px minmax(0,1fr);gap:10px;padding:6px 0;border-top:1px solid var(--line2);align-items:center}.check .pill{justify-content:center}.check span:last-child{overflow-wrap:anywhere}
.rate{display:inline-flex;gap:4px}.thumb{border:1px solid var(--line);background:var(--card);border-radius:6px;padding:0 6px;cursor:pointer;opacity:.6}.thumb.on{opacity:1;border-color:var(--accent);background:var(--tint)}
.inline{display:inline-flex;gap:8px;flex-wrap:wrap;align-items:center}.inline input,label input{height:30px;border:1px solid var(--line);border-radius:6px;padding:0 8px;font:inherit}
@media(max-width:1100px){.board,.board.lower{grid-template-columns:minmax(0,1fr)}}
@media(max-width:899px){body{display:block}aside{width:auto}.split{grid-template-columns:minmax(0,1fr)}}
"""


def icon(name: str, color: str = "currentColor", size: int = 16) -> str:
    return (f'<svg aria-hidden="true" width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="{color}" '
            f'stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="{ICONS[name]}"/></svg>')


def pill(text: str, tone: str = "", dot: bool = False) -> str:
    return f'<span class="pill {tone}{" dot" if dot else ""}">{escape(text)}</span>'


def state_pill(turn: dict) -> str:
    return pill(*STATES[turn["state"]], dot=True)


def kind(name: str) -> tuple[str, str, str]:
    """(icon, colour, legend) of a span."""
    if name == "turn":
        return "chat", "#0a2321", "Turn"
    if "Chat" in name:
        return "spark", "#00a39e", "Model call"
    if name.startswith("agent"):
        return "bot", "#00857f", "Agent"
    if name.startswith("meko") or name.startswith("memory") or name == "rules pasted":
        return "search", "#a5684f", "Meko"
    if name.startswith("bank"):
        return "mem", "#7c5cbf", "Bank"
    return "audit", "#b7791f", "Customer"


def page(title: str, active: str, body: str, action: str = "") -> str:
    def nav(label: str, url: str, name: str) -> str:
        return f'<a class="nav{" on" if label == active else ""}" href="{url}">{icon(name)}{label}</a>'

    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
            f'<title>{escape(title)} · Show Your Work</title><style>{CSS}</style><script src="/app.js" defer></script></head><body><aside>'
            f'<div class="brand">{LOGO}Show Your Work</div>'
            '<div class="project"><span class="avatar">BA</span><span><small>PROJECT</small><br><b>Bank assistant</b></span></div>'
            f'<div class="heading">Use</div>{nav("Chat", "/chat", "bot")}<div class="heading">Observe</div>{nav("Traces", "/", "chat")}{nav("Comparison", "/compare", "chart")}{nav("Shared memory", "/memory", "mem")}{nav("Loan requests", "/loans", "audit")}'
            '<div class="about"><small>All data is invented. Layout from <a href="https://github.com/martia-es/memtrace">MemTrace</a>. '
            'Traces with OpenTelemetry, shared memory by Meko.</small></div></aside>'
            f'<div class="main"><header class="topbar"><h1>{escape(title)}</h1>{action}</header><div class="content">{body}</div></div></body></html>')


def kpis(items: list[tuple[str, str]]) -> str:
    return '<div class="kpis">' + "".join(f"<div><small>{name}</small><b>{value}</b></div>" for name, value in items) + "</div>"


MODES = {"meko": "With Meko", "none": "Without Meko"}


def mode_pill(backend: str) -> str:
    return pill(MODES[backend], "ok" if backend == "meko" else "")


SUGGESTIONS = ["¿Cuánto saldo tengo?", "¿Cuál es el máximo de un Bizum?", "Envía un Bizum de 20 euros al 600000001"]


def quality_pill(turn: dict) -> str:
    n = problems(turn.get("checks", []))
    if not n:
        return pill("OK", "ok")
    worst = "err" if any(state == "fail" for _, state, _ in turn["checks"]) else "warn"
    return pill(f"{n} to review", worst)


def rate(turn: dict, back: str) -> str:
    buttons = "".join(f'<button class="thumb{" on" if turn.get("rating") == value else ""}" name="rating" value="{value}" '
                      f'aria-label="{value} answer">{face}</button>' for value, face in (("good", "👍"), ("bad", "👎")))
    return (f'<form class="rate" method="post" action="/rate"><input type="hidden" name="trace" value="{escape(turn["id"])}">'
            f'<input type="hidden" name="from" value="{back}">{buttons}</form>')


def checklist(turn: dict) -> str:
    rows = "".join(f'<div class="check">{pill(MARKS[state][0], MARKS[state][1])}<b>{escape(name)}</b><span>{escape(detail)}</span></div>'
                   for name, state, detail in turn.get("checks", []))
    return (f'<div class="card"><div class="checkhead"><h2>Quality checks</h2>{quality_pill(turn)}'
            f'<span class="grow"></span><small>Was this answer good?</small>{rate(turn, "trace")}</div>{rows}</div>')


def chat_page(turns: list[dict], pending: tuple | None = None, error: str = "") -> str:
    """`turns` of the current chat, oldest first."""
    bot = f'<span class="face">{icon("bot", "#fff", 18)}</span>'

    def mine(text: str) -> str:
        return f'<div class="msg me"><div class="bubble me">{escape(text)}</div><span class="face you">AT</span></div>'

    def theirs(inside: str, under: str = "") -> str:
        return f'<div class="msg">{bot}<div class="col"><div class="bubble them">{inside}</div>{under}</div></div>'

    def told(t: dict) -> str:
        used = "".join(f"<li>{escape(m)}</li>" for m in t["memories"])
        why = (f'<div class="why"><span>{when(t["start"]).astimezone():%H:%M}</span>{pill(t["agent"].title() or "-")}'
               f'{state_pill(t) if t["state"] == "error" else ""}<details><summary>{len(t["memories"])} memories used</summary>'
               f'<ul>{used}</ul></details><a href="/trace?id={escape(t["id"])}">Why this answer →</a>'
               f'<a href="/trace?id={escape(t["id"])}">{quality_pill(t)}</a>{rate(t, "chat")}</div>')
        return mine(t["question"]) + theirs(escape(t["answer"] or "No answer"), why)

    body = "".join(map(told, turns))
    if pending:
        message, action, said = pending
        ask = ((f"{escape(said)}<hr>" if said else "") + f'<b>Confirm: {escape(action)}?</b>'
               '<form class="choice" method="post" action="/chat"><button class="btn" name="confirm" value="yes">Confirm</button>'
               '<button class="btn secondary" name="confirm" value="no">Cancel</button></form>')
        body += mine(message) + theirs(ask)
    if not body:
        chips = "".join(f'<button class="chip" name="message" value="{escape(text)}">{escape(text)}</button>' for text in SUGGESTIONS)
        body = theirs("Hola Ana, soy el asistente de tu banco. ¿En qué te ayudo?", f'<form class="chips" method="post" action="/chat">{chips}</form>')
    if error:
        body += f'<div class="alert">{escape(error)}</div>'
    new = "" if pending else '<form method="post" action="/chat"><button class="btn secondary" name="new" value="1">New chat</button></form>'
    locked = " disabled" if pending else ""
    hint = "Confirm or cancel first" if pending else "Write a message"
    window = (f'<div class="chat"><div class="chathead">{bot}<div><b>Bank assistant</b><small>Reception · Operations · Advisor</small></div>{new}</div>'
              # column-reverse keeps the newest message in view without any script
              f'<div class="msgs"><div class="talk">{body}</div></div>'
              f'<form class="send" method="post" action="/chat"><input name="message" aria-label="Message" placeholder="{hint}" '
              f'required maxlength="500" autocomplete="off" autofocus{locked}><button class="round" aria-label="Send"{locked}>'
              f'{icon("send", "#fff", 18)}</button></form></div>')
    return page("Chat", "Chat", window)


def overview(all_turns: list[dict], mode: str = "all") -> str:
    turns = [t for t in all_turns if mode in ("all", t["backend"])]
    tabs = "".join(f'<a class="{"on" if key == mode else ""}" href="/?mode={key}">{label} {sum(key in ("all", t["backend"]) for t in all_turns)}</a>'
                   for key, label in [("all", "All"), ("meko", "With Meko"), ("none", "Without Meko")])
    if not turns:
        return page("Traces", "Traces", '<div class="card">No traces yet. Start in <a href="/chat">Chat</a>.</div>')
    rows = "".join(
        f'<tr{" class=flag" if t["state"] == "error" else ""}><td style="max-width:460px">'
        f'<a class="title" href="/trace?id={escape(t["id"])}">{escape(t["question"])}</a>'
        f'<small>{escape(t["answer"][:90]) or "No answer"}</small></td><td>{mode_pill(t["backend"])}</td><td>{escape(t["agent"].title() or "-")}</td>'
        f'<td>{state_pill(t)}</td><td>{quality_pill(t)}</td><td class="num">{len(t["memories"])}</td><td class="num">{t["tokens"]:,}</td>'
        f'<td class="num">{t["seconds"]:.2f} s</td><td class="num">{when(t["start"]).astimezone():%d %b %H:%M}</td></tr>' for t in turns)
    body = (kpis([("Traces", str(len(turns))), ("Errors", str(sum(t["state"] == "error" for t in turns))),
                  ("Median duration", f'{statistics.median(t["seconds"] for t in turns):.2f} s'),
                  ("Tokens", f'{sum(t["tokens"] for t in turns):,}')])
            + f'<div class="toolbar"><span class="seg">{tabs}</span></div>'
            + '<div class="tablewrap"><table><thead><tr><th>Customer message</th><th>Memory</th><th>Agent</th><th>Status</th><th>Quality</th><th class="num">Memories</th>'
              f'<th class="num">Tokens</th><th class="num">Duration</th><th class="num">When</th></tr></thead><tbody>{rows}</tbody></table>'
              f'<div class="foot">{len(turns)} trace(s), newest first</div></div>')
    return page("Traces", "Traces", body)


def pretty(value) -> str:
    if not isinstance(value, str):
        return json.dumps(value, ensure_ascii=False, indent=2)
    try:
        return json.dumps(json.loads(value), ensure_ascii=False, indent=2)
    except json.JSONDecodeError:
        return value


def message(role: str, text: str) -> str:
    return f'<div class="message"><div class="role">{escape(role)}</div><pre>{escape(text)}</pre></div>'


def panel(title: str, content: str) -> str:
    return f'<details class="io" open><summary>{title}</summary>{content or "<p><small>Nothing recorded.</small></p>"}</details>'


def chat_messages(raw: str) -> str:
    """The gen_ai.*.messages format: a list of {role, parts}."""
    try:
        out = ""
        for item in json.loads(raw):
            parts = item.get("parts", [])
            calls = [p for p in parts if p.get("type") == "tool_call"]
            for part in parts:
                if part.get("type") == "tool_call":
                    out += message("proposes " + part["name"], pretty(part.get("arguments", {})))
                elif not (calls and '"tool_use"' in part.get("content", "")):  # LangChain repeats the call as text
                    out += message(item.get("role", ""), str(part.get("content", "")))
        return out
    except (json.JSONDecodeError, AttributeError, TypeError, KeyError):
        return message("raw", raw)


def why(turn: dict) -> str:
    """The story of one answer, in the order it happened."""
    memories = "".join(f"<li>{escape(m)}</li>" for m in turn["memories"]) or "<li>Nothing</li>"
    steps = [("Who handled it", f'Reception passed it to the <b>{escape(turn["agent"] or "?")}</b> agent.'),
             ("What the bank said", f'<div class="message"><pre>{escape(turn["bank_data"])}</pre></div>'),
             ("What Meko remembered" if turn["backend"] == "meko" else "Without Meko: every rule pasted", f"<ul>{memories}</ul>")]
    if turn["proposed"]:
        steps.append(("What the agent proposed", f'<div class="message"><pre>{escape(pretty(turn["proposed"]))}</pre></div>'))
    if turn["result"]:
        steps.append(("What happened", escape(turn["result"])))
    steps.append(("What the customer read", escape(turn["answer"]) or "No answer: something failed."))
    cards = "".join(f'<div class="doc"><div class="top"><b>{n}. {title}</b></div>{content}</div>' for n, (title, content) in enumerate(steps, 1))
    return f'<div class="card"><h2>Why this answer</h2>{cards}</div>'


def waterfall(turn: dict, selected: str) -> str:
    start, total = when(turn["start"]), max(turn["seconds"], 0.001)
    ids = {s["id"]: s for s in turn["spans"]}
    rows = ""
    for span in turn["spans"]:
        depth, parent = 0, span.get("parent_id")
        while parent in ids:
            depth, parent = depth + 1, ids[parent].get("parent_id")
        left = (when(span["start_time"]) - start).total_seconds() / total * 100
        width = seconds(span) / total * 100
        icon_name, color, _ = kind(span["name"])
        label = "Claude" if "Chat" in span["name"] else span["name"].replace("meko conversation_add_message", "meko save turn")
        rows += (f'<a class="wf{" on" if span["id"] == selected else ""}" href="/trace?{urlencode({"id": turn["id"], "span": span["id"]})}">'
                 f'<span class="name mono" style="padding-left:{4 + depth * 14}px">{icon(icon_name, color, 13)}{escape(label)}</span>'
                 f'<span class="lane"><i style="left:{min(left, 99):.2f}%;width:{width:.2f}%;background:{color}"></i></span>'
                 f'<span class="time mono">{seconds(span):.2f} s</span></a>')
    ticks = "".join(f"<span>{total * p / 100:.1f} s</span>" for p in (0, 50, 100))
    seen = {kind(s["name"])[2]: kind(s["name"])[1] for s in turn["spans"]}
    legend = "".join(f'<small><i style="background:{color}"></i>{label}</small>' for label, color in seen.items())
    return (f'<div class="card"><h2>Waterfall</h2><small>Click a step to see what went in and out</small>'
            f'<div class="wf head"><span class="name"></span><span class="lane ticks mono">{ticks}</span><span class="time"></span></div>'
            f'{rows}<div class="legend">{legend}</div></div>')


def inspector(span: dict) -> str:
    attributes = span["attributes"]
    icon_name, color, label = kind(span["name"])
    if "gen_ai.input.messages" in attributes:
        source = panel("Instructions", chat_messages(json.dumps([{"role": "system", "parts": json.loads(attributes.get("gen_ai.system_instructions", "[]"))}])))
        source += panel("Input", chat_messages(attributes["gen_ai.input.messages"]))
        result = panel("Output", chat_messages(attributes.get("gen_ai.output.messages", "[]")))
    else:
        source = panel("Input", message("input", pretty(attributes["input.value"])) if "input.value" in attributes else "")
        result = panel("Output", message("output", pretty(attributes["output.value"])) if "output.value" in attributes else "")
    shown = {k: v for k, v in attributes.items()
             if not k.startswith("traceloop.") and not k.endswith((".value", ".messages", "system_instructions"))}
    pairs = "".join(f"<span>{escape(k)}</span><span>{escape(str(v))}</span>" for k, v in shown.items())
    error = span.get("status", {}).get("description", "")
    warning = f'<div class="alert">{escape(error)}</div>' if error else ""
    return (f'<div class="card"><div style="display:flex;gap:10px;align-items:center"><span class="kind" style="width:30px;height:30px;background:{color}22">{icon(icon_name, color)}</span>'
            f'<b class="mono" style="font-size:15px">{escape(span["name"])}</b>{pill(label)}</div>{warning}{source}{result}'
            f'<div style="padding-top:12px"><span class="seg"><a class="on">Attributes {len(shown)}</a></span><div class="kv">{pairs}</div></div></div>')


def detail(turn: dict, span_id: str, extra: str = "") -> str:
    span = next((s for s in turn["spans"] if s["id"] == span_id), None)
    boxes = "".join(f'<div class="box"><small>{name}</small><b>{value}</b></div>' for name, value in
                    [("Duration", f'{turn["seconds"]:.2f} s'), ("Tokens", f'{turn["tokens"]:,}'),
                     ("Spans", len(turn["spans"])), ("Memories", len(turn["memories"])), ("Cost", f'${cost_of(turn):.6f}')])
    body = (f'<div class="card header"><div style="min-width:0;flex:1"><h2>{escape(turn["question"])}</h2>{state_pill(turn)} '
            f'{mode_pill(turn["backend"])} <span class="mono">{escape(turn["id"][2:14])}</span></div><div class="boxes">{boxes}</div></div>'
            f'{checklist(turn)}{"" if span else extra}<div class="split">{waterfall(turn, span_id)}{inspector(span) if span else why(turn)}</div>')
    back = f'<a href="/trace?id={escape(turn["id"])}">Why this answer</a> &nbsp; ' if span else ""
    return page("Trace", "Traces", body, f'<span>{back}<a href="/">← Traces</a></span>')


ACCENT, BRAND, CORAL, SOFT, INKC = "#00857f", "#00b3ad", "#ff6b4a", "#c8f0ee", "#0a2321"
SIDES = [("none", "Without Meko", CORAL), ("meko", "With Meko", ACCENT)]


def curve(values: list[float], width: float, height: float, top: float, bottom: float = 0.0) -> tuple[str, list]:
    """A smooth line through the values, and where each one lands."""
    span = (top - bottom) or 1
    step = width / max(len(values) - 1, 1)
    points = [(i * step, height - (value - bottom) / span * height) for i, value in enumerate(values)]
    path = f"M{points[0][0]:.1f} {points[0][1]:.1f}"
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        middle = (x0 + x1) / 2
        path += f" C{middle:.1f} {y0:.1f} {middle:.1f} {y1:.1f} {x1:.1f} {y1:.1f}"
    return path, points


def spark(values: list[float], color: str, key: str) -> str:
    low, high = min(values), max(values)
    pad = max((high - low) * .25, high * .25) or 1  # never zoom in on tiny differences
    path, _ = curve(values, 120, 44, high + pad, low - pad)
    return (f'<svg width="120" height="48" viewBox="0 -2 120 48" aria-hidden="true"><defs><linearGradient id="{key}" x1="0" y1="0" x2="0" y2="1">'
            f'<stop offset="0" stop-color="{color}" stop-opacity=".25"/><stop offset="1" stop-color="{color}" stop-opacity="0"/></linearGradient></defs>'
            f'<path d="{path} L120 46 L0 46Z" fill="url(#{key})"/><path d="{path}" fill="none" stroke="{color}" stroke-width="2"/></svg>')


def tile(title: str, figures: dict, total: str, series: str, form: str, color: str, lower_is_better: bool) -> str:
    none, meko = figures["none"][total], figures["meko"][total]
    change = (meko / none - 1) * 100 if none else 0
    tone = "flat" if round(change) == 0 else ("good" if (change < 0) == lower_is_better else "bad")
    arrow = "→" if tone == "flat" else ("↓" if change < 0 else "↑")
    return (f'<div class="box2"><small>{title}</small><div class="row2"><b class="big">{form.format(meko)}</b>'
            f'{spark([r[series] for r in figures["meko"]["by_run"]], color, series)}</div>'
            f'<small class="{tone}">{arrow} {abs(change):.0f}%</small> <small>vs {form.format(none)} without Meko</small></div>')


def bubbles(agents: dict) -> str:
    total = sum(agents.values()) or 1
    spots = [(215, 112, ACCENT, "#fff"), (335, 78, BRAND, "#fff"), (95, 150, CORAL, "#fff"), (320, 172, SOFT, INKC)]
    ranked = sorted(agents.items(), key=lambda item: -item[1])
    circles, keys = "", ""
    for (name, value), (x, y, fill, ink) in zip(ranked, spots):
        share = value / total
        radius = max(30, 105 * share ** .5)  # the area follows the share
        circles += (f'<circle cx="{x}" cy="{y}" r="{radius:.0f}" fill="{fill}" stroke="#fff" stroke-width="3"><title>{escape(name)}: {value:,} tokens</title></circle>'
                    f'<text x="{x}" y="{y + 7}" text-anchor="middle" font-size="{14 + share * 16:.0f}" font-weight="800" fill="{ink}">{share:.0%}</text>')
        keys += f'<small><i style="background:{fill}"></i>{escape(name.title())}</small>'
    return (f'<div class="box2"><small>Tokens by agent, with Meko</small><svg viewBox="0 0 430 225" width="100%" role="img" '
            f'aria-label="Share of tokens by agent">{circles}</svg><div class="keys center">{keys}</div></div>')


def overview_chart(figures: dict) -> str:
    top = max(r["seconds"] for side, _, _ in SIDES for r in figures[side]["by_run"]) * 1.2
    grid = "".join(f'<line x1="34" x2="540" y1="{200 - 180 * p:.0f}" y2="{200 - 180 * p:.0f}" stroke="#e5f1ef"/>'
                   f'<text x="0" y="{204 - 180 * p:.0f}" font-size="11" fill="#6f8a87">{top * p:.1f}s</text>' for p in (0, .25, .5, .75, 1))
    lines = ""
    for side, label, color in SIDES:
        values = [r["seconds"] for r in figures[side]["by_run"]]
        path, points = curve(values, 490, 180, top)
        dash = ' stroke-dasharray="5 4"' if side == "none" else ""
        dots = "".join(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="#fff" stroke="{color}" stroke-width="2"><title>Run {i + 1}, {label}: {values[i]:.2f} s</title></circle>'
                       for i, (x, y) in enumerate(points))
        lines += f'<g transform="translate(42,20)"><path d="{path}" fill="none" stroke="{color}" stroke-width="2.2"{dash}/>{dots}</g>'
    count = len(figures["meko"]["by_run"])
    ticks = "".join(f'<text x="{42 + i * 490 / max(count - 1, 1):.0f}" y="222" font-size="11" fill="#6f8a87" text-anchor="middle">{i + 1}</text>' for i in range(count))
    keys = "".join(f'<small><i style="background:{color}"></i>{label}</small>' for _, label, color in SIDES)
    return (f'<div class="box2"><div class="row2"><small>Latency per run (median)</small><div class="keys">{keys}</div></div>'
            f'<svg viewBox="0 0 540 228" width="100%" role="img" aria-label="Median latency of each run">{grid}{lines}{ticks}</svg>'
            '<div class="row2"><small>Every attempt is in the CSV file.</small><a class="soft" href="/benchmark.csv">Download CSV</a></div></div>')


def stat(title: str, value: str, share: float, note: str, color: str) -> str:
    return (f'<div class="mini"><small>{title}</small><b>{value}</b><div class="row2"><span class="meter"><i style="width:{share * 100:.0f}%;background:{color}"></i></span>'
            f'<small>{note}</small></div></div>')


def compare_page(figures: dict, questions: list[str]) -> str:
    if not figures:
        return page("Comparison", "Comparison", '<div class="card">No benchmark yet. Run <code>python benchmark.py</code>.</div>')
    none, meko = figures["none"], figures["meko"]
    tiles = (tile("Tokens per task", figures, "tokens_per_task", "tokens", "{:,.0f}", BRAND, True)
             + tile("Median latency", figures, "median_seconds", "seconds", "{:.2f}s", CORAL, True)
             + tile("Cost per 1,000 tasks", figures, "cost_per_1000", "cost", "${:.3f}", ACCENT, True)
             + tile("Correct answers", figures, "quality", "quality", "{:.0%}", BRAND, False))

    listed = ""
    for case in sorted(meko["cases"]):
        tries = meko["cases"][case]
        mine = sum(t["tokens"] for t in tries) / len(tries)
        other = sum(t["tokens"] for t in none["cases"][case]) / len(none["cases"][case])
        listed += (f'<a class="mini" href="/trace?id={escape(tries[-1]["id"])}"><small class="clip">{escape(questions[case])}</small>'
                   f'<div class="row2"><span><b>{mine:,.0f}</b> <small>tokens · {(mine / other - 1) * 100:+.0f}%</small></span>'
                   f'{spark([t["tokens"] for t in tries], ACCENT, f"case{case}")}</div></a>')

    found = sum(bool(t["correct"]) for tries in meko["cases"].values() for t in tries)
    stats = (stat("Tokens used with Meko", f'{meko["tokens"]:,.0f}', meko["tokens"] / none["tokens"], f'of {none["tokens"]:,.0f}', ACCENT)
             + stat("Correct with Meko", f"{found}", found / meko["tasks"], f'of {meko["tasks"]}', BRAND)
             + stat("Time in Meko search", f'{meko["search_seconds"]:.2f}s', meko["search_seconds"] / (meko["search_seconds"] + meko["model_seconds"] or 1),
                    "of the task", CORAL))

    body = (f'<div><h2 class="hello">With Meko vs without</h2><small>{meko["tasks"]} tasks per mode · {meko["runs"]} runs · 3 agents</small></div>'
            f'<div class="board"><div class="tiles">{tiles}</div>{bubbles(meko["agents"])}</div>'
            f'<div class="board lower"><div class="box2 scroll"><small>Questions</small>{listed}</div>{overview_chart(figures)}'
            f'<div class="box2"><small>Statistics</small>{stats}</div></div>'
            '<small>"Correct" means the answer contains the expected figure or proposes the right action: a coarse check. '
            'Cost counts only the model, not Meko.</small>')
    return page("Comparison", "Comparison", body)
