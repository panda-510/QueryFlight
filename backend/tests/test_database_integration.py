import os
import secrets

import pytest
from fastapi.testclient import TestClient
from psycopg import sql
from pydantic import SecretStr, ValidationError
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.config import ExternalDatabaseProfile, Settings
from app.database import demo_engine
from app.database_integration import DatabaseProfileManager, ProfileError, profile_engine
from app.main import create_app

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        os.environ.get("RUN_POSTGRES_TESTS") != "1",
        reason="External profile verification needs the disposable PostgreSQL test database",
    ),
]


def make_profile(
    settings: Settings, schema: str, username: str, password: str
) -> ExternalDatabaseProfile:
    return ExternalDatabaseProfile(
        name="Day 7 synthetic app",
        environment="test",
        host=settings.postgres_host,
        port=settings.postgres_port,
        database="queryflight_test",
        username=username,
        password=SecretStr(password),
        schemas=schema,
        allow_estimated_plans=True,
        sslmode="disable",
        statement_ms=1500,
        lock_ms=200,
        concurrency=2,
    )


@pytest.fixture
def external_demo(tmp_path):
    settings = Settings()
    assert settings.postgres_db == "queryflight_test", "Use only the disposable test database"
    token = secrets.token_hex(4)
    schema = f"qf_d7_{token}"
    role = f"qf_reader_{token}"
    password = secrets.token_urlsafe(24)
    profile = make_profile(settings, schema, role, password)
    admin = demo_engine(settings)
    with admin.begin() as connection:
        assert (
            connection.execute(text("SELECT current_database()")).scalar_one() == "queryflight_test"
        )
        connection.exec_driver_sql(
            sql.SQL("CREATE SCHEMA {} AUTHORIZATION {}")
            .format(sql.Identifier(schema), sql.Identifier(settings.postgres_user))
            .as_string(connection.connection.driver_connection)
        )
        connection.exec_driver_sql(
            sql.SQL("CREATE TABLE {}.customers (id bigint PRIMARY KEY, name text NOT NULL UNIQUE)")
            .format(sql.Identifier(schema))
            .as_string(connection.connection.driver_connection)
        )
        connection.exec_driver_sql(
            sql.SQL(
                "CREATE TABLE {}.orders (id bigint PRIMARY KEY, customer_id bigint NOT NULL "
                "REFERENCES {}.customers(id), status text NOT NULL)"
            )
            .format(sql.Identifier(schema), sql.Identifier(schema))
            .as_string(connection.connection.driver_connection)
        )
        connection.exec_driver_sql(
            sql.SQL("CREATE INDEX {} ON {}.orders(customer_id, status)")
            .format(sql.Identifier(f"ix_{token}_orders_customer_status"), sql.Identifier(schema))
            .as_string(connection.connection.driver_connection)
        )
        connection.exec_driver_sql(
            sql.SQL("INSERT INTO {}.customers (id,name) VALUES (1,'Synthetic customer')")
            .format(sql.Identifier(schema))
            .as_string(connection.connection.driver_connection)
        )
        connection.exec_driver_sql(
            sql.SQL(
                "INSERT INTO {}.orders (id,customer_id,status) VALUES "
                "(1,1,'shipped'),(2,1,'pending')"
            )
            .format(sql.Identifier(schema))
            .as_string(connection.connection.driver_connection)
        )
        connection.exec_driver_sql(
            sql.SQL(
                "CREATE ROLE {} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT "
                "NOREPLICATION NOBYPASSRLS CONNECTION LIMIT 2 PASSWORD {}"
            )
            .format(sql.Identifier(role), sql.Literal(password))
            .as_string(connection.connection.driver_connection)
        )
        connection.exec_driver_sql(
            sql.SQL("GRANT CONNECT ON DATABASE queryflight_test TO {}")
            .format(sql.Identifier(role))
            .as_string(connection.connection.driver_connection)
        )
        connection.exec_driver_sql(
            sql.SQL("GRANT USAGE ON SCHEMA {} TO {}")
            .format(sql.Identifier(schema), sql.Identifier(role))
            .as_string(connection.connection.driver_connection)
        )
        connection.exec_driver_sql(
            sql.SQL("GRANT SELECT ON ALL TABLES IN SCHEMA {} TO {}")
            .format(sql.Identifier(schema), sql.Identifier(role))
            .as_string(connection.connection.driver_connection)
        )
    admin.dispose()
    yield settings, profile, schema, role, password
    cleanup = demo_engine(settings)
    with cleanup.begin() as connection:
        connection.execute(text("SELECT current_database()"))
        connection.exec_driver_sql(
            sql.SQL("DROP SCHEMA {} CASCADE")
            .format(sql.Identifier(schema))
            .as_string(connection.connection.driver_connection)
        )
        connection.exec_driver_sql(
            sql.SQL("REVOKE CONNECT ON DATABASE queryflight_test FROM {}")
            .format(sql.Identifier(role))
            .as_string(connection.connection.driver_connection)
        )
        connection.exec_driver_sql(
            sql.SQL("DROP ROLE {}")
            .format(sql.Identifier(role))
            .as_string(connection.connection.driver_connection)
        )
    cleanup.dispose()


