"""Read-only projections over immutable, bounded local collector snapshots."""

from datetime import datetime
from math import fsum
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel

from app.instrumentation.models import RequestTrace, SQLTrace
from app.runtime_analysis import RuntimeAnalysis, analyze

router = APIRouter(prefix="/api/traces", tags=["Request Explorer"])
Method = Literal[
    "GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS", "CONNECT", "TRACE", "OTHER"
]


class TraceSummary(BaseModel):
    trace_id: str
    method: str
    route: str
    started_at: datetime
    status_code: int | None
    duration_ms: float
    outcome: Literal["completed", "failed"]
    query_count: int
    sql_duration_ms: float
    dropped_queries: int


class TraceDetail(TraceSummary):
    queries: tuple[SQLTrace, ...]
    analysis: RuntimeAnalysis


class TracePage(BaseModel):
    items: list[TraceSummary]
    total: int
    retained_count: int
    successful_count: int
    failed_count: int
    capacity: int
    max_page_size: int
    limit: int
    offset: int


def summarize(trace: RequestTrace) -> TraceSummary:
    return TraceSummary(
        **trace.model_dump(exclude={"queries"}),
        query_count=len(trace.queries),
        sql_duration_ms=fsum(query.duration_ms for query in trace.queries),
    )


@router.get("", response_model=TracePage)
def list_traces(
    request: Request,
    limit: Annotated[int | None, Query(ge=1, le=100)] = None,
    offset: Annotated[int, Query(ge=0, le=1000)] = 0,
    endpoint: Annotated[str, Query(max_length=256)] = "",
    method: Method | None = None,
    status: Annotated[str | None, Query(pattern=r"^(unknown|[1-5][0-9]{2})$")] = None,
):
    config = request.app.state.explorer_settings
    size = limit if limit is not None else min(25, config.trace_page_limit)
    if size > config.trace_page_limit:
        raise HTTPException(422, "Requested page size exceeds the configured limit")
    # snapshot() only copies references under the lock; projection and sorting happen outside it.
    snapshot = request.app.state.trace_collector.snapshot()
    successful = sum(
        t.outcome == "completed" and t.status_code is not None and 200 <= t.status_code < 400
        for t in snapshot
    )
    matching = [
        t
        for t in snapshot
        if endpoint.casefold() in t.route.casefold()
        and (method is None or t.method == method)
        and (
            status is None or ("unknown" if t.status_code is None else str(t.status_code)) == status
        )
    ]
    matching.sort(key=lambda t: (t.started_at, t.trace_id), reverse=True)
    return TracePage(
        items=[summarize(t) for t in matching[offset : offset + size]],
        total=len(matching),
        retained_count=len(snapshot),
        successful_count=successful,
        failed_count=len(snapshot) - successful,
        capacity=config.trace_capacity,
        max_page_size=config.trace_page_limit,
        limit=size,
        offset=offset,
    )


@router.get("/{trace_id}", response_model=TraceDetail)
def get_trace(request: Request, trace_id: UUID):
    trace = next(
        (
            t
            for t in request.app.state.trace_collector.snapshot()
            if t.trace_id.replace("-", "") == trace_id.hex
        ),
        None,
    )
    if trace is None:
        raise HTTPException(
            404, "Trace not retained: it may have been evicted or the server restarted"
        )
    return TraceDetail(
        **summarize(trace).model_dump(),
        queries=trace.queries,
        analysis=analyze(trace, request.app.state.explorer_settings.runtime_analysis),
    )
