"""Stable, bounded external PostgreSQL metadata response contracts."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class SchemaItem(BaseModel):
    name: str
    table_count: int


class TableItem(BaseModel):
    model_config = ConfigDict(populate_by_name=True, serialize_by_alias=True)
    schema_name: str = Field(alias="schema")
    name: str
    relation_type: Literal["table", "partitioned table", "view", "materialized view"]
    estimated_rows: int | None
    column_count: int


class ColumnItem(BaseModel):
    name: str
    data_type: str
    nullable: bool
    has_default: bool
    primary_key: bool
    foreign_key: bool


class ConstraintItem(BaseModel):
    name: str
    kind: Literal["primary key", "foreign key", "unique"]
    columns: list[str]
    referenced_schema: str | None
    referenced_table: str | None
    referenced_columns: list[str]


class IndexItem(BaseModel):
    name: str
    access_method: str
    columns: list[str]
    unique: bool
    primary: bool
    valid: bool
    partial: bool


class TableDetails(BaseModel):
    model_config = ConfigDict(populate_by_name=True, serialize_by_alias=True)
    schema_name: str = Field(alias="schema")
    name: str
    relation_type: Literal["table", "partitioned table", "view", "materialized view"]
    estimated_rows: int | None
    size_bytes: int
    columns: list[ColumnItem]
    constraints: list[ConstraintItem]
    indexes: list[IndexItem]
    metadata_limited: bool


class SchemaObservation(BaseModel):
    code: str
    title: str
    detail: str
    confidence: Literal["low", "medium"]
    evidence: list[str]


class SchemaAnalysisResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    profile: str
    database: str
    postgres_version: str
    generation: int
    analysis: dict
    observations: list[SchemaObservation]
    limitations: list[str]
