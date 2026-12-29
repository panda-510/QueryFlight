import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.config import Settings
from app.database import demo_engine
from app.demo.seed import initialize_demo
from app.main import create_app
from app.plans.database import plan_engine, provision_role

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        os.environ.get("RUN_POSTGRES_TESTS") != "1", reason="Opt in to disposable PostgreSQL tests"
    ),
]


@pytest.fixture
def client():
    settings = Settings()
    assert settings.postgres_db == "queryflight_test", "Use the disposable test database only"
    assert settings.plan_db_password is not None
    admin = demo_engine(settings)
    try:
        initialize_demo(admin)
        provision_role(settings)
    finally:
        admin.dispose()
    with TestClient(
        create_app(settings), base_url="http://localhost", headers={"X-QueryFlight": "1"}
    ) as client:
        yield client, settings


def test_postgres_returns_estimated_plans_for_managed_queries(client):
    http, _ = client
    queries = [
        "SELECT id, status FROM orders WHERE status = 'shipped' ORDER BY id LIMIT 10",
        "SELECT id, category, price_cents FROM plan_products WHERE id = 42",
        "SELECT o.id, c.name FROM orders AS o JOIN customers AS c ON c.id = o.customer_id "
        "WHERE o.status = 'shipped' LIMIT 10",
        "SELECT category, COUNT(*) FROM plan_products GROUP BY category ORDER BY category",
        "SELECT id, category FROM plan_products ORDER BY category DESC, id DESC",
    ]
    results = []
    for sql in queries:
        response = http.post("/api/plans/explain", json={"sql": sql})
        assert response.status_code == 200, response.text
        result = response.json()
        assert result["plan_type"] == "estimated"
        assert result["node_count"] >= 1
        assert "actual loops" in result["warnings"][1].lower()
        results.append(result)

    def nodes(value):
        return [value] + [child for item in value["children"] for child in nodes(item)]

    trees = [[node["node_type"] for node in nodes(result["root"])] for result in results]
    assert any("Seq Scan" in tree for tree in trees)
    assert any("Index Scan" in tree for tree in trees)
    assert any(kind in {"Hash Join", "Nested Loop", "Merge Join"} for kind in trees[2])
    assert any(kind in {"Sort", "Incremental Sort"} for kind in trees[4])
    assert any("Aggregate" in kind for kind in trees[3])


def test_plan_literals_are_bound_and_response_is_redacted(client):
    http, _ = client
    secret = "private-demo-value@example.test"
    response = http.post(
        "/api/plans/explain",
        json={"sql": f"SELECT id FROM orders WHERE status = '{secret}'"},
    )
    assert response.status_code == 200
    assert secret not in response.text


def test_plan_role_is_read_only_and_limited_to_demo_tables(client):
    _, settings = client
    engine = plan_engine(settings)
    assert engine is not None
    try:
        with engine.connect() as conn:
            assert conn.execute(text("SELECT count(*) FROM plan_products")).scalar_one() == 500
            conn.commit()
            with pytest.raises(DBAPIError):
                with conn.begin():
                    conn.execute(
                        text(
                            "INSERT INTO public.plan_products (id, category, price_cents) "
                            "VALUES (1001, 'Private', 10)"
                        )
                    )
            with pytest.raises(DBAPIError):
                conn.execute(text("SELECT version FROM public.fixture"))
    finally:
        engine.dispose()


def test_estimated_plan_api_rejects_invalid_requests_without_query_text(client):
    http, _ = client
    for query in ("SELECT pg_sleep(1) FROM orders", "UPDATE orders SET status='private'"):
        response = http.post("/api/plans/explain", json={"sql": query})
        assert response.status_code == 422
        assert "private" not in response.text


@pytest.mark.parametrize("suffix", ["ORDER BY 1", "WHERE id IN ()"])
def test_invalid_or_ambiguous_plan_is_input_error(client, suffix):
    http, _ = client
    result = http.post("/api/plans/explain", json={"sql": "SELECT id FROM orders " + suffix})
    assert result.status_code == 422
    assert suffix not in result.text
