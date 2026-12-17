from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class PlanLimits(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    sql_bytes: int = Field(default=8000, ge=512, le=16000)
    statement_ms: int = Field(default=2000, ge=100, le=5000)
    lock_ms: int = Field(default=250, ge=50, le=1000)
    concurrency: int = Field(default=2, ge=1, le=4)
    response_bytes: int = Field(default=262144, ge=16384, le=1048576)
    max_nodes: int = Field(default=128, ge=1, le=256)
    max_depth: int = Field(default=16, ge=1, le=24)
    max_findings: int = Field(default=20, ge=1, le=50)


class PlanRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    sql: str = Field(min_length=1, max_length=16000)
    database: Literal["managed_demo", "external"] = "managed_demo"


class PlanError(BaseModel):
    code: str
    message: str


class PlanFailure(Exception):
    def __init__(self, code: str, message: str, status: int = 422):
        super().__init__(message)
        self.code, self.message, self.status = code, message, status


class PlanNode(BaseModel):
    node_id: str
    node_type: str
    parent_relationship: str | None = None
    relation: str | None = None
    schema_name: str | None = None
    alias: str | None = None
    index_name: str | None = None
    join_type: str | None = None
    strategy: str | None = None
    startup_cost: float | None = None
    total_cost: float | None = None
    estimated_rows: float | None = None
    estimated_width: int | None = None
    parallel_aware: bool | None = None
    workers_planned: int | None = None
    conditions: dict[str, str] = Field(default_factory=dict)
    sort_keys: list[str] = Field(default_factory=list)
    group_keys: list[str] = Field(default_factory=list)
    children: list["PlanNode"] = Field(default_factory=list)


class PlanFinding(BaseModel):
    finding_id: str
    rule_id: str
    rule_version: str
    node_ids: list[str]
    category: str
    title: str
    description: str
    severity: Literal["info", "low", "medium"]
    confidence: Literal["low", "medium", "high"]
    estimated_metrics: dict[str, float]
    evidence: list[str]
    missing_evidence: list[str]
    recommendation: str


class PlanResponse(BaseModel):
    plan_type: Literal["estimated"] = "estimated"
    database: Literal["managed_demo", "external"] = "managed_demo"
    profile_name: str | None = None
    postgres_version: str
    rule_version: str
    node_count: int
    root_startup_cost: float | None
    root_total_cost: float | None
    root_estimated_rows: float | None
    root: PlanNode
    findings: list[PlanFinding]
    omitted_findings: int
    warnings: list[str]
    limits: PlanLimits
