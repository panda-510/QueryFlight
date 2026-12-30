"""Operator-configured, read-only PostgreSQL profile lifecycle and metadata access."""

from __future__ import annotations

import threading
from dataclasses import dataclass
from threading import BoundedSemaphore
from typing import Any

from sqlalchemy import URL, Engine, create_engine, text
from sqlalchemy.exc import SQLAlchemyError

from app.config import ExternalDatabaseProfile


class ProfileError(Exception):
    def __init__(self, code: str, message: str, status: int = 422):
        super().__init__(message)
        self.code, self.message, self.status = code, message, status


@dataclass(frozen=True)
class ProfileSnapshot:
    profile: ExternalDatabaseProfile
    engine: Engine
    generation: int
    postgres_version: str


def profile_engine(profile: ExternalDatabaseProfile, *, pool_size: int | None = None) -> Engine:
    if not profile.configured or profile.password is None:
        raise ProfileError(
            "not_configured", "Configure an external development profile first.", 503
        )
    url = URL.create(
        "postgresql+psycopg",
        username=profile.username,
        password=profile.password.get_secret_value(),
        host=profile.host,
        port=profile.port,
        database=profile.database,
        query={
            "sslmode": profile.sslmode,
            **({"sslrootcert": str(profile.sslrootcert)} if profile.sslrootcert else {}),
        },
    )
    return create_engine(
        url,
        pool_pre_ping=True,
        pool_size=pool_size or profile.concurrency,
        max_overflow=0,
        pool_timeout=1,
        connect_args={
            **({"hostaddr": profile._pin, "gssencmode": "disable"} if profile._pin else {}),
            "connect_timeout": profile.connect_timeout,
            "options": (
                "-c default_transaction_read_only=on "
                f"-c statement_timeout={profile.statement_ms} "
                f"-c lock_timeout={profile.lock_ms} "
                f"-c search_path={','.join(profile.permitted_schemas)}"
            ),
        },
    )


