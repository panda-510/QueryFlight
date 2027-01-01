"""Explicit managed-demo EXPLAIN endpoint; never invoked by trace retrieval."""

import json

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, SQLAlchemyError
from sqlglot import exp
from starlette.concurrency import run_in_threadpool

from app.analysis.parser import parse_sql
from app.database_integration import ProfileError
from app.plans.eligibility import TABLES, eligible_sql
from app.plans.models import PlanError, PlanFailure, PlanRequest
from app.plans.parser import parse_plan

router = APIRouter(prefix="/api/plans", tags=["Estimated execution plans"])


def _scan_context(connection, tree, response):
    """Enrich only a simple filtered scan. Gather child rows are per worker."""
    where = tree.args.get("where")
    if (
        not where
        or not isinstance(where.this, exp.EQ)
        or not isinstance(where.this.this, exp.Column)
        or not isinstance(where.this.expression, exp.Placeholder)
        or not all(isinstance(x, exp.Column) for x in tree.expressions)
        or any(tree.args.get(k) for k in ("limit", "offset", "joins", "distinct", "group", "order"))
    ):
        return
    table = tree.find(exp.Table)
    column = where.this.this.name
    root = response["root"]
    scan = root
    if root["node_type"] == "Gather" and len(root["children"]) == 1:
        scan = root["children"][0]
    if (
        scan["node_type"] != "Seq Scan"
        or scan["relation"] != table.name
        or scan["children"]
        or "Filter" not in scan["conditions"]
    ):
        return
    output = root["estimated_rows"]
    if output is None or output <= 0:
        return
    row = connection.execute(
        text(
            "SELECT c.reltuples, EXISTS (SELECT FROM pg_index i WHERE i.indrelid=c.oid "
            "AND (i.indkey[0]=a.attnum OR i.indpred IS NOT NULL OR i.indexprs IS NOT NULL "
            "OR NOT i.indisvalid OR NOT i.indisready)) "
            "FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace "
            "JOIN pg_attribute a ON a.attrelid=c.oid AND a.attnum>0 AND NOT a.attisdropped "
            "WHERE n.nspname=:schema AND c.relname=:table AND a.attname=:column "
            "AND c.relkind='r' AND NOT c.relhassubclass AND NOT c.relispartition"
        ),
        {"schema": table.db, "table": table.name, "column": column},
    ).one_or_none()
    if not row or row[0] <= 0 or output > row[0]:
        return
    total, covered = row
    for finding in response["findings"]:
        if finding["rule_id"] != "QFP001" or scan["node_id"] not in finding["node_ids"]:
            continue
        finding["estimated_metrics"].update(table_rows=total, query_rows=output)
        finding["evidence"].append(
            f"Estimated query output {output:g} of about {total:,.0f} catalog rows "
            f"({output / total:.3%}). Estimates can be stale."
        )
        finding["missing_evidence"] = ["Actual selectivity, page reads and workload frequency."]
        if not covered and total >= 10000 and output <= total * 0.01:
            finding["recommendation"] = (
                f"No leading index key found for {table.db}.{table.name}.{column}. "
                f"Test a B-tree on {table.name} ({column}) in the synthetic sandbox. "
                "Compare plans, timings and index size. Improvement is uncertain."
            )


