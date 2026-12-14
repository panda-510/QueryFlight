from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.instrumentation.models import SourceLocation


class DetectionConfig(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    repeat_min: int = Field(default=3, ge=2, le=100)
    nplus_min: int = Field(default=3, ge=3, le=100)
    slow_ms: float = Field(default=100, gt=0, le=60_000, allow_inf_nan=False)
    cumulative_ms: float = Field(default=50, gt=0, le=600_000, allow_inf_nan=False)
    max_findings: int = Field(default=20, ge=1, le=100)

    @model_validator(mode="after")
    def consistent_counts(self):
        if self.nplus_min < self.repeat_min:
            raise ValueError("nplus_min must be at least repeat_min")
        return self


class QueryGroup(BaseModel):
    group_id: str
    fingerprint: str | None
    fingerprint_version: str | None
    representative_order: int | None
    execution_count: int
    successful_count: int
    failed_count: int
    cumulative_ms: float
    minimum_ms: float
    maximum_ms: float
    mean_ms: float
    sql_duration_share: float | None
    first_order: int
    last_order: int
    event_orders: list[int]
    sources: list[SourceLocation]
    suppression_reason: str | None = None


class RuntimeFinding(BaseModel):
    finding_id: str
    rule_id: str
    rule_version: str
    category: Literal[
        "potential_nplus1", "repeated_query", "slow_execution", "high_cumulative_cost"
    ]
    title: str
    description: str
    severity: Literal["low", "medium", "high"]
    confidence: Literal["low", "medium", "high"]
    trace_id: str
    group_id: str
    fingerprint: str | None
    fingerprint_version: str | None
    event_orders: list[int]
    signals: list[str]
    observed: dict[str, float | int]
    thresholds: dict[str, float | int]
    evidence: list[str]
    limitations: list[str]
    recommendation: str


class RuntimeAnalysis(BaseModel):
    engine_version: str
    trace_id: str
    status: Literal["complete", "partial", "unavailable"]
    thresholds: DetectionConfig
    groups: list[QueryGroup] = Field(default_factory=list)
    findings: list[RuntimeFinding] = Field(default_factory=list)
    finding_count: int = 0
    omitted_findings: int = 0
    analyzed_events: int = 0
    ungrouped_events: int = 0
    incomplete_reasons: list[str] = Field(default_factory=list)
