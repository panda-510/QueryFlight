from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, JsonValue


class AnalysisRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    sql: str = Field(min_length=1, max_length=32000)


class Location(BaseModel):
    line: int
    column: int
    start: int
    end: int


class Finding(BaseModel):
    rule_id: str
    title: str
    severity: Literal["high", "medium", "low", "info"]
    category: Literal["safety", "projection", "join", "filter", "aggregation", "pagination"]
    explanation: str
    evidence: str
    sql_fragment: str
    location: Location | None = None
    recommendation: str
    certainty: Literal["structural", "potential"]
    verification_status: Literal["not_runtime_verified"] = "not_runtime_verified"


class TableReference(BaseModel):
    name: str
    alias: str | None
    kind: Literal["relation_reference", "cte_reference"]


class JoinInfo(BaseModel):
    kind: str
    relation: str
    condition: str | None
    using: list[str]
    column_relationships: list[str]


class QueryBlock(BaseModel):
    id: int
    projections: list[str]
    tables: list[TableReference]
    columns: list[str]
    joins: list[JoinInfo]
    where: str | None
    filters: list[str]
    aggregates: list[str]
    windows: list[str]
    group_by: list[str]
    having: str | None
    order_by: list[str]
    limit: str | None
    offset: str | None


class Structure(BaseModel):
    query_type: str
    tables: list[TableReference]
    columns: list[str]
    ctes: list[str]
    subqueries: list[str]
    blocks: list[QueryBlock]
    ast: dict[str, JsonValue]


class AnalysisResponse(BaseModel):
    dialect: Literal["postgres"] = "postgres"
    engine_version: str
    fingerprint_version: str
    fingerprint: str
    normalized_sql: str
    structure: Structure
    findings: list[Finding]
    verification_status: Literal["not_runtime_verified"] = "not_runtime_verified"
    limitations: list[str]


class AnalysisError(BaseModel):
    code: str
    message: str
    location: Location | None = None
