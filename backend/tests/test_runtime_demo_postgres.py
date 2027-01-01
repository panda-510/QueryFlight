import os
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.database import demo_engine
from app.demo.seed import initialize_demo
from app.instrumentation.runtime import current_trace_id
from app.main import create_app

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        os.environ.get("RUN_POSTGRES_TESTS") != "1", reason="Opt in to PostgreSQL tests"
    ),
]


@pytest.fixture
def client():
    settings = Settings()
    assert settings.postgres_db == "queryflight_test", "Use the disposable test database only"
    engine = demo_engine(settings)
    try:
        initialize_demo(engine)
    finally:
        engine.dispose()
    app = create_app(settings)
    with TestClient(app, base_url="http://localhost", headers={"X-QueryFlight": "1"}) as client:
        yield client


def capture(client, scenario):
    response = client.get("/api/runtime-demo/" + scenario)
    assert response.status_code == 200
    result = response.json()
    trace = client.get("/api/traces/" + result["trace_id"]).json()
    assert trace["trace_id"] == result["trace_id"]
    return result, trace


def test_real_lazy_eager_equivalence_counts_and_control(client):
    lazy, before = capture(client, "orders-lazy")
    eager, after = capture(client, "orders-eager")
    _, healthy = capture(client, "healthy")
    assert len(lazy["orders"]) == 5
    assert sum(len(o["items"]) for o in lazy["orders"]) == 10
    assert lazy["orders"] == eager["orders"]
    assert before["query_count"] == 6 and after["query_count"] == 2
    assert before["query_count"] > after["query_count"]
    assert healthy["query_count"] == 1
    assert before["analysis"]["status"] == after["analysis"]["status"] == "complete"
    findings = before["analysis"]["findings"]
    assert [f["category"] for f in findings if f["category"] != "slow_execution"] == [
        "potential_nplus1"
    ]
    assert all(
        f["category"] != "potential_nplus1"
        for t in [after, healthy]
        for f in t["analysis"]["findings"]
    )
    assert before["analysis"]["groups"][1]["execution_count"] == 5
    assert all(
        q["success"] and q["fingerprint"] and q["fingerprint_version"]
        for t in [before, after, healthy]
        for q in t["queries"]
    )
    assert all(t["dropped_queries"] == 0 for t in [before, after, healthy])
    assert client.get("/api/traces").json()["retained_count"] == 3
    assert current_trace_id() is None


def test_real_concurrent_scenarios_stay_isolated(client):
    scenarios = ["orders-lazy", "orders-eager", "healthy"] * 3
    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(lambda name: capture(client, name), scenarios))
    ids = {result["trace_id"] for result, _ in results}
    assert len(ids) == len(scenarios)
    expected = {"orders-lazy": 6, "orders-eager": 2, "healthy": 1}
    for scenario, (result, trace) in zip(scenarios, results, strict=True):
        assert trace["query_count"] == expected[scenario]
        assert all(q["trace_id"] == result["trace_id"] for q in trace["queries"])
        assert all(f["trace_id"] == result["trace_id"] for f in trace["analysis"]["findings"])
