"""Explicit managed-demo EXPLAIN endpoint; never invoked by trace retrieval."""

import json

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, SQLAlchemyError
from starlette.concurrency import run_in_threadpool

from app.plans.eligibility import eligible_sql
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
        query = eligible_sql(data.sql, limits)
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
    if request.app.state.plan_engine is None:
        return JSONResponse(
            status_code=503,
            content=PlanError(
                code="planning_unconfigured",
                message="Managed estimated planning is not configured for this deployment.",
            ).model_dump(),
            headers={"Cache-Control": "no-store"},
        )
    slots = request.app.state.plan_slots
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
            with request.app.state.plan_engine.connect() as connection:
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
                    return parse_plan(encoded, version, limits).model_dump(mode="json")

        try:
            result = await run_in_threadpool(acquire)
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
                else "Managed demo database rejected the query or is unavailable. "
                "Check table and column names."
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