def verify_profile(engine: Engine, profile: ExternalDatabaseProfile) -> str:
    """Verify identity, effective read-only mode and minimum role/database grants."""
    try:
        with engine.connect() as connection, connection.begin():
            connection.exec_driver_sql("SET TRANSACTION READ ONLY")
            identity = connection.execute(
                text(
                    "SELECT current_database(), current_user, session_user, "
                    "current_setting('server_version'), "
                    "current_setting('server_version_num')::integer, "
                    "current_setting('transaction_read_only') = 'on', "
                    "r.rolsuper, r.rolcreatedb, r.rolcreaterole, r.rolreplication, "
                    "r.rolbypassrls "
                    "FROM pg_roles r WHERE r.rolname = current_user"
                )
            ).one()
            database, role, session_role, version, version_num, readonly, *privileges = identity
            if version_num < 120000:
                raise ProfileError(
                    "unsupported_version",
                    "Database-only profiles require PostgreSQL 12 or newer.",
                    422,
                )
            if database != profile.database:
                raise ProfileError(
                    "database_mismatch", "Connected database does not match the configured profile."
                )
            if role != session_role or any(privileges):
                raise ProfileError(
                    "privileged_role",
                    "Use a dedicated login without administrative PostgreSQL privileges.",
                )
            membership = connection.execute(
                text(
                    "WITH RECURSIVE inherited(roleid) AS ("
                    " SELECT roleid FROM pg_auth_members WHERE member = ("
                    "   SELECT oid FROM pg_roles WHERE rolname = current_user)"
                    " UNION SELECT m.roleid FROM pg_auth_members m JOIN inherited i "
                    " ON m.member = i.roleid) SELECT EXISTS(SELECT 1 FROM inherited)"
                )
            ).scalar_one()
            if membership:
                raise ProfileError(
                    "role_membership",
                    "The configured login inherits other roles; use a standalone restricted login.",
                )
            schemas = connection.execute(
                text(
                    "SELECT n.nspname, has_schema_privilege(current_user, n.oid, 'USAGE'), "
                    "has_schema_privilege(current_user, n.oid, 'CREATE') "
                    "FROM pg_namespace n WHERE n.nspname = ANY(:schemas)"
                ),
                {"schemas": profile.permitted_schemas},
            ).all()
            if {item[0] for item in schemas} != set(profile.permitted_schemas):
                raise ProfileError(
                    "schema_unavailable",
                    "One or more permitted schemas do not exist or are not visible.",
                )
            if not readonly or any(not item[1] or item[2] for item in schemas):
                raise ProfileError(
                    "unsafe_permissions",
                    "Grant schema USAGE only and use a read-only PostgreSQL login.",
                )
            writable = connection.execute(
                text(
                    "SELECT EXISTS (SELECT 1 FROM pg_class c "
                    "JOIN pg_namespace n ON n.oid = c.relnamespace "
                    "WHERE n.nspname = ANY(:schemas) AND c.relkind IN ('r','p','v','m','f') "
                    "AND (has_table_privilege(current_user,c.oid,'INSERT') "
                    "OR has_table_privilege(current_user,c.oid,'UPDATE') "
                    "OR has_any_column_privilege(current_user,c.oid,'INSERT') "
                    "OR has_any_column_privilege(current_user,c.oid,'UPDATE') "
                    "OR has_table_privilege(current_user,c.oid,'DELETE') "
                    "OR has_table_privilege(current_user,c.oid,'TRUNCATE') "
                    "OR has_table_privilege(current_user,c.oid,'TRIGGER')))"
                ),
                {"schemas": profile.permitted_schemas},
            ).scalar_one()
            if writable:
                raise ProfileError(
                    "unsafe_permissions",
                    "The configured login has write privileges in a permitted schema.",
                )
            unreadable = connection.execute(
                text(
                    "SELECT EXISTS (SELECT 1 FROM pg_class c "
                    "JOIN pg_namespace n ON n.oid = c.relnamespace "
                    "WHERE n.nspname = ANY(:schemas) AND c.relkind IN ('r','p','v','m') "
                    "AND NOT has_table_privilege(current_user,c.oid,'SELECT'))"
                ),
                {"schemas": profile.permitted_schemas},
            ).scalar_one()
            if unreadable:
                raise ProfileError(
                    "insufficient_permissions",
                    "Grant SELECT on each permitted table or narrow the configured "
                    "schema allowlist.",
                    403,
                )
            return version
    except ProfileError:
        raise
    except SQLAlchemyError as error:
        sqlstate = getattr(getattr(error, "orig", None), "sqlstate", None)
        code = "connection_timeout" if sqlstate in {"57014", "55P03"} else "connection_failed"
        message = (
            "Connection verification timed out."
            if code == "connection_timeout"
            else (
                "Could not verify the configured development database. Check host, TLS, "
                "credentials and grants."
            )
        )
        raise ProfileError(code, message, 504 if code == "connection_timeout" else 503) from None


class DatabaseProfileManager:
    def __init__(self, profile: ExternalDatabaseProfile):
        self.profile = profile
        self._lock = threading.RLock()
        self._engine: Engine | None = None
        self._generation = 0
        self._version: str | None = None
        self.operations = BoundedSemaphore(profile.concurrency)
        self.lifecycle = BoundedSemaphore(1)

    @property
    def configured(self) -> bool:
        return self.profile.configured

    def status(self) -> dict[str, Any]:
        with self._lock:
            return {
                "configured": self.configured,
                "connected": self._engine is not None,
                "profile": self.profile.name if self.configured else None,
                "environment": self.profile.environment if self.configured else None,
                "database": self.profile.database if self.configured else None,
                "schemas": self.profile.permitted_schemas if self.configured else [],
                "postgres_version": self._version,
                "generation": self._generation,
                "read_only": self._engine is not None,
                "plan_available": self._engine is not None and self.profile.allow_estimated_plans,
            }

    def select(self, profile):
        with self._lock:
            self.disconnect()
            self.profile = profile

    def activate(self) -> dict[str, Any]:
        if not self.configured:
            raise ProfileError(
                "not_configured", "Configure an external development profile first.", 503
            )
        if not self.lifecycle.acquire(blocking=False):
            raise ProfileError("busy", "A profile verification is already in progress.", 429)
        try:
            with self._lock:
                generation = self._generation
            engine = profile_engine(self.profile)
            try:
                version = verify_profile(engine, self.profile)
                with self._lock:
                    if self._generation != generation:
                        raise ProfileError(
                            "stale_profile",
                            "The profile changed during verification; retry the connection.",
                            409,
                        )
                    old = self._engine
                    self._engine = engine
                    self._version = version
                    self._generation += 1
            except Exception:
                engine.dispose()
                raise
            if old is not None:
                old.dispose()
            return self.status()
        finally:
            self.lifecycle.release()

    def verify(self) -> dict[str, Any]:
        if not self.configured:
            raise ProfileError(
                "not_configured", "Configure an external development profile first.", 503
            )
        if not self.lifecycle.acquire(blocking=False):
            raise ProfileError("busy", "A profile verification is already in progress.", 429)
        try:
            engine = profile_engine(self.profile, pool_size=1)
            try:
                version = verify_profile(engine, self.profile)
                return {
                    "verified": True,
                    "profile": self.profile.name,
                    "postgres_version": version,
                }
            finally:
                engine.dispose()
        finally:
            self.lifecycle.release()

    def disconnect(self) -> dict[str, Any]:
        with self._lock:
            old, self._engine = self._engine, None
            self._version = None
            self._generation += 1
        if old is not None:
            old.dispose()
        return self.status()

    def snapshot(self, expected: str | None = None) -> ProfileSnapshot:
        with self._lock:
            if self._engine is None or self._version is None:
                raise ProfileError(
                    "disconnected", "Activate the configured profile before exploring it.", 409
                )
            # Legacy operator clients can omit the generation. UI profiles require it.
            if (self.profile._pin or expected is not None) and expected != str(self._generation):
                raise ProfileError(
                    "stale_profile", "Active database changed. Reload this page.", 409
                )
            return ProfileSnapshot(self.profile, self._engine, self._generation, self._version)

    def is_current(self, generation: int) -> bool:
        with self._lock:
            return self._engine is not None and self._generation == generation


