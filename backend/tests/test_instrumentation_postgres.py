import asyncio
import os
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from fastapi import BackgroundTasks, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import event, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import create_async_engine

from app.config import Settings
from app.database import demo_engine
from app.instrumentation import Instrumentation, MemoryCollector, TraceMiddleware
from app.instrumentation.demo import create_app
from app.instrumentation.runtime import _current

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        os.environ.get("RUN_POSTGRES_TESTS") != "1", reason="Opt in to PostgreSQL tests"
    ),
]


@pytest.fixture
def settings():
    settings = Settings()
    assert settings.postgres_db == "queryflight_test", "Use the disposable test database only"
    return settings


@pytest.fixture
def instrumented(settings):
    engine = demo_engine(settings)
    collector = MemoryCollector()
    runtime = Instrumentation(collector, max_queries=3)
    runtime.attach(engine)
    app = FastAPI()
    app.add_middleware(TraceMiddleware, instrumentation=runtime)
    yield engine, collector, runtime, app
    runtime.detach(engine)
    engine.dispose()


def test_demo_association_order_and_failure(settings):
    app = create_app(settings)
    with TestClient(app, base_url="http://localhost", headers={"X-QueryFlight": "1"}) as client:
        response = client.get("/healthy").json()
        assert response["value"] == 1
        assert response["trace_id"] == app.state.collector.snapshot()[-1].trace_id
        assert client.get("/multiple").json() == {"values": [0, 1, 2]}
        assert client.get("/failure").status_code == 503
    traces = app.state.collector.snapshot()
    assert [len(t.queries) for t in traces] == [1, 3, 1]
    assert [q.order for q in traces[1].queries] == [1, 2, 3]
    for trace in traces:
        assert all(q.trace_id == trace.trace_id and q.duration_ms >= 0 for q in trace.queries)
    assert traces[2].outcome == "failed" and not traces[2].queries[0].success
    assert all(q.success for t in traces[:2] for q in t.queries)
    assert traces[0].queries[0].fingerprint is not None


def test_duplicate_registration_removal_and_outside_request(instrumented):
    engine, collector, runtime, app = instrumented
    runtime.attach(engine)
    assert event.contains(engine, "before_cursor_execute", runtime._before)
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
    assert collector.snapshot() == ()

    @app.get("/")
    def endpoint():
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return {}

    with TestClient(app, base_url="http://localhost", headers={"X-QueryFlight": "1"}) as client:
        client.get("/")
        assert len(collector.snapshot()[-1].queries) == 1
        runtime.detach(engine)
        runtime.detach(engine)
        client.get("/")
        assert collector.snapshot()[-1].queries == ()
        runtime.attach(engine)
        client.get("/")
        assert len(collector.snapshot()[-1].queries) == 1


def test_concurrent_sync_requests_do_not_mix(instrumented):
    engine, collector, runtime, app = instrumented
    barrier = Barrier(2)

    @app.get("/query/{kind}")
    def endpoint(kind: int):
        with engine.connect() as connection:
            connection.execute(text("SELECT 1" if kind == 1 else "SELECT 1, 2"))
            barrier.wait(timeout=5)
            connection.execute(text("SELECT 1" if kind == 1 else "SELECT 1, 2"))
        return {"id": _current.get().start.trace_id}

    with (
        TestClient(app, base_url="http://localhost", headers={"X-QueryFlight": "1"}) as client,
        ThreadPoolExecutor(2) as pool,
    ):
        a = pool.submit(client.get, "/query/1")
        b = pool.submit(client.get, "/query/2")
        assert a.result().json()["id"] != b.result().json()["id"]
    traces = collector.snapshot()
    assert len(traces) == 2
    for trace in traces:
        assert len(trace.queries) == 2
        assert len({q.fingerprint for q in trace.queries}) == 1
        assert all(q.trace_id == trace.trace_id for q in trace.queries)
    assert traces[0].queries[0].fingerprint != traces[1].queries[0].fingerprint


def test_db_failure_preserved_and_next_request_clean(instrumented):
    engine, collector, runtime, app = instrumented

    @app.get("/query/{fail}")
    def endpoint(fail: int):
        with engine.connect() as connection:
            connection.execute(text("SELECT 1/0" if fail else "SELECT 1"))
        return {}

    with TestClient(app, base_url="http://localhost", headers={"X-QueryFlight": "1"}) as client:
        with pytest.raises(DBAPIError):
            client.get("/query/1")
        assert client.get("/query/0").status_code == 200
    first, second = collector.snapshot()
    assert not first.queries[0].success and first.outcome == "failed"
    assert second.queries[0].success and second.queries[0].order == 1
    assert first.trace_id != second.trace_id


