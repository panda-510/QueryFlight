import asyncio

import httpx
import pytest
from fastapi import BackgroundTasks, FastAPI
from fastapi.testclient import TestClient

from app.instrumentation import Instrumentation, MemoryCollector, TraceMiddleware
from app.instrumentation.runtime import _current
from app.instrumentation.sql import SQLNormalizer


def make_app(collector=None, **options):
    collector = collector if collector is not None else MemoryCollector()
    runtime = Instrumentation(collector, **options)
    app = FastAPI()
    app.add_middleware(TraceMiddleware, instrumentation=runtime)
    return app, runtime, collector


def test_request_ids_normalized_route_and_cleanup():
    app, runtime, collector = make_app()

    @app.get("/items/{item_id}")
    def endpoint(item_id: str):
        return {"active": _current.get() is not None}

    with TestClient(app) as client:
        for _ in range(2):
            assert client.get("/items/sensitive?token=secret").json()["active"]
        client.get("/unknown-secret")
    traces = collector.snapshot()
    assert len({t.trace_id for t in traces}) == 3
    assert traces[0].route == "/items/{item_id}"
    assert traces[2].route == "[unmatched]"
    assert traces[0].status_code == 200 and traces[0].outcome == "completed"
    assert traces[0].duration_ms >= 0 and traces[0].started_at.tzinfo is not None
    assert "sensitive" not in str(traces) and "secret" not in str(traces)
    assert _current.get() is None


def test_exception_preserved_and_context_cleanup():
    app, runtime, collector = make_app()
    error = RuntimeError("original")

    @app.get("/error")
    async def endpoint():
        raise error

    with TestClient(app) as client:
        with pytest.raises(RuntimeError) as raised:
            client.get("/error")
        assert raised.value is error
        client.get("/next")
    first, second = collector.snapshot()
    assert first.outcome == "failed" and first.status_code is None
    assert first.trace_id != second.trace_id and _current.get() is None


def test_background_context_is_closed():
    app, runtime, collector = make_app()
    active = []

    def background():
        active.append(_current.get().active)

    @app.get("/")
    def endpoint(tasks: BackgroundTasks):
        tasks.add_task(background)
        return {}

    with TestClient(app) as client:
        client.get("/")
    assert active == [False]
    assert len(collector.snapshot()) == 1


def test_capacity_and_active_limit():
    app, runtime, collector = make_app(MemoryCollector(2), max_active=1)
    request = runtime.begin("GET")
    assert runtime.begin("GET") is None
    runtime.finish(request, {}, 200, False)
    runtime.finish(request, {}, 200, False)  # No duplicate or over-release.
    with TestClient(app) as client:
        for _ in range(3):
            client.get("/missing")
    assert len(collector.snapshot()) == 2


def test_collector_failures_do_not_break_host():
    class Broken:
        def __getattr__(self, name):
            raise RuntimeError("collector failure")

    app, runtime, _ = make_app(Broken())

    @app.get("/")
    def endpoint():
        return {"ok": True}

    with TestClient(app) as client:
        assert client.get("/").json() == {"ok": True}
    assert _current.get() is None


def test_concurrent_contexts_and_cancel_cleanup():
    async def run():
        app, runtime, collector = make_app()
        gate = asyncio.Event()
        ids = []

        @app.get("/wait/{number}")
        async def endpoint(number: int):
            ids.append(_current.get().start.trace_id)
            if len(ids) == 2:
                gate.set()
            await gate.wait()
            assert _current.get().start.trace_id in ids
            return {"id": _current.get().start.trace_id}

        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            results = await asyncio.gather(client.get("/wait/1"), client.get("/wait/2"))
        assert len({r.json()["id"] for r in results}) == 2
        assert len(collector.snapshot()) == 2
        assert _current.get() is None

        async def cancelled(scope, receive, send):
            raise asyncio.CancelledError()

        middleware = TraceMiddleware(cancelled, runtime)
        with pytest.raises(asyncio.CancelledError):
            await middleware({"type": "http", "method": "GET"}, None, None)
        assert _current.get() is None and collector.snapshot()[-1].outcome == "failed"

    asyncio.run(run())


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT 'secret-value', 12345, TRUE -- confidential-comment",
        "SELECT $$secret-value$$",
        "SELECT E'secret-value'",
        "SELECT U&'secret-value'",
        "SELECT B'101011'",
        "SELECT X'abcdef'",
        "SELECT :secret_parameter",
        'SELECT "confidential_identifier" FROM "confidential_table"',
        "CREATE USER someone PASSWORD 'secret-value'",
        "invalid 'secret-value'",
    ],
)
def test_sql_redaction(sql):
    normalizer = SQLNormalizer()
    result = normalizer.normalize(sql)
    saved = str(result) + str(normalizer._cache)
    for secret in ["secret-value", "12345", "confidential", "101011", "abcdef", "secret_parameter"]:
        assert secret not in saved


def test_normalization_cache_is_bounded_and_oversize_omitted():
    normalizer = SQLNormalizer()
    for n in range(150):
        normalizer.normalize(f"SELECT {n}")
    assert len(normalizer._cache) == 128
    assert normalizer.normalize("x" * 4097) == (None, None, None)
    a = normalizer.normalize("SELECT id FROM orders WHERE name='one'")
    b = normalizer.normalize("SELECT id FROM orders WHERE name='two'")
    assert a == b and a[2].startswith("qf-runtime-v2/qf-static-v1/")


def test_failed_collector_preserves_host_exception():
    class Broken:
        def __getattr__(self, name):
            raise ValueError("collector failed")

    app, runtime, collector = make_app(Broken())
    original = RuntimeError("host failure")

    @app.get("/")
    def endpoint():
        raise original

    with TestClient(app) as client, pytest.raises(RuntimeError) as raised:
        client.get("/")
    assert raised.value is original
    assert _current.get() is None


def test_streaming_completion_send_failure_and_non_http():
    async def run():
        collector = MemoryCollector()
        runtime = Instrumentation(collector)

        async def streaming(scope, receive, send):
            await send({"type": "http.response.start", "status": 200, "headers": []})
            await send({"type": "http.response.body", "body": b"a", "more_body": True})
            assert _current.get().active
            await send({"type": "http.response.body", "body": b"b"})
            assert not _current.get().active

        async def send(message):
            pass

        middleware = TraceMiddleware(streaming, runtime)
        scope = {"type": "http", "method": "GET"}
        await middleware(scope, None, send)
        assert len(collector.snapshot()) == 1

        async def broken_send(message):
            raise OSError("disconnected")

        with pytest.raises(OSError, match="disconnected"):
            await middleware(scope, None, broken_send)
        assert collector.snapshot()[-1].outcome == "failed"
        assert _current.get() is None

        async def websocket(scope, receive, send):
            assert _current.get() is None

        await TraceMiddleware(websocket, runtime)({"type": "websocket"}, None, send)
        assert len(collector.snapshot()) == 2

    asyncio.run(run())


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT payload->>'private-field' FROM events",
        "SELECT DATE_TRUNC('private-field', created_at) FROM events",
        "SELECT /*+ private-field */ 1",
    ],
)
def test_literals_reclassified_by_parser_are_sanitized(sql):
    normalizer = SQLNormalizer()
    result = normalizer.normalize(sql)
    assert "private-field" not in str(result) + str(normalizer._cache)
    assert result[0] is not None