@router.post(
    "/explain",
    responses={
        413: {"model": PlanError},
        422: {"model": PlanError},
        429: {"model": PlanError},
        503: {"model": PlanError},
        504: {"model": PlanError},
    },
)
async def explain(request: Request):
    limits = request.app.state.explorer_settings.plan_limits
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > limits.sql_bytes * 2 + 512:
            return JSONResponse(
                status_code=413,
                content={
                    "code": "body_limit",
                    "message": "Plan request body exceeds its configured limit.",
                },
                headers={"Cache-Control": "no-store"},
            )
        body.extend(chunk)
    try:
        data = PlanRequest.model_validate_json(body)
        external_manager = request.app.state.database_profile_manager
        external = data.database == "external"
        profile = (
            external_manager.snapshot(request.headers.get("x-profile-generation"))
            if external
            else None
        )
        query = eligible_sql(
            data.sql,
            limits,
            permitted_schemas=set(profile.profile.permitted_schemas) if profile else {"public"},
            managed_tables=None if external else set(TABLES),
        )
    except ProfileError as error:
        return JSONResponse(
            status_code=error.status,
            content=PlanError(code=error.code, message=error.message).model_dump(),
            headers={"Cache-Control": "no-store"},
        )
    except PlanFailure as error:
        return JSONResponse(
            status_code=error.status,
            content=PlanError(code=error.code, message=error.message).model_dump(),
            headers={"Cache-Control": "no-store"},
        )
    except Exception:
        return JSONResponse(
            status_code=422,
            content=PlanError(
                code="invalid_request", message="Provide one bounded SELECT."
            ).model_dump(),
            headers={"Cache-Control": "no-store"},
        )
    engine = profile.engine if external else request.app.state.plan_engine
    if external and not profile.profile.allow_estimated_plans:
        return JSONResponse(
            status_code=422,
            content=PlanError(
                code="planning_not_authorized",
                message=(
                    "Estimated planning is disabled for this profile. Enable it only "
                    "for a trusted development database."
                ),
            ).model_dump(),
            headers={"Cache-Control": "no-store"},
        )
    if engine is None:
        return JSONResponse(
            status_code=503,
            content=PlanError(
                code="planning_unconfigured",
                message="Managed estimated planning is not configured for this deployment.",
            ).model_dump(),
            headers={"Cache-Control": "no-store"},
        )
    slots = external_manager.operations if external else request.app.state.plan_slots
    if not slots.acquire(blocking=False):
        return JSONResponse(
            status_code=429,
            content=PlanError(
                code="busy", message="Plan request capacity is busy. Retry shortly."
            ).model_dump(),
            headers={"Cache-Control": "no-store"},
        )
    try:

        def acquire():
            with engine.connect() as connection:
                with connection.begin():
                    connection.exec_driver_sql("SET TRANSACTION READ ONLY")
                    connection.execute(
                        text("SELECT set_config('statement_timeout', :value, true)"),
                        {"value": f"{limits.statement_ms}ms"},
                    )
                    connection.execute(
                        text("SELECT set_config('lock_timeout', :value, true)"),
                        {"value": f"{limits.lock_ms}ms"},
                    )
                    if external:
                        tree = parse_sql(query.statement)
                        for table in tree.find_all(exp.Table):
                            result = connection.execute(
                                text(
                                    "SELECT c.relkind, c.relrowsecurity, c.relforcerowsecurity, "
                                    "c.relispartition OR EXISTS (SELECT FROM pg_inherits h "
                                    "WHERE h.inhparent=c.oid OR h.inhrelid=c.oid) "
                                    "FROM pg_class c "
                                    "JOIN pg_namespace n ON n.oid=c.relnamespace "
                                    "WHERE n.nspname=:schema AND c.relname=:table"
                                ),
                                {"schema": table.db, "table": table.name},
                            ).one_or_none()
                            if result is None or result[0] != "r" or result[3]:
                                raise PlanFailure(
                                    "unsupported_object",
                                    "Select an ordinary base table without partitioning "
                                    "or inheritance. Views are unsupported.",
                                )
                            if result[1] or result[2]:
                                raise PlanFailure(
                                    "unsupported_object",
                                    "Estimated planning is unavailable for tables with "
                                    "row-level security.",
                                )
                            custom_types = connection.execute(
                                text(
                                    "SELECT EXISTS (SELECT 1 FROM pg_attribute a "
                                    "JOIN pg_type t ON t.oid=a.atttypid "
                                    "JOIN pg_namespace tn ON tn.oid=t.typnamespace "
                                    "WHERE a.attrelid=(SELECT c.oid FROM pg_class c "
                                    "JOIN pg_namespace n ON n.oid=c.relnamespace "
                                    "WHERE n.nspname=:schema AND c.relname=:table) "
                                    "AND a.attnum>0 AND NOT a.attisdropped "
                                    "AND (tn.nspname <> 'pg_catalog' "
                                    "OR t.typtype NOT IN ('b','p')))"
                                ),
                                {"schema": table.db, "table": table.name},
                            ).scalar_one()
                            unsafe_index = connection.execute(
                                text(
                                    "SELECT EXISTS (SELECT 1 FROM pg_index ix "
                                    "JOIN pg_class i ON i.oid=ix.indexrelid "
                                    "JOIN pg_am am ON am.oid=i.relam "
                                    "WHERE ix.indrelid=(SELECT c.oid FROM pg_class c "
                                    "JOIN pg_namespace n ON n.oid=c.relnamespace "
                                    "WHERE n.nspname=:schema AND c.relname=:table) "
                                    "AND (am.amname <> 'btree' OR ix.indpred IS NOT NULL "
                                    "OR NOT ix.indisvalid OR NOT ix.indisready "
                                    "OR ix.indexprs IS NOT NULL OR EXISTS ("
                                    "SELECT 1 FROM unnest(ix.indclass) op(oid) "
                                    "JOIN pg_opclass opc ON opc.oid=op.oid "
                                    "JOIN pg_namespace onsp ON onsp.oid=opc.opcnamespace "
                                    "WHERE onsp.nspname <> 'pg_catalog')))"
                                ),
                                {"schema": table.db, "table": table.name},
                            ).scalar_one()
                            if custom_types or unsafe_index:
                                raise PlanFailure(
                                    "unsupported_object",
                                    "Estimated plans require built-in PostgreSQL column "
                                    "types and ordinary valid btree indexes.",
                                )
                        unsafe_operators = connection.execute(
                            text(
                                "SELECT EXISTS (SELECT 1 FROM pg_operator o "
                                "JOIN pg_namespace n ON n.oid=o.oprnamespace "
                                "WHERE n.nspname=ANY(:schemas) AND o.oprname IN "
                                "('=','<>','!=','<','<=','>','>=')) OR EXISTS ("
                                "SELECT 1 FROM pg_proc p "
                                "JOIN pg_namespace n ON n.oid=p.pronamespace "
                                "WHERE n.nspname=ANY(:schemas) AND lower(p.proname) IN "
                                "('count','sum','avg','min','max'))"
                            ),
                            {"schemas": profile.profile.permitted_schemas},
                        ).scalar_one()
                        if unsafe_operators:
                            raise PlanFailure(
                                "unsupported_object",
                                "Estimated planning is unavailable because the permitted "
                                "schema defines operators or aggregates that could run "
                                "during planning.",
                            )
                    raw = connection.exec_driver_sql(
                        "EXPLAIN (FORMAT JSON, COSTS TRUE, VERBOSE FALSE, SETTINGS FALSE) "
                        + query.statement,
                        query.parameters,
                    ).scalar_one()
                    version = connection.execute(
                        text("SELECT current_setting('server_version')")
                    ).scalar_one()
                    encoded = json.dumps(raw, separators=(",", ":"))
                    if len(encoded.encode()) > limits.response_bytes:
                        raise PlanFailure(
                            "plan_limit", "Estimated plan exceeded the response-size limit.", 413
                        )
                    response = parse_plan(encoded, version, limits).model_dump(mode="json")
                    if external:
                        _scan_context(connection, tree, response)
                        response.update(database="external", profile_name=profile.profile.name)
                    return response

        try:
            result = await run_in_threadpool(acquire)
            if external and not external_manager.is_current(profile.generation):
                return JSONResponse(
                    status_code=409,
                    content=PlanError(
                        code="stale_profile",
                        message="The active database changed; refresh the plan.",
                    ).model_dump(),
                    headers={"Cache-Control": "no-store"},
                )
            return JSONResponse(result, headers={"Cache-Control": "no-store"})
        except PlanFailure as error:
            return JSONResponse(
                status_code=error.status,
                content=PlanError(code=error.code, message=error.message).model_dump(),
                headers={"Cache-Control": "no-store"},
            )
        except DBAPIError as error:
            state = getattr(error.orig, "sqlstate", None)
            if state in {"42601", "42702", "42703", "42803", "42804", "42883", "42P01", "22P02"}:
                return JSONResponse(
                    status_code=422,
                    content=PlanError(
                        code="invalid_query",
                        message="Check PostgreSQL syntax, relation and column names, "
                        "value types and grouping.",
                    ).model_dump(),
                    headers={"Cache-Control": "no-store"},
                )
            message = (
                "Planning timed out; use a simpler query."
                if state in {"57014", "55P03"}
                else (
                    "Configured development database rejected the query or is unavailable. "
                    "Check table and column names."
                    if external
                    else "Managed demo database rejected the query or is unavailable. "
                )
            )
            return JSONResponse(
                status_code=504 if message.startswith("Planning timed out") else 503,
                content=PlanError(
                    code="planning_timeout"
                    if message.startswith("Planning timed out")
                    else "database_error",
                    message=message,
                ).model_dump(),
                headers={"Cache-Control": "no-store"},
            )
        except SQLAlchemyError:
            return JSONResponse(
                status_code=503,
                content=PlanError(
                    code="database_error",
                    message="Selected database is unavailable. Check the connection and retry.",
                ).model_dump(),
                headers={"Cache-Control": "no-store"},
            )
    finally:
        slots.release()
