"""The dashboard: `python -m web.server`, then http://127.0.0.1:8765. Chat with the agents, see why they answered, correct a rule."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from benchmark import CASES
from main import load_env
from telemetry import start, step

from . import actions, pages, views
from .chat import Chat
from .traces import as_csv, compare, corrections, held_by_meko, read, recorded, turns

HOST = "127.0.0.1:8765"
SCRIPT = Path(__file__).parent / "static" / "app.js"
CHAT = Chat()
# a fixed list: nothing else on disk is ever served
FONTS = {f"/font/{name}": Path(__file__).parent / "static" / name for name in ("sans.woff2", "mono.woff2")}


def attached(spans: list[dict], trace: str) -> dict:
    """The latest result of each tool used on one trace."""
    out = {}
    for name in ("attribution", "time machine", "audit report"):
        for found in recorded(spans, name):
            if found.get("traced") == trace:
                text = found.get("output.value")
                if name == "attribution":
                    out[name] = json.loads(text)
                elif name == "time machine":
                    out[name] = {**json.loads(text), "day": found["day"]}
                else:
                    out[name] = found
    return out


def memory_view(spans: list[dict], editing: str = "", error: str = "", shown: dict | None = None) -> str:
    history = turns(spans)
    held = held_by_meko(spans)
    uses, unanswered = {}, []
    for turn in history:
        for text in set(turn["memories"]):
            uses[text] = uses.get(text, 0) + 1
        weak = any(name == "Rule behind it" and state != "ok" for name, state, _ in turn["checks"])
        if weak and turn["question"] not in unanswered:
            unanswered.append(turn["question"])
    done = {a["input.value"] for a in recorded(spans, "rule added")}
    status = [s for s in recorded(spans, "meko selflearning_status") if s.get("output.value")]
    quality = json.loads(status[-1]["output.value"]).get("quality") if status else None
    return pages.memory_page(held, corrections(spans), uses, [q for q in unanswered if q not in done][:5], quality,
                             editing, error, shown)


def route(path: str) -> str | None:
    url = urlparse(path)
    args = {k: v[0] for k, v in parse_qs(url.query).items()}
    spans = read()
    if url.path == "/":
        mode = args.get("mode", "all")
        return views.overview(turns(spans), mode if mode in views.MODES else "all")
    if url.path == "/chat":
        mine = [t for t in turns(spans) if CHAT.conversation_id and t["conversation"] == CHAT.conversation_id]
        return views.chat_page(mine[::-1], CHAT.pending, CHAT.error)
    if url.path == "/compare":
        return views.compare_page(compare(turns(spans)), [question for question, _ in CASES])
    if url.path == "/memory":
        return memory_view(spans, args.get("edit", ""))
    if url.path == "/loans":
        return pages.loans_page(actions.requests(spans))
    turn = next((t for t in turns(spans) if t["id"] == args.get("id")), None) if url.path == "/trace" else None
    if not turn:
        return None
    extra = pages.evidence(turn, attached(spans, turn["id"]), corrections(spans))
    return views.detail(turn, args.get("span", ""), extra)


def post(path: str, form: dict) -> tuple[str, str]:
    """Does what the button asked. Returns a page to show, or the address to go to."""
    spans = read()
    turn = next((t for t in turns(spans) if t["id"] == form.get("trace")), None)
    if path == "/chat":
        if "new" in form:
            CHAT.new()
        elif "confirm" in form:
            CHAT.confirm(form["confirm"] == "yes")
        else:
            CHAT.send(form.get("message", "").strip()[:500])
        return "", "/chat#end"
    if path == "/memory":
        if form.get("do") == "preview":
            found = actions.preview(form.get("id", ""), form.get("text", ""), form.get("from", ""), turns(spans))
            return memory_view(read(), form["id"], shown={**found, "text": form["text"], "from": form.get("from", "")}), ""
        actions.save_rule(form.get("id", ""), form.get("text", ""), form.get("from", ""))
        return "", "/memory"
    if path == "/draft":
        question = form.get("question", "")[:500]
        return memory_view(spans, shown={"question": question, "draft": actions.draft(question)}), ""
    if path == "/learn":
        actions.add_rule(form.get("text", ""), form.get("question", "")[:500])
        return "", "/memory"
    if path == "/learning":
        actions.learning()
        return "", "/memory"
    if path == "/loans":
        actions.decide(form.get("request", ""), form.get("verdict", ""), form.get("reason", ""))
        return "", "/loans"
    if not turn:
        raise ValueError("That trace does not exist.")
    if path == "/rate":
        if form.get("rating") not in ("good", "bad"):
            raise ValueError("Unknown rating.")
        with step("customer rating", **{"rated.trace": turn["id"], "rating": form["rating"]}):
            pass
        return "", "/chat#end" if form.get("from") == "chat" else f"/trace?id={turn['id']}"
    if path == "/attribution":
        actions.which_memory(turn)
    elif path == "/time":
        actions.on_day(turn, form.get("day", ""))
    else:
        actions.report(turn)
    return "", f"/trace?id={turn['id']}"


POSTS = ("/chat", "/memory", "/draft", "/learn", "/learning", "/loans", "/rate", "/attribution", "/time", "/report")


class Handler(BaseHTTPRequestHandler):
    def reply(self, status: int, body: bytes, kind: str = "text/html; charset=utf-8") -> None:
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.headers.get("Host") != HOST:  # blocks DNS rebinding
            return self.reply(403, b"forbidden")
        if self.path in FONTS:
            return self.reply(200, FONTS[self.path].read_bytes(), "font/woff2")
        if self.path == "/app.js":
            return self.reply(200, SCRIPT.read_bytes(), "text/javascript; charset=utf-8")
        if self.path == "/benchmark.csv":
            return self.reply(200, as_csv(turns(read())).encode(), "text/csv; charset=utf-8")
        if self.path.startswith("/report?"):
            wanted = parse_qs(urlparse(self.path).query).get("id", [""])[0]
            kept = next((p for p in actions.REPORTS.glob("*.md") if p.stem == wanted), None)
            return self.reply(200, kept.read_bytes(), "text/plain; charset=utf-8") if kept else self.reply(404, b"not found")
        body = route(self.path)
        self.reply(200, body.encode()) if body else self.reply(404, b"not found")

    def do_POST(self):
        # Origin stops another site open in the same browser from writing through this one
        if self.headers.get("Host") != HOST or self.headers.get("Origin") != f"http://{HOST}" or self.path not in POSTS:
            return self.reply(403, b"forbidden")
        length = min(int(self.headers.get("Content-Length") or 0), 20_000)
        form = {k: v[0] for k, v in parse_qs(self.rfile.read(length).decode()).items()}
        try:
            body, to = post(self.path, form)
        except Exception as error:  # shown on a page: a bad value, or Meko or the model not answering
            print(repr(error))
            message = str(error) if isinstance(error, ValueError) else "It did not work. See data/web.log."
            spans = read()
            if self.path == "/loans":
                return self.reply(400, pages.loans_page(actions.requests(spans), message).encode())
            return self.reply(400, memory_view(spans, error=message).encode())
        if body:
            return self.reply(200, body.encode())
        self.send_response(303)
        self.send_header("Location", to)
        self.end_headers()


if __name__ == "__main__":
    load_env()
    start()
    print(f"http://{HOST}")
    ThreadingHTTPServer(("127.0.0.1", 8765), Handler).serve_forever()
