import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.config import Settings
from app.database import demo_engine, metadata_engine
from app.demo.models import Customer, DemoBase, Fixture, Order, OrderItem, Product
from app.demo.seed import initialize_demo
from app.main import create_app
from app.metadata import Workspace, initialize_metadata

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        os.environ.get("RUN_POSTGRES_TESTS") != "1", reason="Opt in to PostgreSQL tests"
    ),
]


@pytest.fixture(scope="module")
def settings(tmp_path_factory):
    config = Settings(metadata_path=tmp_path_factory.mktemp("metadata") / "workspace.db")
    # Tests may recreate tables only in a deliberately configured disposable database.
    if config.postgres_db != "queryflight_test":
        pytest.fail("Integration tests require POSTGRES_DB=queryflight_test")
    return config


@pytest.fixture(scope="module")
def engine(settings):
    engine = demo_engine(settings)
    DemoBase.metadata.drop_all(engine)
    initialize_demo(engine)
    metadata = metadata_engine(settings)
    initialize_metadata(metadata)
    metadata.dispose()
    yield engine
    engine.dispose()


@pytest.fixture
def client(settings, engine):
    with TestClient(
        create_app(settings), base_url="http://localhost", headers={"X-QueryFlight": "1"}
    ) as client:
        yield client


def test_health_and_fixture_counts(client):
    assert client.get("/api/health/ready").json() == {
        "status": "ready",
        "postgres": "ok",
        "sqlite": "ok",
    }
    assert client.get("/api/demo/summary").json() == {
        "fixture_version": "shop-v1",
        "products": 12,
        "customers": 8,
        "orders": 16,
        "order_items": 32,
        "currency": "USD",
    }


def test_seed_is_idempotent_and_reproducible(client, engine):
    before = client.get("/api/demo/orders").json()
    initialize_demo(engine)
    assert client.get("/api/demo/orders").json() == before
    with Session(engine) as session:
        assert session.scalar(select(func.count()).select_from(OrderItem)) == 32
    DemoBase.metadata.drop_all(engine)
    initialize_demo(engine)
    assert client.get("/api/demo/orders").json() == before


def test_order_relationships_totals_and_pagination(client):
    response = client.get("/api/demo/orders?limit=2&offset=1")
    assert response.status_code == 200
    orders = response.json()
    assert [order["id"] for order in orders] == [2, 3]
    assert orders[0]["customer"] == "Demo customer 02"
    assert all(len(order["items"]) == 2 for order in orders)
    for order in orders:
        assert order["total_cents"] == sum(
            item["quantity"] * item["unit_price_cents"] for item in order["items"]
        )
    assert client.get("/api/demo/orders/2").json() == orders[0]
    assert client.get("/api/demo/orders/1000").status_code == 404
    assert client.get("/api/demo/orders?offset=1000").json() == []
    products = client.get("/api/demo/products?limit=1&offset=2").json()
    assert products[0]["name"] == "Ceramic mug"


@pytest.mark.parametrize(
    "path",
    [
        "/orders?limit=0",
        "/orders?limit=101",
        "/orders?offset=-1",
        "/orders?offset=1001",
        "/orders?limit=invalid",
        "/products?limit=101",
        "/orders/0",
        "/orders/2147483648",
    ],
)
def test_input_bounds(client, path):
    assert client.get(f"/api/demo{path}").status_code == 422


def test_postgres_timeout_is_configured(engine):
    with engine.connect() as connection:
        assert connection.scalar(text("SHOW statement_timeout")) == "3s"


def test_metadata_is_persistent_and_initialization_is_idempotent(settings, engine):
    metadata = metadata_engine(settings)
    with Session(metadata) as session:
        initialized = session.get(Workspace, 1).initialized_at
    initialize_metadata(metadata)
    metadata.dispose()
    reopened = metadata_engine(settings)
    with Session(reopened) as session:
        assert session.get(Workspace, 1).initialized_at == initialized
    reopened.dispose()


def test_dependency_failures_return_safe_503(client, engine, tmp_path: Path):
    original = client.app.state.metadata_engine
    missing = metadata_engine(
        Settings(
            _env_file=None,
            postgres_password="unused",
            metadata_path=tmp_path / "empty.db",
        )
    )
    client.app.state.metadata_engine = missing
    try:
        response = client.get("/api/health/ready")
        assert response.status_code == 503
        assert response.json() == {"status": "degraded", "postgres": "ok", "sqlite": "unavailable"}
    finally:
        client.app.state.metadata_engine = original
        missing.dispose()

    # Rename transactionally and restore, verifying real PostgreSQL failure paths.
    with engine.begin() as connection:
        connection.execute(text("ALTER TABLE fixture RENAME TO fixture_unavailable"))
    try:
        response = client.get("/api/health/ready")
        assert response.status_code == 503
        assert response.json()["postgres"] == "unavailable"
        response = client.get("/api/demo/summary")
        assert response.status_code == 503
        assert response.json() == {"detail": "Database temporarily unavailable"}
        assert client.get("/api/health/live").status_code == 200
    finally:
        with engine.begin() as connection:
            connection.execute(text("ALTER TABLE fixture_unavailable RENAME TO fixture"))


def test_seed_refuses_unrecognized_data(engine):
    with engine.begin() as connection:
        connection.execute(Fixture.__table__.delete())
    try:
        with pytest.raises(RuntimeError, match="nonempty"):
            initialize_demo(engine)
    finally:
        with engine.begin() as connection:
            connection.execute(Fixture.__table__.insert().values(id=1, version="shop-v1"))


def test_relational_integrity(engine):
    with Session(engine) as session:
        assert session.scalar(select(func.count()).select_from(Order).join(Customer)) == 16
        assert session.scalar(select(func.count()).select_from(OrderItem).join(Product)) == 32


def test_static_analysis_does_not_modify_demo(client):
    before = client.get("/api/demo/orders").json()
    response = client.post("/api/analysis/sql", json={"sql": "DELETE FROM orders"})
    assert response.status_code == 200
    assert response.json()["findings"][0]["rule_id"] == "QF003"
    assert client.get("/api/demo/orders").json() == before
