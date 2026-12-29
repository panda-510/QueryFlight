"""Positive AST allowlist for a fixed managed schema, not a general SQL safety checker."""

import re
from dataclasses import dataclass

from sqlglot import exp

from app.analysis.parser import AnalysisFailure, parse_sql
from app.plans.models import PlanFailure, PlanLimits

TABLES = frozenset({"products", "customers", "orders", "order_items", "plan_products"})
# No calls except these built-in numeric aggregates; no casts, UDFs, subqueries or CTEs.
ALLOWED = frozenset(
    {
        exp.Select,
        exp.From,
        exp.Table,
        exp.TableAlias,
        exp.Column,
        exp.Identifier,
        exp.Star,
        exp.Alias,
        exp.Where,
        exp.EQ,
        exp.NEQ,
        exp.GT,
        exp.GTE,
        exp.LT,
        exp.LTE,
        exp.And,
        exp.Or,
        exp.Not,
        exp.Paren,
        exp.Join,
        exp.Order,
        exp.Ordered,
        exp.Group,
        exp.Limit,
        exp.Offset,
        exp.Literal,
        exp.Boolean,
        exp.Null,
        exp.Is,
        exp.In,
        exp.Between,
        exp.Distinct,
        exp.Count,
        exp.Sum,
        exp.Avg,
        exp.Min,
        exp.Max,
    }
)


@dataclass(frozen=True)
class EligibleSQL:
    statement: str
    parameters: dict[str, str | int | float]


def eligible_sql(
    source: str,
    limits: PlanLimits,
    *,
    permitted_schemas: set[str] | None = None,
    managed_tables: set[str] | frozenset[str] | None = TABLES,
) -> EligibleSQL:
    if len(source.encode("utf-8")) > limits.sql_bytes:
        raise PlanFailure("input_limit", f"SQL exceeds {limits.sql_bytes} UTF-8 bytes.", 413)
    try:
        tree = parse_sql(source)
    except AnalysisFailure:
        raise PlanFailure(
            "unsupported_sql", "Submit exactly one eligible SELECT. SQL could not be accepted."
        ) from None
    if not isinstance(tree, exp.Select) or len(list(tree.find_all(exp.Select))) != 1:
        raise PlanFailure("unsupported_sql", "Use a single SELECT without CTEs or subqueries.")
    if tree.find(exp.Placeholder, exp.Parameter):
        raise PlanFailure(
            "parameters_unavailable",
            "Captured placeholders have no values. Choose a demo example or enter safe literals.",
        )
    nodes = list(tree.walk())
    if len(nodes) > 256:
        raise PlanFailure("complexity_limit", "Use at most 256 SQL syntax nodes.")
    if any(type(node) not in ALLOWED for node in nodes):
        raise PlanFailure(
            "unsupported_sql",
            "Use managed-table SELECTs, filters, joins, grouping and COUNT/SUM/AVG/MIN/MAX only. "
            "Functions, casts and locking are unsupported.",
        )
    # Inspect arguments as well as node classes: SELECT INTO/options must never survive rendering.
    allowed_select = {
        "expressions",
        "from_",
        "where",
        "joins",
        "group",
        "order",
        "limit",
        "offset",
        "distinct",
    }
    if any(value and key not in allowed_select for key, value in tree.args.items()):
        raise PlanFailure(
            "unsupported_sql", "This SELECT option is outside the supported demo subset."
        )
    tables = list(tree.find_all(exp.Table))
    if not 1 <= len(tables) <= 4:
        raise PlanFailure("table_limit", "Select from one to four managed demo table references.")
    schemas = permitted_schemas or {"public"}
    for table in tables:
        if table.catalog or (table.db and table.db not in schemas):
            raise PlanFailure(
                "managed_tables",
                "Only tables in the configured permitted schemas are available.",
            )
        if managed_tables is not None and table.name not in managed_tables:
            raise PlanFailure(
                "managed_tables", "The referenced table is not in the allowed schema context."
            )
        if not table.db:
            if len(schemas) != 1:
                raise PlanFailure(
                    "ambiguous_schema", "Qualify table names when multiple schemas are permitted."
                )
            table.set("db", exp.to_identifier(next(iter(schemas))))
        if any(value and key not in {"this", "db", "alias"} for key, value in table.args.items()):
            raise PlanFailure("unsupported_sql", "This table reference is unsupported.")
        if managed_tables is not None:
            table.set("db", exp.to_identifier("public"))
    relation_names = {
        relation.lower()
        for table in tables
        for relation in (table.name, table.alias_or_name)
        if relation
    }
    for column in tree.find_all(exp.Column):
        if column.catalog or (column.db and column.db not in schemas):
            raise PlanFailure(
                "managed_tables", "Only columns in the configured permitted schemas are available."
            )
        if column.table and column.table.lower() not in relation_names:
            raise PlanFailure(
                "managed_tables", "Column qualifiers must reference a selected permitted table."
            )
    for node in nodes:
        if isinstance(node, exp.Identifier) and (
            node.args.get("quoted") or not re.fullmatch(r"[a-z_][a-z0-9_]{0,62}", node.name)
        ):
            raise PlanFailure("identifiers", "Use simple lowercase, unquoted demo identifiers.")
        # A bound value loses the positional meaning of a PostgreSQL sort/group key.
        if isinstance(node, (exp.Order, exp.Group)):
            for key in node.expressions:
                target = key.this if isinstance(key, exp.Ordered) else key
                if isinstance(target.unnest(), exp.Literal):
                    raise PlanFailure(
                        "unsupported_sql",
                        "Use column names instead of ORDER BY or GROUP BY positions.",
                    )
        if isinstance(node, exp.Join):
            if node.args.get("method") or node.args.get("kind") not in {
                None,
                "",
                "INNER",
                "CROSS",
                "OUTER",
            }:
                raise PlanFailure(
                    "unsupported_sql", "Use ordinary inner/left/right/full joins only."
                )
            if node.args.get("side") not in {None, "", "LEFT", "RIGHT", "FULL"}:
                raise PlanFailure("unsupported_sql", "Unsupported join variant.")
        if isinstance(node, exp.In) and len(node.expressions) > 32:
            raise PlanFailure("complexity_limit", "IN lists support at most 32 literal entries.")
        if isinstance(node, (exp.Limit, exp.Offset)):
            value = node.expression
            if (
                not isinstance(value, exp.Literal)
                or not value.is_int
                or not 0 <= int(value.this) <= 10000
            ):
                raise PlanFailure(
                    "pagination_limit", "LIMIT/OFFSET must be integer literals from 0 to 10,000."
                )
    parameters = {}
    for node in list(tree.find_all(exp.Literal)):
        if len(node.this) > 256:
            raise PlanFailure("literal_limit", "Demo literals must be at most 256 characters.")
        name = f"qf_{len(parameters)}"
        if node.is_string:
            value = node.this
        else:
            if not re.fullmatch(r"\d{1,9}(?:\.\d{1,6})?", node.this):
                raise PlanFailure("literal_limit", "Use bounded ordinary numeric demo literals.")
            value = int(node.this) if node.is_int else float(node.this)
        parameters[name] = value
        node.replace(exp.Placeholder(this=name))
    # PostgreSQL text is generated only from the validated AST; values use driver binding.
    return EligibleSQL(tree.sql(dialect="postgres", comments=False), parameters)