def test_parameters_literals_capacity_and_background(instrumented):
    engine, collector, runtime, app = instrumented

    def background():
        with engine.connect() as connection:
            connection.execute(text("SELECT 987654"))

    @app.get("/")
    def endpoint(tasks: BackgroundTasks):
        with engine.connect() as connection:
            connection.execute(
                text("SELECT :value, 'literal-secret'"), {"value": "parameter-secret"}
            )
            for _ in range(5):
                connection.execute(text("SELECT 1"))
        tasks.add_task(background)
        return {}

    with TestClient(app, base_url="http://localhost", headers={"X-QueryFlight": "1"}) as client:
        client.get("/")
    trace = collector.snapshot()[0]
    assert len(trace.queries) == 3 and trace.dropped_queries == 3
    assert "literal-secret" not in trace.model_dump_json()
    assert "parameter-secret" not in trace.model_dump_json()
    assert trace.queries[0].statement and "987654" not in trace.model_dump_json()


def test_analysis_and_collector_fail_open(instrumented, monkeypatch):
    engine, collector, runtime, app = instrumented

    def broken(*args):
        raise RuntimeError("internal failure")

    monkeypatch.setattr(runtime._normalizer, "normalize", broken)
    monkeypatch.setattr(collector, "sql_executed", broken)

    @app.get("/")
    def endpoint():
        with engine.connect() as connection:
            return {"value": connection.scalar(text("SELECT 1"))}

    with TestClient(app, base_url="http://localhost", headers={"X-QueryFlight": "1"}) as client:
        assert client.get("/").json() == {"value": 1}
    assert collector.snapshot()[0].dropped_queries == 1
    monkeypatch.undo()
    monkeypatch.setattr(collector, "sql_executed", broken)
    with TestClient(app, base_url="http://localhost", headers={"X-QueryFlight": "1"}) as client:
        assert client.get("/").json() == {"value": 1}
    assert len(collector.snapshot()[-1].queries) == 1


def test_async_psycopg_engine(settings):
    async def run():
        engine = create_async_engine(settings.database_url)
        collector = MemoryCollector()
        runtime = Instrumentation(collector)
        runtime.attach(engine)
        app = FastAPI()
        app.add_middleware(TraceMiddleware, instrumentation=runtime)
        gate = asyncio.Event()
        count = 0

        @app.get("/")
        async def endpoint():
            nonlocal count
            async with engine.connect() as connection:
                value = await connection.scalar(text("SELECT :value"), {"value": 3})
                count += 1
                if count == 2:
                    gate.set()
                await asyncio.wait_for(gate.wait(), timeout=5)
            return {"value": value}

        import httpx

        try:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://test"
            ) as client:
                responses = await asyncio.gather(client.get("/"), client.get("/"))
                assert all(r.json()["value"] == 3 for r in responses)
            traces = collector.snapshot()
            assert len(traces) == 2 and traces[0].trace_id != traces[1].trace_id
            assert all(len(t.queries) == 1 and t.queries[0].trace_id == t.trace_id for t in traces)
        finally:
            runtime.detach(engine)
            await engine.dispose()

    asyncio.run(run())


def test_opt_in_application_source(instrumented):
    from pathlib import Path

    engine, collector, runtime, app = instrumented
    runtime.source_root = Path(__file__).parent

    @app.get("/")
    def endpoint():
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return {}

    with TestClient(app, base_url="http://localhost", headers={"X-QueryFlight": "1"}) as client:
        client.get("/")
    source = collector.snapshot()[0].queries[0].source
    assert source.file == "test_instrumentation_postgres.py"
    assert source.function == "endpoint" and source.line > 0


def test_conflicting_owner_rejected(instrumented):
    engine, collector, runtime, app = instrumented
    with pytest.raises(ValueError, match="another instrumentation"):
        Instrumentation(MemoryCollector()).attach(engine)


def test_dashboard_shared_demo_collector_and_explorer(settings):
    from app.main import create_app as dashboard

    app = dashboard(settings.model_copy(update={"trace_query_limit": 2}))
    with TestClient(app, base_url="http://localhost", headers={"X-QueryFlight": "1"}) as client:
        assert client.get("/api/traces").json()["retained_count"] == 0
        assert client.get("/api/runtime-demo/healthy").status_code == 200
        assert client.get("/api/runtime-demo/multiple").status_code == 200
        assert client.get("/api/runtime-demo/failure").status_code == 503
        page = client.get("/api/traces").json()
        assert (
            page["retained_count"] == 3
            and page["successful_count"] == 2
            and page["failed_count"] == 1
        )
        details = [client.get("/api/traces/" + item["trace_id"]).json() for item in page["items"]]
        multiple = next(t for t in details if t["route"] == "/multiple")
        assert multiple["query_count"] == 2 and multiple["dropped_queries"] == 1
        failed = next(t for t in details if t["route"] == "/failure")
        assert failed["queries"][0]["success"] is False
        assert all(t["duration_ms"] >= 0 for t in details)
        assert all(q["duration_ms"] >= 0 for t in details for q in t["queries"])
        assert client.get("/api/traces").json()["retained_count"] == 3
