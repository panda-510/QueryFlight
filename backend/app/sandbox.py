"""One-process isolated PostgreSQL sandbox and conservative schema contract."""

from __future__ import annotations

import hashlib
import json
import re
import secrets
import threading
import time
import uuid
from dataclasses import dataclass
from typing import Literal

from psycopg import sql
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import URL, Engine, create_engine, text
from sqlalchemy.exc import SQLAlchemyError

from app.config import SandboxSettings


class SandboxError(Exception):
    def __init__(self, code: str, message: str, status: int = 422):
        super().__init__(message)
        self.code, self.message, self.status = code, message, status


class SandboxRequest(BaseModel):
    generation: int | None = None
    model_config = ConfigDict(extra="forbid", strict=True)
    source: Literal["managed_demo", "external"]
    schema_name: str = Field(
        alias="schema", min_length=1, max_length=63, pattern=r"^[a-z_][a-z0-9_]*$"
    )
    tables: list[str] = Field(min_length=1, max_length=20)


class ColumnSpec(BaseModel):
    name: str
    data_type: str
    nullable: bool
    identity: Literal["", "a", "d"]


class ConstraintSpec(BaseModel):
    name: str
    kind: Literal["p", "u", "f"]
    columns: list[str]
    ref_schema: str | None = None
    ref_table: str | None = None
    ref_columns: list[str] = Field(default_factory=list)
    update_action: str = "a"
    delete_action: str = "a"
    deferrable: bool = False
    initially_deferred: bool = False


class IndexSpec(BaseModel):
    name: str
    columns: list[str]
    unique: bool
    constraint_backed: bool = False


