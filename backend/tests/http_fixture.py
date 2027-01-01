"""Independent synthetic target. No QueryFlight imports, request logs or database."""

import json
import os
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock
from urllib.parse import parse_qs, urlsplit

lock = Lock()
stats = dict(started=0, completed=0, live=0, peak=0)


class Fixture(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def reply(self, code, data=b"ok", headers=None):
        self.send_response(code)
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def handle_request(self):
        parts = urlsplit(self.path)
        params = parse_qs(parts.query)
        if parts.path == "/openapi.json":
            spec = Path(__file__).with_name("openapi.json")
            if not spec.exists():
                spec = Path(__file__).resolve().parents[2] / "examples/integration/openapi.json"
            return self.reply(200, spec.read_bytes(), {"Content-Type": "application/json"})
        if parts.path == "/stats":
            with lock:
                return self.reply(200, json.dumps(stats).encode())
        with lock:
            stats["started"] += 1
            stats["live"] += 1
            stats["peak"] = max(stats["peak"], stats["live"])
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 <= length <= 16384:
                self.close_connection = True
                return self.reply(413)
            body = self.rfile.read(length)
            time.sleep(min(2, max(0, int(params.get("ms", ["0"])[0]) / 1000)))
            path = parts.path
            if path == "/limited":
                return self.reply(429, headers={"Retry-After": "30"})
            if path == "/gate":
                return self.reply(503 if os.getenv("FIXTURE_REGRESSED") == "1" else 200)
            if path == "/disconnect":
                self.close_connection = True
                return
            if path == "/redirect":
                return self.reply(302, headers={"Location": "/ok"})
            if path == "/large":
                return self.reply(200, b"x" * 1048577)
            if path == "/encoded":
                return self.reply(200, b"unused", {"Content-Encoding": "gzip"})
            if path == "/headers":
                return self.reply(200, headers={"X-Long": "x" * 9000})
            if path == "/items/7":
                auth = (
                    self.headers.get("Authorization") in ("Bearer synthetic", "Basic dTpw")
                    or self.headers.get("X-Fixture-Key") == "synthetic"
                    or params.get("key") == ["synthetic"]
                )
                if not auth:
                    return self.reply(401)
                valid = (
                    self.command in ("POST", "PUT", "PATCH", "DELETE")
                    and self.headers.get("X-Case") == "ok"
                    and params.get("page") == ["2"]
                    and body in (b'{"item":7}', b"item=7", b"sample")
                )
                return self.reply(201 if valid else 400)
            return self.reply({"/ok": 200, "/bad": 400, "/error": 503}.get(path, 404))
        except (BrokenPipeError, ConnectionResetError):
            pass
        finally:
            with lock:
                stats["completed"] += 1
                stats["live"] -= 1

    do_GET = do_POST = do_PUT = do_DELETE = do_PATCH = do_HEAD = do_OPTIONS = handle_request


class Server(ThreadingHTTPServer):
    request_queue_size = 64

    def handle_error(self, *args):
        pass


if __name__ == "__main__":
    with Server(
        (
            sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1",
            int(sys.argv[2]) if len(sys.argv) > 2 else 9090,
        ),
        Fixture,
    ) as server:
        print(server.server_port, flush=True)
        server.serve_forever()
