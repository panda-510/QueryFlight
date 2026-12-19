"""Bind an eligible SELECT and its candidate keys to one verified dataset."""

from typing import Annotated
from uuid import UUID

from psycopg import sql
from pydantic import BaseModel, ConfigDict, Field
from sqlglot import exp

from app.analysis.parser import parse_sql
from app.generation import relation
from app.plans.eligibility import eligible_sql
from app.plans.models import PlanFailure, PlanLimits
from app.sandbox import SandboxError

Name = Annotated[str, Field(pattern=r"^[a-z_][a-z0-9_]{0,62}$")]


class Selection(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sandbox_id: UUID
    dataset_id: UUID
    sql: str = Field(min_length=1, max_length=8000)


class Run(Selection):
    table: Name
    columns: list[Name] = Field(min_length=1, max_length=3)


class Candidate(BaseModel):
    schema_name: str
    table: str
    columns: list[str]
    definition: str
    predicates: list[str]
    overlap: list[str]
    reason: str = "Test leading equality or join keys, then range or ordering keys where available."
    limitation: str = (
        "B-tree only. Selectivity, sort direction and write costs can change the outcome."
    )


def ddl(table, columns, name):
    return sql.SQL("CREATE INDEX {} ON {} USING btree ({})").format(
        sql.Identifier(name), relation(table), sql.SQL(", ").join(map(sql.Identifier, columns))
    )


def analyze(body, tables):
    try:
        query = eligible_sql(
            body.sql,
            PlanLimits(),
            permitted_schemas={t.schema_name for t in tables},
            managed_tables=None,
        )
    except PlanFailure as error:
        raise SandboxError(
            "unsafe_query",
            "Only a single eligible sandbox SELECT with bounded literals is allowed.",
        ) from error
    tree = parse_sql(body.sql)
    by = {t.name: t for t in tables}
    refs = list(tree.find_all(exp.Table))
    aliases = {r.alias_or_name: r.name for r in refs}
    if (
        len(aliases) != len(refs)
        or any(n not in by for n in aliases.values())
        or any(a.args.get("columns") for a in tree.find_all(exp.TableAlias))
    ):
        raise SandboxError(
            "unsupported_query", "Use verified tables and distinct aliases without column renaming."
        )
    owners = {}
    for col in tree.find_all(exp.Column):
        if col.is_star:
            continue
        matches = [
            n
            for a, n in aliases.items()
            if (not col.table or col.table == a) and col.name in {c.name for c in by[n].columns}
        ]
        if len(matches) != 1:
            raise SandboxError("unsupported_query", "Use unambiguous sandbox columns.")
        owners[id(col)] = matches[0]
    patterns = {n: {} for n in sorted(set(aliases.values()))}

    def record(col, rank, description):
        if id(col) in owners:
            keys = patterns[owners[id(col)]]
            if col.name not in keys or keys[col.name][0] > rank:
                keys[col.name] = (rank, f"{col.name} · {description}")

    for node in tree.walk():
        if not node.find_ancestor(exp.Where, exp.Join) or node.find_ancestor(exp.Not, exp.Or):
            continue
        if isinstance(node, exp.EQ):
            for left, right in [(node.this, node.expression), (node.expression, node.this)]:
                if isinstance(right, exp.Literal):
                    record(left, 0, "equality filter")
                elif isinstance(right, exp.Column) and right.table != getattr(left, "table", None):
                    record(left, 1, "join equality")
        elif isinstance(node, (exp.GT, exp.GTE, exp.LT, exp.LTE, exp.Between)):
            record(node.this, 2, "range filter")
    for item in tree.find_all(exp.Ordered):
        record(item.this, 3, "ORDER BY")
    suggestions = []
    for name, keys in patterns.items():
        t = by[name]
        existing = [*t.indexes, *(k for k in t.constraints if k.kind in ("p", "u"))]
        ordered = sorted(keys, key=lambda k: keys[k][0])
        if isinstance(body, Run):
            if (
                name != body.table
                or len(set(body.columns)) != len(body.columns)
                or not set(body.columns) <= keys.keys()
            ):
                continue
            options = [body.columns]
        else:
            options = [ordered[:3], ordered[:1]] if len(ordered) > 1 else [ordered]
        for cols in options:
            if not cols:
                continue
            if any(i.columns[: len(cols)] == cols for i in existing):
                if isinstance(body, Run):
                    raise SandboxError(
                        "equivalent_index", "Existing index already covers this leading key."
                    )
                continue
            suggestions.append(
                Candidate(
                    schema_name=t.schema_name,
                    table=name,
                    columns=cols,
                    predicates=[keys[k][1] for k in cols],
                    overlap=[i.name for i in existing if set(cols).intersection(i.columns)],
                    definition=ddl(t, cols, "qf_candidate").as_string(),
                )
            )
    if isinstance(body, Run) and not suggestions:
        raise SandboxError(
            "invalid_candidate",
            "Choose distinct predicate, join or order keys on one referenced table.",
        )
    return query, suggestions[:4]
