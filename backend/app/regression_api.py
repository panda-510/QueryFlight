"""Local-only file interchange. Baselines belong to the client, not a shared server slot."""

from uuid import UUID

from fastapi import APIRouter, HTTPException, Request

from app import regression as g
from app.benchmarks import LocalRoute
from app.explorer import get_trace
from app.http_target import Invalid


class RegressionRoute(LocalRoute):
    max_bytes = g.MAX_FILE


router = APIRouter(prefix="/api/regressions", route_class=RegressionRoute)


@router.get("/capabilities")
async def capabilities(request: Request):
    job = request.app.state.benchmarks.job
    return dict(
        metrics=g.METRICS,
        max_bytes=g.MAX_FILE,
        latest=job.id if job and job.state == "completed" else None,
    )


@router.get("/reports/{key}")
@router.get("/reports/{key}/export")
async def report(key: UUID, request: Request):
    item = getattr(request.app.state, "gate_report", None)
    if not item or item["id"] != str(key):
        raise HTTPException(404, "Only the latest report is retained.")
    return item


@router.post("/{operation}")
async def manage(operation: str, request: Request):
    try:
        body = g.decode(await request.body())
        g.require(isinstance(body, dict))
        if operation in ("import", "validate", "export"):
            return g.Snapshot.model_validate(body)
        if operation == "budget":
            return g.Budget.model_validate(body)
        if operation == "create":
            ctx = g.Context.model_validate(body["context"])
            if set(body) == {"context", "trace"}:
                return g.from_trace(get_trace(request, UUID(body["trace"])), ctx)
            if set(body) == {"context", "job"}:
                return g.from_result(request.app.state.benchmarks.get(body["job"]).snapshot(), ctx)
            g.require(set(body) == {"context", "result"})
            return g.from_result(body["result"], ctx)
        if operation in ("preview", "evaluate"):
            base = g.Snapshot.model_validate(body["baseline"])
            current = g.Snapshot.model_validate(body["current"])
            if operation == "preview":
                return g.compatibility(base, current)
            result = g.evaluate(base, current, g.Budget.model_validate(body["budget"]))
            request.app.state.gate_report = result
            return result
        raise HTTPException(404, "Unknown action.")
    except (ValueError, TypeError, KeyError, AttributeError, ArithmeticError, RecursionError):
        raise Invalid(
            "Check versions, public labels, completed measurements, units and thresholds."
        ) from None
