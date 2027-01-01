"""Real loopback CLI, HTTP receiver and connection-local disposable PostgreSQL records."""

import base64
import json
import os
import secrets
import socket
import subprocess
import sys
import threading
import time
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit

import psycopg
import pytest
import uvicorn
from fastapi import FastAPI

from app import benchmarks
from app.import_document import parse


@contextmanager
def local_service():
    app = FastAPI()
    app.state.benchmarks = benchmarks.Benchmarks(
        SimpleNamespace(lifecycle=threading.BoundedSemaphore(1))
    )
    app.include_router(benchmarks.router)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        server = uvicorn.Server(uvicorn.Config(app, access_log=False, log_config=None, ws="none"))
        runner = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        runner.start()
        try:
            for _ in range(500):
                if server.started:
                    break
                time.sleep(0.01)
            assert server.started
            yield f"http://127.0.0.1:{port}"
        finally:
            server.should_exit = True
            runner.join(5)
            assert not runner.is_alive()


def test_sequence_preview_requires_valid_json(tmp_path, monkeypatch):
    with local_service() as service:
        monkeypatch.setenv("QF_API_TARGETS", f"{service}=127.0.0.1")
        path = tmp_path / "workload.json"
        command = [
            sys.executable,
            str(Path(__file__).resolve().parents[1] / "cli.py"),
            "--service",
            service,
            "--json",
            "benchmark",
            str(path),
            "--preview",
        ]
        for content_type, body, valid in [
            ("application/json", '{"item":"fixture-{{qf:sequence}}"}', True),
            ("application/x-www-form-urlencoded", "item={{qf:sequence}}", True),
            ("application/json", '{"private-marker":{{qf:sequence}}}', False),
        ]:
            endpoint = dict(
                id="example",
                name="Example",
                method="POST",
                url=service,
                body=body,
                content_type=content_type,
            )
            path.write_text(json.dumps(dict(endpoint=endpoint)))
            result = subprocess.run(command, capture_output=True, timeout=15, text=True)
            assert "private-marker" not in result.stdout + result.stderr
            if valid:
                assert result.returncode == 0
                assert json.loads(result.stdout)["confirmation_required"] is True
            else:
                assert result.returncode == 2
                assert "inside a quoted string" in result.stderr
                assert not result.stdout


