from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.config import Settings
from app.explorer import router
from app.instrumentation import Instrumentation, MemoryCollector, TraceMiddleware
from app.instrumentation.models import RequestTrace, SourceLocation, SQLTrace
from app.instrumentation.sql import SQLNormalizer


def trace(number=1, *, status=200, route="/items/{item_id}", method="GET", queries=(), dropped=0):
    return RequestTrace(
        trace_id=str(UUID(int=number)),
        method=method,
        route=route,
        started_at=datetime(2026, 1, 1, tzinfo=UTC) + timedelta(seconds=number),
        status_code=status,
        duration_ms=12.5,
        outcome="failed" if status is None or status >= 500 else "completed",
        queries=queries,
        dropped_queries=dropped,
    )


def make_app(capacity=10, page_limit=3):
    app = FastAPI()
    app.state.trace_collector = MemoryCollector(capacity)
    app.state.explorer_settings = Settings(
        postgres_password="synthetic-test-only",
        trace_capacity=capacity,
        trace_page_limit=page_limit,
    )
    app.include_router(router)
    return app, app.state.trace_collector


def test_empty_missing_invalid_id_and_eviction():
    app, collector = make_app(capacity=1)
    with TestClient(app) as client:
        data = client.get("/api/traces").json()
        assert data["items"] == [] and data["retained_count"] == data["total"] == 0
        assert client.get(f"/api/traces/{uuid4()}").status_code == 404
        assert client.get("/api/traces/invalid").status_code == 422
        collector.request_completed(trace(1))
        assert client.get(f"/api/traces/{UUID(int=1)}").status_code == 200
        collector.request_completed(trace(2))
        assert client.get(f"/api/traces/{UUID(int=1)}").status_code == 404
        assert client.get("/api/traces").json()["capacity"] == 1


def test_order_pagination_search_filters_and_retained_statistics():
    app, collector = make_app()
    for t in [
        trace(4, status=None),
        trace(2, status=404),
        trace(3, status=503),
        trace(1, method="POST", route="/orders"),
    ]:
        collector.request_completed(t)
    with TestClient(app) as client:
        first = client.get("/api/traces?limit=2").json()
        assert [t["trace_id"] for t in first["items"]] == [str(UUID(int=i)) for i in [4, 3]]
        assert (
            first["retained_count"] == 4
            and first["successful_count"] == 1
            and first["failed_count"] == 3
        )
        assert all("queries" not in t for t in first["items"])
        second = client.get("/api/traces?limit=2&offset=2").json()
        assert [t["trace_id"] for t in second["items"]] == [str(UUID(int=i)) for i in [2, 1]]
        assert client.get("/api/traces?offset=4").json()["items"] == []
        assert client.get("/api/traces?endpoint=ITEMS&method=GET&status=503").json()["total"] == 1
        assert client.get("/api/traces?method=POST").json()["total"] == 1
        assert client.get("/api/traces?status=unknown").json()["total"] == 1
        assert client.get("/api/traces?status=404").json()["total"] == 1
        assert client.get("/api/traces?endpoint=absent").json()["total"] == 0
        assert client.get("/api/traces?endpoint=absent").json()["retained_count"] == 4


@pytest.mark.parametrize(
    "query",
    [
        "limit=0",
        "limit=-1",
        "limit=101",
        "limit=4",
        "offset=-1",
        "offset=1001",
        "offset=x",
        "method=INVALID",
        "status=600",
        "status=0",
        "endpoint=" + "a" * 257,
    ],
)
def test_invalid_filters_and_pagination(query):
    app, _ = make_app()
    with TestClient(app) as client:
        assert client.get("/api/traces?" + query).status_code == 422


def test_tied_start_times_have_deterministic_id_order():
    app, collector = make_app()
    a = trace(1)
    b = trace(2).model_copy(update={"started_at": a.started_at})
    collector.request_completed(a)
    collector.request_completed(b)
    with TestClient(app) as client:
        assert [t["trace_id"] for t in client.get("/api/traces").json()["items"]] == [
            b.trace_id,
            a.trace_id,
        ]