class TableSpec(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    schema_name: str = Field(alias="schema")
    name: str
    columns: list[ColumnSpec]
    constraints: list[ConstraintSpec]
    indexes: list[IndexSpec]


class CompatibilityIssue(BaseModel):
    table: str
    object: str
    reason: str
    action: str


class CompatibilityReport(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    source: str
    schema_name: str = Field(alias="schema")
    selected_tables: list[str]
    supported_tables: list[str]
    unsupported: list[CompatibilityIssue]
    missing_dependencies: list[str]
    constraints: int
    indexes: int
    schema_bytes: int
    can_create: bool
    limitations: list[str]


@dataclass(frozen=True)
class ExtractedSchema:
    tables: list[TableSpec]
    report: CompatibilityReport


def sandbox_engine(settings: SandboxSettings, database: str | None = None) -> Engine:
    if not settings.configured:
        raise SandboxError(
            "sandbox_unavailable", "Sandbox service credentials are not configured.", 503
        )
    return create_engine(
        URL.create(
            "postgresql+psycopg",
            username=settings.admin_username,
            password=settings.admin_password.get_secret_value(),
            host=settings.host,
            port=settings.port,
            database=database or settings.control_database,
        ),
        pool_pre_ping=True,
        pool_size=1,
        max_overflow=0,
        pool_timeout=1,
        connect_args={
            "connect_timeout": settings.connect_timeout,
            "options": (
                f"-c statement_timeout={settings.statement_ms} -c lock_timeout={settings.lock_ms}"
            ),
        },
    )


def _token_hash(settings: SandboxSettings) -> str:
    token = settings.instance_token.get_secret_value().encode()
    return hashlib.sha256(token).hexdigest()


def verify_sandbox_service(connection, settings: SandboxSettings) -> None:
    row = connection.execute(
        text(
            "SELECT instance_token,service_role FROM qf_control.instance_identity "
            "WHERE singleton=true"
        )
    ).one_or_none()
    current_database, current_role = connection.execute(
        text("SELECT current_database(),current_user")
    ).one()
    if (
        row is None
        or current_database != settings.control_database
        or current_role != settings.admin_username
        or not secrets.compare_digest(row[0], settings.instance_token.get_secret_value())
        or row[1] != settings.admin_username
    ):
        raise SandboxError(
            "sandbox_identity_mismatch", "The managed sandbox identity could not be verified.", 503
        )


_ACTIONS = {"a": "NO ACTION", "r": "RESTRICT", "c": "CASCADE", "n": "SET NULL", "d": "SET DEFAULT"}


def _safe_type(value: str) -> str | None:
    value = value.lower()
    exact = {
        "smallint",
        "integer",
        "bigint",
        "boolean",
        "text",
        "character varying",
        "real",
        "double precision",
        "date",
        "timestamp without time zone",
        "timestamp with time zone",
        "uuid",
        "bytea",
    }
    if value in exact:
        return value
    if re.fullmatch(r"character varying\([1-9][0-9]{0,3}\)", value):
        return value
    if re.fullmatch(r"numeric\([1-9][0-9]{0,2},[0-9]{1,2}\)", value):
        precision, scale = map(int, re.findall(r"\d+", value))
        return value if precision <= 100 and scale <= precision else None
    return None


# PostgreSQL catalog node tags and built-in OIDs only. Never deparse a default
# (type output functions may run), read its literal bytes or replay source SQL.
def _default_kind(nodes: list[str], typ: str, owned: bool) -> str | None:
    serial_cast = {"smallint": ["FUNCEXPR714"], "integer": ["FUNCEXPR480"], "bigint": []}
    if owned and typ in serial_cast and nodes == serial_cast[typ] + ["FUNCEXPR1574", "CONST2205"]:
        return "serial"
    if typ.startswith("timestamp"):
        cast = ["FUNCEXPR2027"] if typ == "timestamp without time zone" else []
        if nodes in (cast + ["FUNCEXPR1299"], cast + ["SQLVALUEFUNCTION3"]):
            return "timestamp"
    if len(nodes) == 1 and nodes[0] in {
        "CONST16",
        "CONST20",
        "CONST21",
        "CONST23",
        "CONST25",
        "CONST1043",
        "CONST1082",
        "CONST1114",
        "CONST1184",
        "CONST1700",
        "CONST2950",
    }:
        return "constant"
    if typ.startswith("character varying(") and nodes == [
        "FUNCEXPR669",
        "CONST1043",
        "CONST23",
        "CONST16",
    ]:
        return "constant"
    if typ.startswith("numeric(") and nodes in (
        ["FUNCEXPR1703", "CONST1700", "CONST23"],
        ["FUNCEXPR1703", "FUNCEXPR1740", "CONST23", "CONST23"],
    ):
        return "constant"
    return None


def extract_schema(
    connection, schema: str, selected: list[str], source: str, limits: SandboxSettings
) -> ExtractedSchema:
    """Read only fixed pg_catalog metadata; never selects source table rows."""
    if schema.startswith("pg_") or schema == "information_schema":
        raise SandboxError("schema_restricted", "System schemas cannot be recreated.", 403)
    if (
        not selected
        or len(selected) > limits.max_tables
        or len(set(selected)) != len(selected)
        or any(not name or len(name.encode("utf-8")) > 63 for name in selected)
    ):
        raise SandboxError("table_limit", "Select unique table names within the configured limits.")
    relations = connection.execute(
        text(
            "SELECT c.oid,c.relname,c.relkind,c.relrowsecurity OR c.relforcerowsecurity, "
            "EXISTS(SELECT 1 FROM pg_trigger t WHERE t.tgrelid=c.oid AND NOT t.tgisinternal), "
            "c.relispartition OR EXISTS(SELECT FROM pg_inherits h "
            "WHERE h.inhparent=c.oid OR h.inhrelid=c.oid) "
            "FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace "
            "WHERE n.nspname=:schema AND c.relname=ANY(:names) ORDER BY c.relname LIMIT :cap"
        ),
        {"schema": schema, "names": selected, "cap": limits.max_tables + 1},
    ).all()
    by_name = {row[1]: row for row in relations}
    if set(by_name) != set(selected):
        raise SandboxError(
            "table_unavailable",
            "One or more selected tables are not visible in this source context.",
            404,
        )

    issues: list[CompatibilityIssue] = []
    omissions: list[str] = []
    missing: set[str] = set()
    tables: list[TableSpec] = []
    total_constraints = 0
    total_indexes = 0
    for name in selected:
        oid, _, relkind, rls, triggers, inherited = by_name[name]
        start = len(issues)
        if relkind != "r" or inherited:
            issues.append(
                CompatibilityIssue(
                    table=name,
                    object="relation",
                    reason="Select ordinary tables without partitioning or inheritance.",
                    action="Select an ordinary table.",
                )
            )
        if rls:
            issues.append(
                CompatibilityIssue(
                    table=name,
                    object="row security",
                    reason="RLS semantics are not recreated.",
                    action="Exclude this table.",
                )
            )
        if triggers:
            issues.append(
                CompatibilityIssue(
                    table=name,
                    object="trigger",
                    reason="Triggers are neither copied nor executed.",
                    action="Exclude this table.",
                )
            )

        raw_columns = connection.execute(
            text(
                "SELECT a.attname,format_type(a.atttypid,a.atttypmod),NOT a.attnotnull,"
                "a.attidentity,a.attgenerated,d.adbin IS NOT NULL,t.typtype,tn.nspname, "
                "a.attcollation=t.typcollation, "
                "ARRAY(SELECT split_part(part,' ',1)||split_part(part,' ',3) "
                "FROM regexp_split_to_table(CASE WHEN octet_length(d.adbin::text)<=4096 "
                "THEN d.adbin::text END,'[{]') WITH ORDINALITY AS parts(part,pos) "
                "WHERE pos>1 ORDER BY pos LIMIT 8), "
                "EXISTS(SELECT FROM pg_depend dep JOIN pg_class seq ON seq.oid=dep.refobjid "
                "JOIN pg_depend owner ON owner.objid=seq.oid "
                "WHERE dep.classid='pg_attrdef'::regclass AND dep.objid=d.oid "
                "AND dep.refclassid='pg_class'::regclass AND seq.relkind='S' "
                "AND owner.classid='pg_class'::regclass AND owner.refclassid='pg_class'::regclass "
                "AND owner.refobjid=a.attrelid AND owner.refobjsubid=a.attnum "
                "AND owner.deptype='a') "
                "FROM pg_attribute a JOIN pg_type t ON t.oid=a.atttypid "
                "JOIN pg_namespace tn ON tn.oid=t.typnamespace "
                "LEFT JOIN pg_attrdef d ON d.adrelid=a.attrelid AND d.adnum=a.attnum "
                "WHERE a.attrelid=:oid AND a.attnum>0 AND NOT a.attisdropped "
                "ORDER BY a.attnum LIMIT :cap"
            ),
            {"oid": oid, "cap": limits.max_columns_per_table + 1},
        ).all()
        if len(raw_columns) > limits.max_columns_per_table:
            issues.append(
                CompatibilityIssue(
                    table=name,
                    object="columns",
                    reason="Column count exceeds the configured cap.",
                    action="Select fewer tables or exclude this table.",
                )
            )
        columns: list[ColumnSpec] = []
        for (
            col,
            typ,
            nullable,
            identity,
            generated,
            has_default,
            type_kind,
            type_schema,
            default_collation,
            nodes,
            owned,
        ) in raw_columns[: limits.max_columns_per_table]:
            safe_type = (
                _safe_type(typ) if type_schema == "pg_catalog" and type_kind == "b" else None
            )
            if safe_type is None:
                issues.append(
                    CompatibilityIssue(
                        table=name,
                        object=f"column {col}",
                        reason=f"Unsupported type: {typ}.",
                        action="Exclude this table or use an independent fixture.",
                    )
                )
                continue
            if not default_collation:
                issues.append(
                    CompatibilityIssue(
                        table=name,
                        object=f"column {col}",
                        reason="Explicit non-default column collations are not recreated.",
                        action="Exclude this table.",
                    )
                )
            if generated:
                issues.append(
                    CompatibilityIssue(
                        table=name,
                        object=f"column {col}",
                        reason="Generated columns are not supported.",
                        action="Exclude this table.",
                    )
                )
            if has_default and not identity and not generated:
                kind = None if source == "sandbox" else _default_kind(nodes, safe_type, owned)
                if kind == "serial" and not nullable:
                    identity = "d"
                    omissions.append(
                        f"{name}.{col} uses a fresh sandbox identity, with no source state."
                    )
                elif kind in {"timestamp", "constant"}:
                    omissions.append(
                        f"{name}.{col} omits its {kind} default. Generation supplies values."
                    )
                else:
                    issues.append(
                        CompatibilityIssue(
                            table=name,
                            object=f"default {col}",
                            reason="Unsupported default. No source expressions are run.",
                            action="Exclude this table or use an independent fixture.",
                        )
                    )
            columns.append(
                ColumnSpec(name=col, data_type=safe_type, nullable=nullable, identity=identity)
            )

        raw_constraints = connection.execute(
            text(
                "SELECT con.conname,con.contype,ARRAY(SELECT a.attname FROM "
                "unnest(con.conkey) WITH ORDINALITY k(attnum,ord) JOIN pg_attribute a "
                "ON a.attrelid=con.conrelid AND a.attnum=k.attnum ORDER BY k.ord),"
                "rn.nspname,rc.relname,ARRAY(SELECT a.attname FROM "
                "unnest(con.confkey) WITH ORDINALITY k(attnum,ord) JOIN pg_attribute a "
                "ON a.attrelid=con.confrelid AND a.attnum=k.attnum ORDER BY k.ord),"
                "con.confupdtype,con.confdeltype,con.condeferrable,con.condeferred,"
                "con.confmatchtype,con.convalidated, "
                "(to_jsonb(con)->>'confdelsetcols') IS NOT NULL "
                "FROM pg_constraint con LEFT JOIN pg_class rc ON rc.oid=con.confrelid "
                "LEFT JOIN pg_namespace rn ON rn.oid=rc.relnamespace "
                "WHERE con.conrelid=:oid ORDER BY con.conname LIMIT :cap"
            ),
            {"oid": oid, "cap": limits.max_constraints + 1},
        ).all()
        if len(raw_constraints) > limits.max_constraints:
            issues.append(
                CompatibilityIssue(
                    table=name,
                    object="constraints",
                    reason="Constraint count exceeds the configured cap.",
                    action="Select fewer tables.",
                )
            )
        constraints: list[ConstraintSpec] = []
        total_constraints += len(raw_constraints)
        for row in raw_constraints[: limits.max_constraints]:
            (
                cname,
                kind,
                cols,
                ref_schema,
                ref_table,
                ref_cols,
                update,
                delete,
                defer,
                deferred,
                match,
                validated,
                partial_action,
            ) = row
            if kind not in {"p", "u", "f"}:
                issues.append(
                    CompatibilityIssue(
                        table=name,
                        object=f"constraint {cname}",
                        reason="Check, exclusion and other constraint types are unsupported.",
                        action="Exclude this table or use an independent fixture.",
                    )
                )
                continue
            if (
                partial_action
                or not validated
                or (kind == "f" and (match != "s" or "d" in (update, delete)))
            ):
                issues.append(
                    CompatibilityIssue(
                        table=name,
                        object=f"constraint {cname}",
                        reason=(
                            "Only validated constraints with default foreign-key match "
                            "semantics and no SET DEFAULT or column-specific action are supported."
                        ),
                        action="Exclude this table or use an independent fixture.",
                    )
                )
                continue
            if kind == "f" and (ref_schema != schema or ref_table not in selected):
                missing.add(f"{ref_schema}.{ref_table}")
                continue
            constraints.append(
                ConstraintSpec(
                    name=cname,
                    kind=kind,
                    columns=list(cols),
                    ref_schema=ref_schema if kind == "f" else None,
                    ref_table=ref_table if kind == "f" else None,
                    ref_columns=list(ref_cols or []),
                    update_action=update,
                    delete_action=delete,
                    deferrable=defer,
                    initially_deferred=deferred,
                )
            )

        raw_indexes = connection.execute(
            text(
                "SELECT i.relname,am.amname,ix.indisunique,ix.indisprimary,ix.indpred IS NOT NULL,"
                "ix.indexprs IS NOT NULL,ix.indnkeyatts,ix.indnatts,ARRAY(SELECT a.attname FROM "
                "unnest(ix.indkey) WITH ORDINALITY k(attnum,ord) LEFT JOIN pg_attribute a "
                "ON a.attrelid=ix.indrelid AND a.attnum=k.attnum WHERE k.ord<=ix.indnkeyatts "
                "ORDER BY k.ord),EXISTS(SELECT 1 FROM pg_constraint con "
                "WHERE con.conindid=ix.indexrelid AND con.conrelid=ix.indrelid "
                "AND con.contype IN ('p','u')),ix.indisvalid,"
                "coalesce((to_jsonb(ix)->>'indnullsnotdistinct')::boolean,false),"
                "EXISTS(SELECT 1 FROM "
                "unnest(ix.indclass) op(oid) JOIN pg_opclass opc ON opc.oid=op.oid "
                "JOIN pg_namespace ns ON ns.oid=opc.opcnamespace WHERE ns.nspname<>'pg_catalog' "
                "OR NOT opc.opcdefault) OR EXISTS(SELECT FROM pg_attribute a "
                "JOIN pg_type t ON t.oid=a.atttypid WHERE a.attrelid=ix.indexrelid "
                "AND a.attnum>0 AND a.attcollation<>t.typcollation),"
                "EXISTS(SELECT 1 FROM unnest(ix.indoption) opt(value) WHERE opt.value<>0) "
                "FROM pg_index ix JOIN pg_class i ON i.oid=ix.indexrelid "
                "JOIN pg_am am ON am.oid=i.relam WHERE ix.indrelid=:oid "
                "ORDER BY i.relname LIMIT :cap"
            ),
            {"oid": oid, "cap": limits.max_indexes + 1},
        ).all()
        if len(raw_indexes) > limits.max_indexes:
            issues.append(
                CompatibilityIssue(
                    table=name,
                    object="indexes",
                    reason="Index count exceeds the configured cap.",
                    action="Select fewer tables.",
                )
            )
        indexes: list[IndexSpec] = []
        total_indexes += len(raw_indexes)
        for (
            idx,
            method,
            unique,
            primary,
            partial,
            expression,
            key_count,
            attribute_count,
            idxcols,
            backed,
            valid,
            nulls_not_distinct,
            custom_opclass,
            ordered,
        ) in raw_indexes[: limits.max_indexes]:
            if (
                method != "btree"
                or partial
                or expression
                or custom_opclass
                or not valid
                or ordered
                or nulls_not_distinct
                or attribute_count != key_count
                or not idxcols
                or any(col is None for col in idxcols)
                or len(idxcols) != key_count
            ):
                issues.append(
                    CompatibilityIssue(
                        table=name,
                        object=f"index {idx}",
                        reason=(
                            "Only valid ordinary btree indexes on named columns with "
                            "default ordering, operator classes, collations and null semantics "
                            "are supported."
                        ),
                        action="Exclude this table or use an independent fixture.",
                    )
                )
                continue
            if primary or backed:
                continue
            indexes.append(IndexSpec(name=idx, columns=list(idxcols), unique=unique))
        if len(issues) == start:
            tables.append(
                TableSpec(
                    schema_name=schema,
                    name=name,
                    columns=columns,
                    constraints=constraints,
                    indexes=indexes,
                )
            )

    schema_bytes = len(
        json.dumps(
            [t.model_dump(mode="json", by_alias=True) for t in tables], separators=(",", ":")
        ).encode()
    )
    if schema_bytes > limits.max_schema_bytes:
        issues.append(
            CompatibilityIssue(
                table="*",
                object="schema",
                reason="Structured schema exceeds the configured byte cap.",
                action="Select fewer tables.",
            )
        )
    if total_constraints > limits.max_constraints or total_indexes > limits.max_indexes:
        issues.append(
            CompatibilityIssue(
                table="*",
                object="schema limits",
                reason="Total constraints or indexes exceed the configured cap.",
                action="Select fewer tables.",
            )
        )
    report = CompatibilityReport(
        source=source,
        schema_name=schema,
        selected_tables=selected,
        supported_tables=[t.name for t in tables],
        unsupported=issues,
        missing_dependencies=sorted(missing),
        constraints=total_constraints,
        indexes=total_indexes,
        schema_bytes=schema_bytes,
        can_create=bool(tables) and not issues and not missing,
        limitations=[
            "Source records, sequence values, triggers, checks, functions, views and "
            "extensions are not copied.",
            *omissions,
            "Only this explicitly reported supported subset is recreated; it is not a full clone.",
        ],
    )
    return ExtractedSchema(tables, report)


class SandboxManager:
    """Database ownership ledger and one-active-sandbox lifecycle."""

    def __init__(self, settings: SandboxSettings):
        self.settings = settings
        self.lifecycle = threading.BoundedSemaphore(1)
        self.operations = threading.BoundedSemaphore(4)

    def _acquire_operation(self) -> None:
        if not self.operations.acquire(blocking=False):
            raise SandboxError(
                "sandbox_busy", "Sandbox operation capacity is busy; retry shortly.", 429
            )

    def _engine(self, database: str | None = None) -> Engine:
        return sandbox_engine(self.settings, database)

    @staticmethod
    def _execute(connection, statement):
        if isinstance(statement, sql.Composable):
            driver = connection.connection.driver_connection
            return connection.exec_driver_sql(statement.as_string(driver))
        return connection.execute(statement)

    def _ledger(self, connection):
        return connection.execute(
            text(
                "SELECT sandbox_id,database_name,source,schema_name,state,report,error "
                "FROM qf_control.sandboxes ORDER BY created_at DESC LIMIT 1"
            )
        ).one_or_none()

    def status(self) -> dict:
        self._acquire_operation()
        try:
            return self._status()
        finally:
            self.operations.release()

    def _status(self) -> dict:
        if not self.settings.configured:
            return {"available": False, "state": "unavailable", "sandbox_id": None}
        engine = self._engine()
        try:
            with engine.connect() as connection:
                verify_sandbox_service(connection, self.settings)
                row = self._ledger(connection)
            if row is None:
                return {"available": True, "state": "not_created", "sandbox_id": None}
            return {
                "available": True,
                "state": row[4],
                "sandbox_id": str(row[0]),
                "source": row[2],
                "schema": row[3],
                "report": row[5],
                "error": row[6],
            }
        except SQLAlchemyError:
            return {"available": False, "state": "unavailable", "sandbox_id": None}
        finally:
            engine.dispose()

    def create(self, extracted: ExtractedSchema) -> dict:
        if not extracted.report.can_create:
            raise SandboxError(
                "incompatible_schema",
                "Resolve compatibility issues and missing dependencies before "
                "creating the sandbox.",
                422,
            )
        self._acquire_operation()
        if not self.lifecycle.acquire(blocking=False):
            self.operations.release()
            raise SandboxError(
                "lifecycle_busy", "A sandbox lifecycle operation is already in progress.", 429
            )
        started = time.monotonic()
        sandbox_id = str(uuid.uuid4())
        database = f"qf_sbx_{uuid.uuid4().hex}"
        control = None
        created = False
        try:
            control = self._engine()
            with control.begin() as connection:
                verify_sandbox_service(connection, self.settings)
                current = self._ledger(connection)
                if current is not None and current[4] != "deleted":
                    raise SandboxError(
                        "sandbox_exists",
                        "Delete or recover the existing sandbox before creating another.",
                        409,
                    )
                connection.execute(
                    text(
                        "INSERT INTO qf_control.sandboxes "
                        "(sandbox_id,database_name,source,schema_name,state,report,token_hash) "
                        "VALUES (CAST(:id AS uuid),:db,:source,:schema,'creating',"
                        "CAST(:report AS jsonb),:hash)"
                    ),
                    {
                        "id": sandbox_id,
                        "db": database,
                        "source": extracted.report.source,
                        "schema": extracted.report.schema_name,
                        "report": extracted.report.model_dump_json(by_alias=True),
                        "hash": _token_hash(self.settings),
                    },
                )
            with control.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
                verify_sandbox_service(connection, self.settings)
                self._execute_ddl(
                    connection,
                    sql.SQL("CREATE DATABASE {} TEMPLATE template0 ENCODING 'UTF8'").format(
                        sql.Identifier(database)
                    ),
                    started,
                )
                created = True
            target = self._engine(database)
            try:
                self._recreate_and_verify(target, sandbox_id, extracted, started)
            finally:
                target.dispose()
            with control.begin() as connection:
                verify_sandbox_service(connection, self.settings)
                connection.execute(
                    text(
                        "UPDATE qf_control.sandboxes SET state='ready',error=NULL "
                        "WHERE sandbox_id=CAST(:id AS uuid) AND token_hash=:hash"
                    ),
                    {"id": sandbox_id, "hash": _token_hash(self.settings)},
                )
            return self._status()
        except Exception as error:
            message = (
                error.message
                if isinstance(error, SandboxError)
                else "Sandbox creation failed; source data and schema were not modified."
            )
            if created:
                try:
                    self._drop_owned(control, sandbox_id, database)
                except Exception:
                    message += (
                        " Partial sandbox cleanup was not confirmed; the failed "
                        "resource remains recorded."
                    )
            if control is not None:
                try:
                    with control.begin() as connection:
                        verify_sandbox_service(connection, self.settings)
                        connection.execute(
                            text(
                                "UPDATE qf_control.sandboxes SET state='failed',error=:error "
                                "WHERE state <> 'deleted' AND "
                                "sandbox_id=CAST(:id AS uuid) AND token_hash=:hash"
                            ),
                            {
                                "error": message[:500],
                                "id": sandbox_id,
                                "hash": _token_hash(self.settings),
                            },
                        )
                except SQLAlchemyError:
                    pass
            if isinstance(error, SandboxError):
                raise
            raise SandboxError("creation_failed", message, 500) from None
        finally:
            try:
                if control is not None:
                    control.dispose()
            finally:
                self.lifecycle.release()
                self.operations.release()

    def _execute_ddl(self, connection, statement, started: float):
        remaining_ms = int(
            (self.settings.create_timeout_seconds - (time.monotonic() - started)) * 1000
        )
        if remaining_ms <= 0:
            raise SandboxError("creation_timeout", "Sandbox creation exceeded its time limit.", 504)
        timeout_ms = min(remaining_ms, self.settings.statement_ms)
        connection.execute(
            text("SELECT set_config('statement_timeout', :value, true)"),
            {"value": f"{timeout_ms}ms"},
        )
        self._execute(connection, statement)

    @staticmethod
    def _constraint_sql(constraint: ConstraintSpec):
        columns = sql.SQL(", ").join(sql.Identifier(col) for col in constraint.columns)
        if constraint.kind == "p":
            body = sql.SQL("PRIMARY KEY ({})").format(columns)
        elif constraint.kind == "u":
            body = sql.SQL("UNIQUE ({})").format(columns)
        else:
            update, delete = (
                _ACTIONS.get(constraint.update_action),
                _ACTIONS.get(constraint.delete_action),
            )
            if update is None or delete is None:
                raise SandboxError("unsupported_constraint", "Foreign key action is unsupported.")
            body = sql.SQL(
                "FOREIGN KEY ({}) REFERENCES {}.{} ({}) ON UPDATE {} ON DELETE {}"
            ).format(
                columns,
                sql.Identifier(constraint.ref_schema),
                sql.Identifier(constraint.ref_table),
                sql.SQL(", ").join(sql.Identifier(col) for col in constraint.ref_columns),
                sql.SQL(update),
                sql.SQL(delete),
            )
        defer = sql.SQL("")
        if constraint.deferrable:
            mode = "DEFERRED" if constraint.initially_deferred else "IMMEDIATE"
            defer = sql.SQL(" DEFERRABLE INITIALLY {}").format(sql.SQL(mode))
        return sql.SQL("CONSTRAINT {} {}{}").format(sql.Identifier(constraint.name), body, defer)

    def _recreate_and_verify(
        self, engine: Engine, sandbox_id: str, extracted: ExtractedSchema, started: float
    ) -> None:
        with engine.begin() as connection:
            connection.exec_driver_sql("SET TRANSACTION READ WRITE")
            self._execute_ddl(connection, text("CREATE SCHEMA qf_internal"), started)
            self._execute_ddl(
                connection,
                text(
                    "CREATE TABLE qf_internal.identity ("
                    "singleton boolean PRIMARY KEY DEFAULT true CHECK (singleton), "
                    "sandbox_id uuid NOT NULL, token text NOT NULL)"
                ),
                started,
            )
            self._execute_ddl(
                connection,
                text(
                    "INSERT INTO qf_internal.identity(singleton,sandbox_id,token) "
                    "VALUES(true,CAST(:id AS uuid),:token)"
                ).bindparams(id=sandbox_id, token=self.settings.instance_token.get_secret_value()),
                started,
            )
            from app.generation import digest

            connection.exec_driver_sql(
                "CREATE TABLE qf_internal.dataset (fingerprint text NOT NULL, info jsonb NOT NULL)"
            )
            connection.execute(
                text(
                    "INSERT INTO qf_internal.dataset VALUES (:fp, "
                    "jsonb_build_object('state','empty'))"
                ),
                {"fp": digest(extracted.tables)},
            )
        # Keep ownership verifiable if application DDL rolls back.
        with engine.begin() as connection:
            self._execute_ddl(
                connection,
                sql.SQL("CREATE SCHEMA IF NOT EXISTS {}").format(
                    sql.Identifier(extracted.report.schema_name)
                ),
                started,
            )
            for table in extracted.tables:
                columns = []
                for column in table.columns:
                    definition = sql.SQL("{} {}{}").format(
                        sql.Identifier(column.name),
                        sql.SQL(column.data_type),
                        sql.SQL(" NOT NULL" if not column.nullable else ""),
                    )
                    if column.identity:
                        identity_mode = "ALWAYS" if column.identity == "a" else "BY DEFAULT"
                        definition += sql.SQL(" GENERATED {} AS IDENTITY").format(
                            sql.SQL(identity_mode)
                        )
                    columns.append(definition)
                columns.extend(
                    self._constraint_sql(c) for c in table.constraints if c.kind in {"p", "u"}
                )
                ddl = sql.SQL("CREATE TABLE {}.{} ({})").format(
                    sql.Identifier(table.schema_name),
                    sql.Identifier(table.name),
                    sql.SQL(", ").join(columns),
                )
                self._execute_ddl(connection, ddl, started)
            # Foreign keys can reference standalone unique indexes on other tables.
            for table in extracted.tables:
                for index in table.indexes:
                    columns = sql.SQL(", ").join(sql.Identifier(name) for name in index.columns)
                    unique = sql.SQL("UNIQUE ") if index.unique else sql.SQL("")
                    ddl = sql.SQL("CREATE {}INDEX {} ON {}.{} USING btree ({})").format(
                        unique,
                        sql.Identifier(index.name),
                        sql.Identifier(table.schema_name),
                        sql.Identifier(table.name),
                        columns,
                    )
                    self._execute_ddl(connection, ddl, started)
            for table in extracted.tables:
                for constraint in table.constraints:
                    if constraint.kind == "f":
                        ddl = sql.SQL("ALTER TABLE {}.{} ADD {}").format(
                            sql.Identifier(table.schema_name),
                            sql.Identifier(table.name),
                            self._constraint_sql(constraint),
                        )
                        self._execute_ddl(connection, ddl, started)
        self._verify_target(engine, sandbox_id, extracted)

    def _verify_target(self, engine: Engine, sandbox_id: str, extracted: ExtractedSchema):
        with engine.connect() as connection:
            identity = connection.execute(
                text("SELECT sandbox_id,token FROM qf_internal.identity WHERE singleton=true")
            ).one_or_none()
            if (
                identity is None
                or str(identity[0]) != sandbox_id
                or not secrets.compare_digest(
                    identity[1], self.settings.instance_token.get_secret_value()
                )
            ):
                raise SandboxError(
                    "sandbox_identity_mismatch", "Sandbox identity verification failed.", 503
                )
            actual = extract_schema(
                connection,
                extracted.report.schema_name,
                [table.name for table in extracted.tables],
                "sandbox",
                self.settings,
            )
            expected = [table.model_dump(mode="json", by_alias=True) for table in extracted.tables]
            observed = [table.model_dump(mode="json", by_alias=True) for table in actual.tables]
            if (
                actual.report.unsupported
                or actual.report.missing_dependencies
                or expected != observed
            ):
                raise SandboxError(
                    "verification_failed",
                    "Recreated catalog metadata does not match the supported source schema.",
                    500,
                )
            for table in extracted.tables:
                count = self._execute(
                    connection,
                    sql.SQL("SELECT count(*) FROM {}.{}").format(
                        sql.Identifier(table.schema_name), sql.Identifier(table.name)
                    ),
                ).scalar_one()
                if count != 0:
                    raise SandboxError(
                        "verification_failed",
                        "Sandbox unexpectedly contains application records.",
                        500,
                    )

    def inspect(self, sandbox_id: str) -> dict:
        self._acquire_operation()
        control = None
        try:
            control = self._engine()
            with control.connect() as connection:
                verify_sandbox_service(connection, self.settings)
                row = self._ledger(connection)
            if row is None or str(row[0]) != sandbox_id or row[4] != "ready":
                raise SandboxError(
                    "sandbox_unavailable", "A verified ready sandbox was not found.", 404
                )
            target = self._engine(row[1])
            try:
                with target.connect() as connection:
                    identity = connection.execute(
                        text(
                            "SELECT sandbox_id,token FROM qf_internal.identity WHERE singleton=true"
                        )
                    ).one_or_none()
                    if (
                        identity is None
                        or str(identity[0]) != sandbox_id
                        or not secrets.compare_digest(
                            identity[1], self.settings.instance_token.get_secret_value()
                        )
                    ):
                        raise SandboxError(
                            "sandbox_identity_mismatch",
                            "Sandbox identity verification failed.",
                            503,
                        )
                    table_names = row[5]["supported_tables"]
                    actual = extract_schema(
                        connection, row[3], table_names, "sandbox", self.settings
                    )
                    if actual.report.unsupported or actual.report.missing_dependencies:
                        raise SandboxError(
                            "verification_failed",
                            "Sandbox metadata no longer matches its verified schema.",
                            500,
                        )
                    return {
                        "sandbox_id": sandbox_id,
                        "database": row[1],
                        "source": row[2],
                        "schema": row[3],
                        "tables": [
                            table.model_dump(mode="json", by_alias=True) for table in actual.tables
                        ],
                        "report": row[5],
                    }
            finally:
                target.dispose()
        finally:
            try:
                if control is not None:
                    control.dispose()
            finally:
                self.operations.release()

    def _drop_owned(self, control: Engine, sandbox_id: str, database: str):
        if not re.fullmatch(r"qf_sbx_[0-9a-f]{32}", database):
            raise SandboxError(
                "ownership_unverified", "Sandbox identity is invalid; refusing deletion.", 403
            )
        with control.begin() as connection:
            verify_sandbox_service(connection, self.settings)
            row = connection.execute(
                text(
                    "SELECT database_name,token_hash FROM qf_control.sandboxes "
                    "WHERE sandbox_id=CAST(:id AS uuid)"
                ),
                {"id": sandbox_id},
            ).one_or_none()
            if row is None or row[0] != database or row[1] != _token_hash(self.settings):
                raise SandboxError(
                    "ownership_unverified",
                    "Sandbox ownership could not be verified; refusing deletion.",
                    403,
                )
        with control.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
            verify_sandbox_service(connection, self.settings)
            exists = connection.execute(
                text("SELECT EXISTS(SELECT 1 FROM pg_database WHERE datname=:database)"),
                {"database": database},
            ).scalar_one()
            if exists:
                target = self._engine(database)
                try:
                    with target.connect() as target_connection:
                        identity = target_connection.execute(
                            text(
                                "SELECT sandbox_id,token FROM qf_internal.identity "
                                "WHERE singleton=true"
                            )
                        ).one_or_none()
                        if (
                            identity is None
                            or str(identity[0]) != sandbox_id
                            or not secrets.compare_digest(
                                identity[1], self.settings.instance_token.get_secret_value()
                            )
                        ):
                            raise SandboxError(
                                "ownership_unverified",
                                "Sandbox database identity failed verification; refusing deletion.",
                                403,
                            )
                finally:
                    target.dispose()
                connection.execute(
                    text(
                        "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                        "WHERE datname=:database AND pid<>pg_backend_pid()"
                    ),
                    {"database": database},
                )
                self._execute(
                    connection,
                    sql.SQL("DROP DATABASE {}").format(sql.Identifier(database)),
                )
        with control.begin() as connection:
            verify_sandbox_service(connection, self.settings)
            connection.execute(
                text(
                    "UPDATE qf_control.sandboxes SET state='deleted' "
                    "WHERE sandbox_id=CAST(:id AS uuid) AND database_name=:database "
                    "AND token_hash=:hash"
                ),
                {"id": sandbox_id, "database": database, "hash": _token_hash(self.settings)},
            )

    def delete(self, sandbox_id: str) -> dict:
        self._acquire_operation()
        if not self.lifecycle.acquire(blocking=False):
            self.operations.release()
            raise SandboxError(
                "lifecycle_busy", "A sandbox lifecycle operation is already in progress.", 429
            )
        control = None
        try:
            control = self._engine()
            with control.connect() as connection:
                verify_sandbox_service(connection, self.settings)
                row = self._ledger(connection)
            if row is not None and str(row[0]) == sandbox_id and row[4] == "deleted":
                return self._status()
            if row is None or str(row[0]) != sandbox_id:
                raise SandboxError(
                    "ownership_unverified",
                    "The requested sandbox is not the active owned sandbox.",
                    404,
                )
            with control.begin() as connection:
                verify_sandbox_service(connection, self.settings)
                connection.execute(
                    text(
                        "UPDATE qf_control.sandboxes SET state='deleting',error=NULL "
                        "WHERE sandbox_id=CAST(:id AS uuid) AND token_hash=:hash"
                    ),
                    {"id": sandbox_id, "hash": _token_hash(self.settings)},
                )
            try:
                self._drop_owned(control, sandbox_id, row[1])
            except Exception:
                try:
                    with control.begin() as connection:
                        verify_sandbox_service(connection, self.settings)
                        connection.execute(
                            text(
                                "UPDATE qf_control.sandboxes SET state='failed', "
                                "error='Deletion could not be confirmed; ownership was retained.' "
                                "WHERE sandbox_id=CAST(:id AS uuid) AND token_hash=:hash"
                            ),
                            {"id": sandbox_id, "hash": _token_hash(self.settings)},
                        )
                except SQLAlchemyError:
                    pass
                raise
            return self._status()
        finally:
            try:
                if control is not None:
                    control.dispose()
            finally:
                self.lifecycle.release()
                self.operations.release()
