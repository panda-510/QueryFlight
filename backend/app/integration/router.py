"""Bounded API for one operator-configured, read-only PostgreSQL profile."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.exc import SQLAlchemyError
from starlette.concurrency import run_in_threadpool

from app.analysis.models import AnalysisRequest
from app.analysis.parser import AnalysisFailure, parse_sql
from app.analysis.worker import run_analysis
from app.database_integration import (
    DatabaseProfileManager,
    ProfileError,
    list_schemas,
    list_tables,
    table_details,
)
from app.integration.analysis import observe_schema
from app.integration.models import SchemaAnalysisResponse

router = APIRouter(prefix="/api/database", tags=["Database-only integration"])


class ConnectRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    profile: str = Field(min_length=1, max_length=80)


class Failure(BaseModel):
    code: str
    message: str


def manager(request: Request) -> DatabaseProfileManager:
    return request.app.state.database_profile_manager


def error_response(error: ProfileError) -> JSONResponse:
    return JSONResponse(
        status_code=error.status,
        content=Failure(code=error.code, message=error.message).model_dump(),
        headers={"Cache-Control": "no-store"},
    )


@router.get("/profiles")
def profiles(request: Request) -> dict[str, Any]:
    external = manager(request).status()
    items = [
        {
            "id": "managed_demo",
            "name": "Managed synthetic demo",
            "kind": "managed demo",
            "configured": True,
            "connected": True,
            "read_only": False,
            "database": request.app.state.explorer_settings.postgres_db,
            "postgres_version": None,
        }
    ]
    if external["configured"]:
        items.append(
            {
                "id": "external",
                "name": external["profile"],
                "kind": external["environment"],
                "configured": True,
                "connected": external["connected"],
                "read_only": external["read_only"],
                "database": external["database"],
                "postgres_version": external["postgres_version"],
            }
        )
    return {"items": items, "external_configured": external["configured"]}


@router.get("/status")
def status(request: Request) -> dict[str, Any]:
    return manager(request).status()


@router.post("/connection/verify")
async def verify(request: Request):
    instance = manager(request)
    try:
        return await run_in_threadpool(instance.verify)
    except ProfileError as error:
        return error_response(error)


@router.post("/connection")
async def connect(request: Request, body: ConnectRequest):
    instance = manager(request)
    if body.profile != instance.profile.name:
        return error_response(
            ProfileError("profile_unavailable", "Select the configured development profile.", 404)
        )
    try:
        return await run_in_threadpool(instance.activate)
    except ProfileError as error:
        return error_response(error)


@router.delete("/connection")
def disconnect(request: Request) -> dict[str, Any]:
    return manager(request).disconnect()


async def read_profile(request: Request, operation):
    instance = manager(request)
    try:
        snapshot = instance.snapshot()
    except ProfileError as error:
        return error_response(error)
    if not instance.operations.acquire(blocking=False):
        return error_response(
            ProfileError("busy", "Database metadata capacity is busy; retry shortly.", 429)
        )

    def read() -> dict[str, Any]:
        if not instance.is_current(snapshot.generation):
            raise ProfileError(
                "stale_profile", "The active database changed; refresh the explorer.", 409
            )
        with snapshot.engine.connect() as connection, connection.begin():
            connection.exec_driver_sql("SET TRANSACTION READ ONLY")
            result = operation(connection, snapshot)
        if not instance.is_current(snapshot.generation):
            raise ProfileError(
                "stale_profile", "The active database changed; refresh the explorer.", 409
            )
        return {
            "profile": snapshot.profile.name,
            "database": snapshot.profile.database,
            "postgres_version": snapshot.postgres_version,
            "generation": snapshot.generation,
            **result,
        }

    try:
        try:
            return await run_in_threadpool(read)
        except ProfileError as error:
            return error_response(error)
        except SQLAlchemyError:
            return error_response(
                ProfileError(
                    "metadata_failed", "Read-only metadata lookup failed or timed out.", 503
                )
            )
    finally:
        instance.operations.release()


@router.get("/schemas")
async def schemas(request: Request):
    return await read_profile(
        request,
        lambda connection, snapshot: {
            "items": list_schemas(connection, snapshot.profile.permitted_schemas)
        },
    )


@router.get("/tables")
async def tables(
    request: Request,
    schema: str = Query(min_length=1, max_length=63),
    limit: int = Query(default=25, ge=1, le=50),
    offset: int = Query(default=0, ge=0, le=10000),
):
    def query(connection, snapshot):
        if schema not in snapshot.profile.permitted_schemas:
            raise ProfileError(
                "schema_restricted", "The schema is not in the configured allowlist.", 403
            )
        return list_tables(connection, schema, limit, offset)

    return await read_profile(request, query)


@router.get("/tables/{schema}/{table}")
async def table(request: Request, schema: str, table: str):
    def query(connection, snapshot):
        if schema not in snapshot.profile.permitted_schemas:
            raise ProfileError(
                "schema_restricted", "The schema is not in the configured allowlist.", 403
            )
        if len(table) > 63:
            raise ProfileError(
                "identifier_limit", "Table identifiers are limited to 63 characters.", 422
            )
        return {
            "table": table_details(connection, schema, table, snapshot.profile.permitted_schemas)
        }

    return await read_profile(request, query)


@router.post("/analyze", response_model=SchemaAnalysisResponse)
async def analyze_with_schema(request: Request, body: AnalysisRequest):
    try:
        static = await run_in_threadpool(run_analysis, body.sql)
        tree = await run_in_threadpool(parse_sql, body.sql)
    except AnalysisFailure as error:
        status = {"timeout": 504, "busy": 503, "input_limit": 413}.get(error.code, 422)
        return JSONResponse(
            status_code=status,
            content={"code": error.code, "message": error.message},
            headers={"Cache-Control": "no-store"},
        )

    def query(connection, snapshot):
        return {
            "analysis": static,
            "observations": observe_schema(connection, snapshot.profile, body.sql, tree),
            "limitations": [
                "Static SQL rules remain parser-only; schema observations read PostgreSQL "
                "catalogs and never query application rows.",
                "Schema observations are conservative and are not proof of runtime "
                "behavior or index selection.",
                "CTEs, subqueries, ambiguous references and unsupported object types may "
                "produce insufficient-context results.",
            ],
        }

    return await read_profile(request, query)