def test_external_profile_metadata_analysis_plan_and_disconnect(external_demo, tmp_path):
    settings, profile, schema, role, password = external_demo
    admin = demo_engine(settings)
    with admin.connect() as connection:
        initial_orders = connection.execute(
            text(f"SELECT count(*) FROM {schema}.orders")
        ).scalar_one()
    admin.dispose()

    configured = settings.model_copy(
        update={"external_database": profile, "metadata_path": tmp_path / "database.sqlite"}
    )
    with TestClient(create_app(configured)) as client:
        status = client.get("/api/database/status")
        assert status.status_code == 200
        assert status.json()["configured"] and not status.json()["connected"]
        profiles = client.get("/api/database/profiles")
        assert profiles.status_code == 200
        assert profiles.json()["items"][0]["read_only"] is False
        assert password not in status.text
        assert role not in client.post("/api/database/connection/verify").text

        verified = client.post("/api/database/connection/verify")
        assert verified.status_code == 200, verified.text
        connected = client.post("/api/database/connection", json={"profile": profile.name})
        assert connected.status_code == 200, connected.text
        assert connected.json()["read_only"] is True

        schemas = client.get("/api/database/schemas")
        assert schemas.status_code == 200
        assert [item["name"] for item in schemas.json()["items"]] == [schema]
        page = client.get("/api/database/tables", params={"schema": schema, "limit": 1})
        assert page.status_code == 200 and page.json()["has_more"] is True
        details = client.get(f"/api/database/tables/{schema}/orders")
        assert details.status_code == 200
        info = details.json()["table"]
        assert {item["name"] for item in info["columns"]} == {"id", "customer_id", "status"}
        assert any(item["kind"] == "foreign key" for item in info["constraints"])
        assert any(item["name"].startswith("ix_") for item in info["indexes"])
        assert "Synthetic customer" not in details.text
        assert password not in details.text

        query = f"SELECT id, customer_id FROM {schema}.orders WHERE customer_id = 1"
        stale = {"X-Profile-Generation": str(connected.json()["generation"] - 1)}
        for response in (
            client.get("/api/database/schemas", headers=stale),
            client.get(
                "/api/sandbox/tables",
                params={"source": "external", "schema": schema},
                headers=stale,
            ),
            client.post("/api/database/analyze", json={"sql": query}, headers=stale),
            client.post(
                "/api/plans/explain", json={"sql": query, "database": "external"}, headers=stale
            ),
            client.delete("/api/database/connection", headers=stale),
        ):
            assert response.status_code == 409, response.text
            assert "changed" in response.json()["message"]
        analysis = client.post("/api/database/analyze", json={"sql": query})
        assert analysis.status_code == 200, analysis.text
        assert any(
            item["code"] == "existing_index_match" for item in analysis.json()["observations"]
        )
        star = client.post(
            "/api/database/analyze", json={"sql": f"SELECT o.* FROM {schema}.orders o"}
        )
        assert star.status_code == 200
        assert any(item["code"] == "select_star" for item in star.json()["observations"])
        unknown_alias = client.post(
            "/api/database/analyze",
            json={"sql": f"SELECT missing.id FROM {schema}.orders o"},
        )
        assert unknown_alias.status_code == 200
        assert any(
            item["code"] == "insufficient_context" for item in unknown_alias.json()["observations"]
        )
        quoted = client.post(
            "/api/database/analyze",
            json={"sql": f'SELECT "customer_id" FROM {schema}.orders'},
        )
        assert quoted.status_code == 200
        assert quoted.json()["observations"][0]["code"] == "insufficient_context"
        plan = client.post("/api/plans/explain", json={"sql": query, "database": "external"})
        assert plan.status_code == 200, plan.text
        assert plan.json()["database"] == "external"
        assert plan.json()["plan_type"] == "estimated"
        assert "actual loops" in " ".join(plan.json()["warnings"]).lower()
        assert "ANALYZE" not in plan.text

        unsupported = client.post(
            "/api/plans/explain",
            json={"sql": f"SELECT pg_sleep(1) FROM {schema}.orders", "database": "external"},
        )
        assert unsupported.status_code == 422
        writes = client.post(
            "/api/plans/explain",
            json={"sql": f"DELETE FROM {schema}.orders", "database": "external"},
        )
        assert writes.status_code == 422
        assert password not in (
            analysis.text
            + star.text
            + unknown_alias.text
            + quoted.text
            + plan.text
            + unsupported.text
            + writes.text
        )

        with pytest.raises(DBAPIError):
            engine = profile_engine(profile)
            try:
                with engine.begin() as connection:
                    connection.execute(text(f"INSERT INTO {schema}.orders VALUES (3,1,'x')"))
            finally:
                engine.dispose()
        disconnected = client.delete("/api/database/connection")
        assert disconnected.status_code == 200 and not disconnected.json()["connected"]
        assert client.get("/api/database/schemas").status_code == 409

    check = demo_engine(settings)
    with check.connect() as connection:
        final_orders = connection.execute(
            text(f"SELECT count(*) FROM {schema}.orders")
        ).scalar_one()
    check.dispose()
    assert final_orders == initial_orders == 2


def test_profile_rejects_remote_without_full_tls_verification():
    with pytest.raises(ValidationError):
        ExternalDatabaseProfile(
            name="remote test",
            environment="test",
            host="db.example.test",
            database="sample",
            username="reader",
            password=SecretStr("placeholder-secret"),
            sslmode="disable",
        )


def test_privileged_existing_role_is_rejected(external_demo):
    settings, _, schema, _, _ = external_demo
    profile = make_profile(
        settings,
        schema,
        settings.postgres_user,
        settings.postgres_password.get_secret_value(),
    )
    manager = DatabaseProfileManager(profile)
    with pytest.raises(ProfileError, match="administrative"):
        manager.verify()
