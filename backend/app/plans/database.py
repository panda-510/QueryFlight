"""Provision and connect to the least-privilege managed-demo planning role."""

from psycopg import sql
from sqlalchemy import URL, Engine, create_engine, text

from app.config import Settings


def provision_role(settings: Settings) -> None:
    """Run only from trusted bootstrap using the local demo administrator credentials."""
    if settings.plan_db_password is None:
        raise RuntimeError("PLAN_DB_PASSWORD is required to provision estimated-plan access.")
    admin = create_engine(
        settings.database_url,
        pool_pre_ping=True,
        pool_timeout=5,
        connect_args={"connect_timeout": 5},
    )
    try:
        role = settings.plan_db_user
        with admin.begin() as conn:
            found = conn.execute(
                text("SELECT 1 FROM pg_roles WHERE rolname = :name"), {"name": role}
            ).scalar()
            statement = (
                sql.SQL(
                    "ALTER ROLE {} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE "
                    "NOREPLICATION NOBYPASSRLS CONNECTION LIMIT 4 PASSWORD {}"
                )
                if found
                else sql.SQL(
                    "CREATE ROLE {} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE "
                    "NOREPLICATION NOBYPASSRLS CONNECTION LIMIT 4 PASSWORD {}"
                )
            )
            conn.exec_driver_sql(
                statement.format(
                    sql.Identifier(role), sql.Literal(settings.plan_db_password.get_secret_value())
                ).as_string(conn.connection.driver_connection)
            )
            conn.exec_driver_sql(
                "GRANT USAGE ON SCHEMA public TO "
                + sql.Identifier(role).as_string(conn.connection.driver_connection)
            )
            conn.exec_driver_sql(
                "REVOKE ALL ON ALL TABLES IN SCHEMA public FROM "
                + sql.Identifier(role).as_string(conn.connection.driver_connection)
            )
            conn.exec_driver_sql(
                "GRANT SELECT ON TABLE public.products, public.customers, public.orders, "
                "public.order_items, public.plan_products TO "
                + sql.Identifier(role).as_string(conn.connection.driver_connection)
            )
            conn.exec_driver_sql(
                "ALTER ROLE "
                + sql.Identifier(role).as_string(conn.connection.driver_connection)
                + " SET search_path = public"
            )
            conn.exec_driver_sql(
                "ALTER ROLE "
                + sql.Identifier(role).as_string(conn.connection.driver_connection)
                + " SET default_transaction_read_only = on"
            )
    finally:
        admin.dispose()


def plan_engine(settings: Settings) -> Engine | None:
    if settings.plan_db_password is None:
        return None
    url: URL = settings.plan_database_url
    return create_engine(
        url,
        pool_pre_ping=True,
        pool_size=settings.plan_limits.concurrency,
        max_overflow=0,
        pool_timeout=1,
        connect_args={
            "connect_timeout": 3,
            "options": (
                "-c default_transaction_read_only=on "
                f"-c statement_timeout={settings.plan_limits.statement_ms} "
                f"-c lock_timeout={settings.plan_limits.lock_ms} -c search_path=public"
            ),
        },
    )