@pytest.mark.integration
@pytest.mark.skipif(os.getenv("RUN_POSTGRES_TESTS") != "1", reason="Disposable PostgreSQL only")
def test_cli_independent_crud(tmp_path, monkeypatch, caplog):
    assert os.environ["POSTGRES_DB"] == "queryflight_test"
    with psycopg.connect(
        host=os.environ["POSTGRES_HOST"],
        port=os.environ["POSTGRES_PORT"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        dbname="queryflight_test",
        autocommit=True,
        connect_timeout=4,
        options="-c statement_timeout=3000",
    ) as db:
        db.execute("CREATE TEMP TABLE items (id int PRIMARY KEY, label text, tag text)")
        exercise(db, tmp_path, monkeypatch, caplog)


def exercise(db, tmp_path, monkeypatch, caplog):
    token = secrets.token_hex(20)
    basic = base64.b64encode(("tester:" + token).encode()).decode()
    received = []

    def rows():
        return db.execute("SELECT * FROM pg_temp.items ORDER BY id").fetchall()

    class Receiver(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def handle_item(self):
            method = self.command
            received.append(method)
            url = urlsplit(self.path)
            query = parse_qs(url.query)
            assert query["view"] == ["test case"] and self.headers["X-Case"] == "crud"
            assert url.path == ("/items" if method == "POST" else "/items/1")
            if method == "PATCH":
                valid = self.headers.get("X-Key") == token
            elif method == "DELETE":
                valid = query.get("key") == [token]
            else:
                valid = self.headers.get("Authorization") == (
                    "Basic " + basic if method == "PUT" else "Bearer " + token
                )
            status = 200
            response = b""
            if not valid:
                status = 401
            elif method == "POST":
                assert self.headers["Content-Type"] == "application/json"
                item = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                db.execute(
                    "INSERT INTO pg_temp.items VALUES (%s,%s,'initial')",
                    (int(item["id"]), item["label"]),
                )
                status = 201
            elif method == "PUT":
                assert self.headers["Content-Type"] == "text/plain"
                label = self.rfile.read(int(self.headers["Content-Length"])).decode()
                db.execute("UPDATE pg_temp.items SET label=%s,tag='replaced' WHERE id=1", (label,))
            elif method == "PATCH":
                assert self.headers["Content-Type"] == "application/x-www-form-urlencoded"
                form = parse_qs(self.rfile.read(int(self.headers["Content-Length"])).decode())
                db.execute("UPDATE pg_temp.items SET tag=%s WHERE id=1", (form["tag"][0],))
            elif method == "DELETE":
                db.execute("DELETE FROM pg_temp.items WHERE id=1")
                status = 204
            elif method == "OPTIONS":
                status = 204
            else:
                response = json.dumps(rows()[0]).encode()
            self.send_response(status)
            if method == "OPTIONS":
                self.send_header("Allow", "GET, POST, PUT, PATCH, DELETE, HEAD, OPTIONS")
            self.send_header("Content-Length", str(len(response)))
            self.end_headers()
            if method != "HEAD":
                self.wfile.write(response)

        do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = do_HEAD = do_OPTIONS = handle_item

    with ThreadingHTTPServer(("127.0.0.1", 0), Receiver) as receiver, local_service() as service:
        origin = f"http://127.0.0.1:{receiver.server_port}"
        monkeypatch.setenv("QF_API_TARGETS", origin + "=127.0.0.1")
        thread = threading.Thread(target=receiver.serve_forever, daemon=True)
        thread.start()
        try:

            def run(method, *, op=None, body="", status=200, amount=1, warmup=0, invalid=False):
                auth = {"kind": "bearer"}
                if method == "PUT":
                    auth = dict(kind="basic", username="tester")
                if method == "PATCH":
                    auth = dict(kind="header", key="X-Key")
                if method == "DELETE":
                    auth = dict(kind="query", key="key")
                auth["value"] = {"env": "QF_INPUT_CREDENTIAL"}
                e = dict(
                    id="crud",
                    name="CRUD",
                    method=method,
                    url=origin + "/items/{id}",
                    path={"id": "1"},
                    query={"view": "test case"},
                    headers={"X-Case": "crud"},
                    auth=auth,
                    expected=[status],
                    body=body,
                    content_type="text/plain",
                )
                if op:
                    assert op["method"] == method
                    e.update(
                        method=op["method"],
                        url=op["base"] + op["path"],
                        path={k: "1" for k in op["params"]},
                        content_type=op["content_type"],
                    )
                path = tmp_path / "workload.json"
                path.write_text(
                    json.dumps(dict(endpoint=e, requests=amount, warmup=warmup, concurrency=3))
                )
                cmd = [
                    sys.executable,
                    str(Path(__file__).resolve().parents[1] / "cli.py"),
                    "--service",
                    service,
                    "--json",
                    "benchmark",
                    str(path),
                ]

                def cli(*args):
                    proc = subprocess.run(
                        [*cmd, *args],
                        capture_output=True,
                        timeout=15,
                        env={**os.environ, "QF_INPUT_CREDENTIAL": "wrong" if invalid else token},
                    )
                    for secret in (token, basic, "test case", "private-label"):
                        assert secret.encode() not in proc.stdout + proc.stderr
                    return proc

                before = len(received)
                if method in ("POST", "PUT", "PATCH", "DELETE"):
                    assert cli().returncode == 2 and len(received) == before
                    cmd.append("--confirm")
                proc = cli()
                assert proc.returncode == 0
                report = json.loads(proc.stdout)
                m = report["measured"]
                assert report["state"] == "completed" and report["warmup"]["successful"] == warmup
                assert received[before:] == [method] * (amount + warmup)
                assert m["statuses"] == {str(401 if invalid else status): amount}
                assert m["failed"] == (amount if invalid else 0)
                return m

            schema = {"properties": {"id": {"type": "string"}, "label": {"type": "string"}}}
            post = {
                "responses": {"201": {"description": "created"}},
                "requestBody": {"content": {"application/json": {"schema": schema}}},
            }
            spec = dict(
                openapi="3.0.3",
                info=dict(title="CRUD", version="1"),
                servers=[dict(url=origin)],
                paths={"/items": {"post": post}},
            )
            op = parse(json.dumps(spec).encode())["items"][0]
            body = (
                op["body"]
                .replace("{{id}}", "{{qf:sequence}}")
                .replace("{{label}}", "private-label-{{qf:sequence}}")
            )
            run("POST", op=op, body=body, status=201, amount=4, warmup=1)
            assert rows() == [(i, f"private-label-{i}", "initial") for i in range(1, 6)]
            run("GET", invalid=True)
            assert run("GET")["bytes_received"] == len(json.dumps(rows()[0]).encode())
            assert run("HEAD")["bytes_received"] == 0
            assert run("OPTIONS", status=204)["bytes_received"] == 0
            run("PUT", body="replaced-{{qf:sequence}}")
            assert rows()[0] == (1, "replaced-1", "replaced")
            request = dict(
                method="PATCH",
                url=origin + "/items/:id",
                body=dict(mode="urlencoded", urlencoded=[dict(key="tag", value="ignored")]),
            )
            collection = dict(
                info=dict(
                    name="Test",
                    schema="https://schema.getpostman.com/json/collection/v2.1.0/collection.json",
                ),
                item=[dict(name="Edit", request=request)],
            )
            op = parse(json.dumps(collection).encode())["items"][0]
            run("PATCH", op=op, body=op["body"].replace("{{tag}}", "changed%20{{qf:sequence}}"))
            assert rows()[0] == (1, "replaced-1", "changed 1")
            run("DELETE", status=204)
            assert [r[0] for r in rows()] == [2, 3, 4, 5]
            assert token not in caplog.text and basic not in caplog.text
        finally:
            receiver.shutdown()
            thread.join(3)