def test_details_redaction_totals_failure_source_and_truncation():
    app, collector = make_app()
    statement, fingerprint, version = SQLNormalizer().normalize(
        "SELECT 'private-literal', %(private_parameter)s /* secret-comment */"
    )
    queries = tuple(
        SQLTrace(
            trace_id=str(UUID(int=1)),
            order=i,
            duration_ms=duration,
            success=i == 1,
            statement=statement,
            fingerprint=fingerprint,
            fingerprint_version=version,
            source=SourceLocation(file="app/service.py", line=12, function="query"),
        )
        for i, duration in [(1, 8.0), (2, 7.0)]
    )
    collector.request_completed(trace(1, status=503, queries=queries, dropped=3))
    with TestClient(app) as client:
        response = client.get(f"/api/traces/{UUID(int=1)}")
        data = response.json()
        assert data["sql_duration_ms"] == 15 and data["duration_ms"] == 12.5
        assert data["query_count"] == 2 and data["dropped_queries"] == 3
        assert [q["order"] for q in data["queries"]] == [1, 2]
        assert data["queries"][1]["success"] is False
        assert data["queries"][0]["source"]["file"] == "app/service.py"
        for secret in ["private-literal", "private_parameter", "secret-comment"]:
            assert secret not in response.text
        assert data["queries"][0]["fingerprint_version"].startswith("qf-runtime-v2/")
        data["queries"].clear()
        assert len(collector.snapshot()[0].queries) == 2


def test_metadata_privacy_unmatched_routes_and_no_recursive_capture():
    app, collector = make_app()
    target = FastAPI()
    target.add_middleware(TraceMiddleware, instrumentation=Instrumentation(collector))

    @target.get("/users/{user_id}")
    def users(user_id: str):
        return {"ok": True}

    app.mount("/target", target)
    with TestClient(app) as client:
        client.get(
            "/target/users/private-user?token=secret-token",
            headers={"Authorization": "Bearer secret-auth", "Cookie": "secret-cookie"},
        )
        client.get("/target/unmatched-secret")
        for _ in range(3):
            result = client.get("/api/traces")
            for secret in [
                "private-user",
                "secret-token",
                "secret-auth",
                "secret-cookie",
                "unmatched-secret",
            ]:
                assert secret not in result.text
            assert result.json()["retained_count"] == 2
        routes = {t["route"] for t in result.json()["items"]}
        assert routes == {"/users/{user_id}", "[unmatched]"}
        client.get(f"/api/traces/{result.json()['items'][0]['trace_id']}")
        assert len(collector.snapshot()) == 2


def test_concurrent_publication_and_snapshot_retrieval():
    app, collector = make_app(capacity=30)

    def produce():
        for i in range(1, 401):
            collector.request_completed(trace(i))

    def read():
        with TestClient(app) as client:
            for _ in range(40):
                page = client.get("/api/traces").json()
                assert len(page["items"]) <= 3 and page["retained_count"] <= 30
                assert page["retained_count"] == page["successful_count"] + page["failed_count"]
                assert len({t["trace_id"] for t in page["items"]}) == len(page["items"])

    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = [pool.submit(produce), pool.submit(read), pool.submit(read)]
        for future in futures:
            future.result()
    assert len(collector.snapshot()) == 30


def test_maximum_capture_response_and_list_projection_are_bounded():
    app, collector = make_app(capacity=1, page_limit=100)
    query = SQLTrace(
        trace_id=str(UUID(int=1)), order=1, duration_ms=0, success=True, statement="x" * 4096
    )
    collector.request_completed(
        trace(1, queries=tuple(query.model_copy(update={"order": i}) for i in range(1, 101)))
    )
    with TestClient(app) as client:
        assert len(client.get("/api/traces").content) < 2000
        response = client.get(f"/api/traces/{UUID(int=1)}")
        assert len(response.json()["queries"]) == 100 and len(response.content) < 500_000


@pytest.mark.parametrize(
    "settings",
    [
        {"trace_capacity": 0},
        {"trace_capacity": 1001},
        {"trace_page_limit": 101},
        {"trace_query_limit": 101},
        {"trace_query_limit": 0},
    ],
)
def test_capture_settings_are_validated(settings):
    with pytest.raises(ValidationError):
        Settings(postgres_password="synthetic-test-only", **settings)


def test_runtime_hex_id_and_canonical_uuid_both_resolve():
    app, collector = make_app()
    item = trace(1).model_copy(update={"trace_id": UUID(int=1).hex})
    collector.request_completed(item)
    with TestClient(app) as client:
        for trace_id in [item.trace_id, str(UUID(int=1))]:
            assert client.get("/api/traces/" + trace_id).json()["trace_id"] == item.trace_id
