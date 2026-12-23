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
                code="invalid_request", message="Provide one bounded managed-demo SQL statement."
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
                                    "SELECT c.relkind, c.relrowsecurity, c.relforcerowsecurity "
                                    "FROM pg_class c "
                                    "JOIN pg_namespace n ON n.oid=c.relnamespace "
                                    "WHERE n.nspname=:schema AND c.relname=:table"
                                ),
                                {"schema": table.db, "table": table.name},
                            ).one_or_none()
                            if result is None or result[0] not in {"r", "p"}:
                                raise PlanFailure(
                                    "unsupported_object",
                                    "Estimated plans support eligible base tables only; "
                                    "views and other objects are unavailable.",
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
            message = (
                "Planning timed out; use a simpler query."
                if getattr(error.orig, "sqlstate", None) in {"57014", "55P03"}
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
                    message="Managed demo database is unavailable. Retry shortly.",
                ).model_dump(),
                headers={"Cache-Control": "no-store"},
            )
    finally:
        slots.release()