def list_schemas(connection, schemas: list[str]) -> list[dict[str, Any]]:
    rows = connection.execute(
        text(
            "SELECT n.nspname, count(c.oid)::integer AS table_count "
            "FROM pg_namespace n LEFT JOIN pg_class c ON c.relnamespace=n.oid "
            "AND c.relkind IN ('r','p','v','m') WHERE n.nspname = ANY(:schemas) "
            "GROUP BY n.nspname ORDER BY n.nspname LIMIT 8"
        ),
        {"schemas": schemas},
    ).all()
    return [{"name": row[0], "table_count": row[1]} for row in rows]


def list_tables(connection, schema: str, limit: int, offset: int) -> dict[str, Any]:
    total = connection.execute(
        text(
            "SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace "
            "WHERE n.nspname=:schema AND c.relkind IN ('r','p','v','m')"
        ),
        {"schema": schema},
    ).scalar_one()
    rows = connection.execute(
        text(
            "SELECT c.relname, c.relkind, c.reltuples::bigint, "
            "(SELECT count(*)::integer FROM pg_attribute a WHERE a.attrelid=c.oid "
            "AND a.attnum>0 AND NOT a.attisdropped) AS column_count "
            "FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace "
            "WHERE n.nspname=:schema AND c.relkind IN ('r','p','v','m') "
            "ORDER BY c.relname LIMIT :limit OFFSET :offset"
        ),
        {"schema": schema, "limit": limit, "offset": offset},
    ).all()
    kind = {"r": "table", "p": "partitioned table", "v": "view", "m": "materialized view"}
    return {
        "items": [
            {
                "schema": schema,
                "name": row[0],
                "relation_type": kind[row[1]],
                "estimated_rows": max(0, row[2]) if row[2] >= 0 else None,
                "column_count": row[3],
            }
            for row in rows
        ],
        "total": total,
        "limit": limit,
        "offset": offset,
        "has_more": offset < 10000 and offset + len(rows) < total,
        "truncated": offset + len(rows) < total and offset >= 10000,
    }


