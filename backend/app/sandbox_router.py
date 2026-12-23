"""Schema-only sandbox API. Source reads and sandbox writes use separate engines."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Query, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text
from starlette.concurrency import run_in_threadpool

from app.database_integration import ProfileError
from app.generation import Config
from app.sandbox import (
    SandboxError,
    SandboxManager,
    SandboxRequest,
    extract_schema,
)

router = APIRouter(prefix="/api/sandbox", tags=["Isolated sandbox"])


def _manager(request: Request) -> SandboxManager:
    return request.app.state.sandbox_manager


def _error(error: SandboxError | ProfileError) -> JSONResponse:
    return JSONResponse(
        status_code=error.status,
        content={"code": error.code, "message": error.message},
        headers={"Cache-Control": "no-store"},
    )


def _source(request: Request, body: SandboxRequest):
    if body.source == "managed_demo":
        if body.schema_name != "public":
            raise SandboxError(
                "schema_restricted", "The managed demo exposes only its public schema.", 403
            )
        return request.app.state.demo_engine, None
    manager = request.app.state.database_profile_manager
    snapshot = manager.snapshot()
    if (
        snapshot.profile._pin or body.generation is not None
    ) and body.generation != snapshot.generation:
        raise SandboxError("stale_source", "Active source changed. Reload the lab.", 409)
    if body.schema_name not in snapshot.profile.permitted_schemas:
        raise SandboxError(
            "schema_restricted", "The schema is outside the configured source allowlist.", 403
        )
    return snapshot.engine, (manager, snapshot.generation)


def _extract(request: Request, body: SandboxRequest):
    source_engine, generation = _source(request, body)
    with source_engine.connect() as connection, connection.begin():
        connection.exec_driver_sql("SET TRANSACTION READ ONLY")
        extracted = extract_schema(
            connection,
            body.schema_name,
            body.tables,
            body.source,
            _manager(request).settings,
        )
    if generation is not None and not generation[0].is_current(generation[1]):
        raise SandboxError(
            "stale_source", "The source profile changed during schema inspection; retry.", 409
        )
    return extracted


def _table_listing(request: Request, source: str, schema: str):
    if source == "managed_demo":
        if schema != "public":
            raise SandboxError(
                "schema_restricted", "The managed demo exposes only its public schema.", 403
            )
        engine = request.app.state.demo_engine
        generation = None
    else:
        profile_manager = request.app.state.database_profile_manager
        snapshot = profile_manager.snapshot()
        if schema not in snapshot.profile.permitted_schemas:
            raise SandboxError(
                "schema_restricted", "The schema is outside the configured source allowlist.", 403
            )
        engine = snapshot.engine
        generation = (profile_manager, snapshot.generation)
    with engine.connect() as connection, connection.begin():
        connection.exec_driver_sql("SET TRANSACTION READ ONLY")
        rows = connection.execute(
            text(
                "SELECT c.relname,c.relkind,c.reltuples::bigint FROM pg_class c "
                "JOIN pg_namespace n ON n.oid=c.relnamespace "
                "WHERE n.nspname=:schema AND c.relkind IN ('r','p','v','m','f') "
                "ORDER BY c.relname LIMIT 101"
            ),
            {"schema": schema},
        ).all()
    if generation and not generation[0].is_current(generation[1]):
        raise SandboxError(
            "stale_source", "The source profile changed; reload table metadata.", 409
        )
    kind = {
        "r": "table",
        "p": "partitioned table",
        "v": "view",
        "m": "materialized view",
        "f": "foreign table",
    }
    return {
        "source": source,
        "schema": schema,
        "items": [
            {
                "name": row[0],
                "relation_type": kind[row[1]],
                "selectable": row[1] == "r",
                "estimated_rows": max(0, row[2]) if row[2] >= 0 else None,
            }
            for row in rows[:100]
        ],
        "truncated": len(rows) > 100,
    }


@router.get("/status")
async def status(request: Request):
    try:
        return await run_in_threadpool(_manager(request).status)
    except SandboxError as error:
        return _error(error)


@router.get("/sources")
def sources(request: Request):
    external = request.app.state.database_profile_manager.status()
    items = [
        {"id": "managed_demo", "name": "Managed synthetic demo", "schema": "public", "ready": True}
    ]
    if external["configured"]:
        items.append(
            {
                "id": "external",
                "name": external["profile"],
                "generation": external["generation"],
                "schema": external["schemas"],
                "ready": external["connected"],
                "message": None
                if external["connected"]
                else "Connect in Database Explorer before selecting source metadata.",
            }
        )
    return {"items": items}


@router.get("/tables")
async def tables(
    request: Request,
    source: str = Query(pattern="^(managed_demo|external)$"),
    schema: str = Query(min_length=1, max_length=63, pattern=r"^[a-z_][a-z0-9_]*$"),
):
    try:
        return await run_in_threadpool(_table_listing, request, source, schema)
    except (SandboxError, ProfileError) as error:
        return _error(error)


@router.post("/preview")
async def preview(request: Request, body: SandboxRequest):
    try:
        extracted = await run_in_threadpool(_extract, request, body)
        return extracted.report.model_dump(mode="json", by_alias=True)
    except (SandboxError, ProfileError) as error:
        return _error(error)


@router.post("")
async def create(request: Request, body: SandboxRequest):
    try:
        async with request.app.state.setup.lock:
            extracted = await run_in_threadpool(_extract, request, body)
            result = await run_in_threadpool(_manager(request).create, extracted)
        return result
    except (SandboxError, ProfileError) as error:
        return _error(error)


@router.get("/{sandbox_id}")
async def inspect(request: Request, sandbox_id: UUID):
    try:
        return await run_in_threadpool(_manager(request).inspect, str(sandbox_id))
    except SandboxError as error:
        return _error(error)


@router.delete("/{sandbox_id}")
async def delete(request: Request, sandbox_id: UUID):
    try:
        return await run_in_threadpool(_manager(request).delete, str(sandbox_id))
    except SandboxError as error:
        return _error(error)


def dataset_call(fn, *args, **kwargs):
    try:
        return JSONResponse(fn(*args, **kwargs), headers={"Cache-Control": "no-store"})
    except SandboxError as exc:
        return _error(exc)
    except Exception:
        return _error(
            SandboxError(
                "unavailable",
                "Cannot verify dataset. Check service or recreate a legacy sandbox.",
                503,
            )
        )


@router.get("/{sid}/dataset")
def dataset(request: Request, sid: UUID):
    if request.app.state.simulations.active_id(str(sid)):
        return _error(SandboxError("simulation_active", "Simulation active. Check Scale Lab.", 409))
    return dataset_call(request.app.state.jobs.status, str(sid))


@router.post("/{sid}/dataset/preview")
def preview_data(request: Request, sid: UUID, body: Config):
    return dataset_call(request.app.state.jobs.action, str(sid), body)


@router.post("/{sid}/dataset/start")
def start_data(request: Request, sid: UUID, body: Config):
    return dataset_call(request.app.state.jobs.action, str(sid), body, start=True)


@router.post("/{sid}/dataset/{job}/cancel")
def cancel_data(request: Request, sid: UUID, job: UUID):
    return dataset_call(request.app.state.jobs.cancel, str(sid), str(job))


@router.delete("/{sid}/dataset/{job}")
def clear_data(request: Request, sid: UUID, job: UUID, confirm: bool = False):
    if not confirm:
        return _error(SandboxError("confirmation", "Confirm dataset clearing."))
    return dataset_call(request.app.state.jobs.action, str(sid), clear=str(job))
