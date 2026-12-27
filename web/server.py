"""The dashboard: `python -m web.server`, then http://127.0.0.1:8765. It only reads."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from benchmark import CASES

from . import views
from .traces import as_csv, compare, held_by_meko, read, turns

HOST = "127.0.0.1:8765"
# a fixed list: nothing else on disk is ever served
FONTS = {f"/font/{name}": Path(__file__).parent / "static" / name for name in ("sans.woff2", "mono.woff2")}


def route(path: str) -> str | None:
    url = urlparse(path)
    args = {k: v[0] for k, v in parse_qs(url.query).items()}
    spans = read()
    if url.path == "/":
        mode = args.get("mode", "all")
        return views.overview(turns(spans), mode if mode in views.MODES else "all")
    if url.path == "/compare":
        return views.compare_page(compare(turns(spans)), [question for question, _ in CASES])
    if url.path == "/memory":
        return views.memory_page(held_by_meko(spans))
    turn = next((t for t in turns(spans) if t["id"] == args.get("id")), None) if url.path == "/trace" else None
    return views.detail(turn, args.get("span", "")) if turn else None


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
        if self.path == "/benchmark.csv":
            return self.reply(200, as_csv(turns(read())).encode(), "text/csv; charset=utf-8")
        body = route(self.path)
        self.reply(200, body.encode()) if body else self.reply(404, b"not found")


if __name__ == "__main__":
    print(f"http://{HOST}")
    ThreadingHTTPServer(("127.0.0.1", 8765), Handler).serve_forever()