def table_details(
    connection, schema: str, table: str, permitted_schemas: list[str]
) -> dict[str, Any]:
    relation = connection.execute(
        text(
            "SELECT c.oid, c.relkind, c.reltuples::bigint, "
            "pg_total_relation_size(c.oid)::bigint "
            "FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace "
            "WHERE n.nspname=:schema AND c.relname=:table "
            "AND c.relkind IN ('r','p','v','m')"
        ),
        {"schema": schema, "table": table},
    ).one_or_none()
    if relation is None:
        raise ProfileError(
            "table_unavailable", "The selected table is not visible in permitted schemas.", 404
        )
    oid, relkind, estimate, size = relation
    columns = connection.execute(
        text(
            "SELECT a.attname, format_type(a.atttypid,a.atttypmod), NOT a.attnotnull, "
            "(d.adbin IS NOT NULL), "
            "EXISTS(SELECT 1 FROM pg_constraint k WHERE k.conrelid=a.attrelid "
            "AND k.contype='p' AND a.attnum=ANY(k.conkey)), "
            "EXISTS(SELECT 1 FROM pg_constraint k WHERE k.conrelid=a.attrelid "
            "AND k.contype='f' AND a.attnum=ANY(k.conkey)) "
            "FROM pg_attribute a LEFT JOIN pg_attrdef d ON d.adrelid=a.attrelid "
            "AND d.adnum=a.attnum WHERE a.attrelid=:oid AND a.attnum>0 "
            "AND NOT a.attisdropped ORDER BY a.attnum LIMIT 257"
        ),
        {"oid": oid},
    ).all()
    constraints = connection.execute(
        text(
            "SELECT con.conname, con.contype, "
            "ARRAY(SELECT a.attname FROM unnest(con.conkey) WITH ORDINALITY k(attnum,ord) "
            "JOIN pg_attribute a ON a.attrelid=con.conrelid AND a.attnum=k.attnum ORDER BY k.ord), "
            "rn.nspname, rc.relname, "
            "ARRAY(SELECT a.attname FROM unnest(con.confkey) WITH ORDINALITY k(attnum,ord) "
            "JOIN pg_attribute a ON a.attrelid=con.confrelid AND a.attnum=k.attnum ORDER BY k.ord) "
            "FROM pg_constraint con LEFT JOIN pg_class rc ON rc.oid=con.confrelid "
            "LEFT JOIN pg_namespace rn ON rn.oid=rc.relnamespace "
            "WHERE con.conrelid=:oid AND con.contype IN ('p','f','u') "
            "ORDER BY con.conname LIMIT 257"
        ),
        {"oid": oid},
    ).all()
    indexes = connection.execute(
        text(
            "SELECT i.relname, am.amname, ix.indisunique, ix.indisprimary, ix.indisvalid, "
            "ix.indpred IS NOT NULL, ARRAY(SELECT CASE WHEN k.attnum=0 "
            "THEN 'expression (details withheld)' ELSE a.attname END "
            "FROM unnest(ix.indkey) WITH ORDINALITY k(attnum,ord) "
            "LEFT JOIN pg_attribute a ON a.attrelid=ix.indrelid AND a.attnum=k.attnum "
            "WHERE k.ord<=ix.indnkeyatts ORDER BY k.ord) "
            "FROM pg_index ix JOIN pg_class i ON i.oid=ix.indexrelid "
            "JOIN pg_am am ON am.oid=i.relam WHERE ix.indrelid=:oid "
            "ORDER BY i.relname LIMIT 257"
        ),
        {"oid": oid},
    ).all()
    kind = {"r": "table", "p": "partitioned table", "v": "view", "m": "materialized view"}
    ctype = {"p": "primary key", "f": "foreign key", "u": "unique"}
    return {
        "schema": schema,
        "name": table,
        "relation_type": kind[relkind],
        "estimated_rows": max(0, estimate) if estimate >= 0 else None,
        "size_bytes": size,
        "columns": [
            {
                "name": row[0],
                "data_type": row[1],
                "nullable": row[2],
                "has_default": row[3],
                "primary_key": row[4],
                "foreign_key": row[5],
            }
            for row in columns[:256]
        ],
        "constraints": [
            {
                "name": row[0],
                "kind": ctype[row[1]],
                "columns": row[2],
                "referenced_schema": row[3] if row[3] in permitted_schemas else None,
                "referenced_table": row[4] if row[3] in permitted_schemas else None,
                "referenced_columns": row[5] if row[3] in permitted_schemas else [],
            }
            for row in constraints[:256]
        ],
        "indexes": [
            {
                "name": row[0],
                "access_method": row[1],
                "columns": row[6],
                "unique": row[2],
                "primary": row[3],
                "valid": row[4],
                "partial": row[5],
            }
            for row in indexes[:256]
        ],
        "metadata_limited": (len(columns) > 256 or len(constraints) > 256 or len(indexes) > 256),
    }
