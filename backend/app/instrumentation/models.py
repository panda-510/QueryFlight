from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


class RequestStart(BaseModel):
    model_config = ConfigDict(frozen=True)
    trace_id: str
    method: str
    started_at: datetime


class SourceLocation(BaseModel):
    model_config = ConfigDict(frozen=True)
    file: str
    line: int
    function: str


class SQLTrace(BaseModel):
    model_config = ConfigDict(frozen=True)
    trace_id: str
    order: int
    duration_ms: float
    success: bool
    statement: str | None = None
    fingerprint: str | None = None
    fingerprint_version: str | None = None
    source: SourceLocation | None = None


class RequestTrace(RequestStart):
    route: str
    status_code: int | None
    duration_ms: float
    outcome: Literal["completed", "failed"]
    queries: tuple[SQLTrace, ...]
    dropped_queries: int
