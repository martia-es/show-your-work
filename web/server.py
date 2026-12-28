"""The dashboard: `python -m web.server`, then http://127.0.0.1:8765. Chat with the agents, see why they answered, correct a rule."""
import asyncio
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from benchmark import CASES
from main import load_env
from memory import connect
from telemetry import start, step

from . import views
from .chat import Chat
from .traces import as_csv, compare, corrections, held_by_meko, read, turns

HOST = "127.0.0.1:8765"
SCRIPT = Path(__file__).parent / "static" / "app.js"
CHAT = Chat()
# a fixed list: nothing else on disk is ever served
FONTS = {f"/font/{name}": Path(__file__).parent / "static" / name for name in ("sans.woff2", "mono.woff2")}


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
        return views.memory_page(held_by_meko(spans), corrections(spans), args.get("edit", ""))
    turn = next((t for t in turns(spans) if t["id"] == args.get("id")), None) if url.path == "/trace" else None
    return views.detail(turn, args.get("span", "")) if turn else None


async def save_rule(memory_id: str, before: str, after: str) -> None:
    async with connect() as memory:
        with step("rule corrected", **{"input.value": before, "output.value": after}):
            await memory.update(memory_id, after)
        await memory.everything()  # records the new listing, which is what the page shows


def correct(form: dict) -> None:
    """Only a bank rule that is on the page can be changed, and it stays a bank rule."""
    memory_id, text = form.get("id", ""), " ".join(form.get("text", "").split())
    before = next((m["text"] for m in held_by_meko(read()) if m["id"] == memory_id), "")
    if not before.startswith("Policy:") or not text.startswith("Policy:") or len(text) > 1000:
        raise ValueError("A rule must start with 'Policy:' and be at most 1000 characters.")
    if text != before:
        asyncio.run(save_rule(memory_id, before, text))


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
        body = route(self.path)
        self.reply(200, body.encode()) if body else self.reply(404, b"not found")

    def do_POST(self):
        # Origin stops another site open in the same browser from changing a rule
        if self.headers.get("Host") != HOST or self.headers.get("Origin") != f"http://{HOST}" or self.path not in ("/memory", "/chat"):
            return self.reply(403, b"forbidden")
        length = min(int(self.headers.get("Content-Length") or 0), 20_000)
        form = {k: v[0] for k, v in parse_qs(self.rfile.read(length).decode()).items()}
        if self.path == "/chat":
            if "new" in form:
                CHAT.new()
            elif "confirm" in form:
                CHAT.confirm(form["confirm"] == "yes")
            else:
                CHAT.send(form.get("message", "").strip()[:500])
            return self.redirect("/chat#end")
        try:
            correct(form)
        except Exception as error:  # shown on the page: a bad rule, or Meko not answering
            spans = read()
            message = str(error) if isinstance(error, ValueError) else "Meko did not save the rule. See data/web.log."
            print(repr(error))
            return self.reply(400, views.memory_page(held_by_meko(spans), corrections(spans), error=message).encode())
        self.redirect("/memory")

    def redirect(self, to: str) -> None:
        self.send_response(303)
        self.send_header("Location", to)
        self.end_headers()


if __name__ == "__main__":
    load_env()
    start()
    print(f"http://{HOST}")
    ThreadingHTTPServer(("127.0.0.1", 8765), Handler).serve_forever()
