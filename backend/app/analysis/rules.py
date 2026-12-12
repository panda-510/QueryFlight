from collections.abc import Callable, Iterator

from sqlglot import exp

from app.analysis.models import Finding, Location
from app.analysis.parser import fragment


def finding(
    node,
    rule_id,
    title,
    severity,
    category,
    explanation,
    evidence,
    recommendation,
    certainty="potential",
):
    # SQLGlot records token spans on some nodes, not complete expression ranges.
    meta = node.meta
    location = None
    if all(k in meta for k in ("line", "col", "start", "end")):
        location = Location(
            line=meta["line"], column=meta["col"], start=meta["start"], end=meta["end"]
        )
    return Finding(
        rule_id=rule_id,
        title=title,
        severity=severity,
        category=category,
        explanation=explanation,
        evidence=evidence,
        sql_fragment=fragment(node)[:2048],
        location=location,
        recommendation=recommendation,
        certainty=certainty,
    )


def select_star(tree) -> Iterator[Finding]:
    for select in tree.find_all(exp.Select):
        for projection in select.expressions:
            target = projection.unalias()
            if isinstance(target, exp.Star) or (isinstance(target, exp.Column) and target.is_star):
                yield finding(
                    target,
                    "QF001",
                    "Wildcard projection",
                    "low",
                    "projection",
                    "A wildcard selects every visible column; transfer and schema "
                    "coupling may increase.",
                    "A SELECT projection contains * (COUNT(*) is excluded).",
                    "List the columns the caller needs; retain * when all columns are intentional.",
                    "structural",
                )


def cartesian_join(tree) -> Iterator[Finding]:
    for join in tree.find_all(exp.Join):
        block = join.find_ancestor(exp.Select)
        if (
            not block
            or block.args.get("where")
            or join.args.get("using")
            or join.args.get("method") == "NATURAL"
        ):
            continue
        if join.args.get("kind") == "CROSS":
            continue  # Explicit intent is not an accidental-join warning.
        on = join.args.get("on")
        if on is None or (isinstance(on, exp.Boolean) and on.this is True):
            yield finding(
                join,
                "QF002",
                "Potential Cartesian join",
                "medium",
                "join",
                "No restricting join condition is present in this query block. Row "
                "combinations may multiply.",
                "Implicit/unconditional join without ON restriction, USING, NATURAL or WHERE.",
                "Add the intended relationship predicate, or use explicit CROSS JOIN if "
                "intentional.",
            )


def unbounded_write(tree) -> Iterator[Finding]:
    for node in tree.walk():
        if isinstance(node, (exp.Update, exp.Delete)) and node.args.get("where") is None:
            yield finding(
                node,
                "QF003",
                "Write statement without WHERE",
                "high",
                "safety",
                "This write has no explicit WHERE clause. Its affected rows depend on "
                "other clauses and database behavior.",
                f"{type(node).__name__.upper()} has no WHERE AST node; SQL was not executed.",
                "Confirm the intended row scope and add a selective WHERE condition when "
                "appropriate.",
                "structural",
            )


def leading_wildcard(tree) -> Iterator[Finding]:
    for node in tree.walk():
        if isinstance(node, (exp.Like, exp.ILike)):
            pattern = node.expression
            if isinstance(node.parent, exp.Escape):
                continue
            if (
                isinstance(pattern, exp.Literal)
                and pattern.is_string
                and pattern.this.startswith(("%", "_"))
            ):
                yield finding(
                    node,
                    "QF004",
                    "Leading wildcard pattern",
                    "medium",
                    "filter",
                    "A leading wildcard often prevents a selective ordinary B-tree prefix "
                    "lookup. Specialized indexes may support this search.",
                    "Literal LIKE/ILIKE pattern begins with % or _; explicitly escaped "
                    "patterns are excluded.",
                    "Use a prefix search if semantics permit; otherwise verify a suitable "
                    "text-search or trigram index with a plan.",
                )


def redundant_distinct(tree) -> Iterator[Finding]:
    for select in tree.find_all(exp.Select):
        distinct = select.args.get("distinct")
        if (
            distinct
            and not distinct.args.get("on")
            and not select.args.get("group")
            and select.expressions
            and all(isinstance(p.unalias(), exp.AggFunc) for p in select.expressions)
            and not any(select.find_all(exp.Window))
        ):
            yield finding(
                select,
                "QF005",
                "Redundant DISTINCT on scalar aggregates",
                "low",
                "aggregation",
                "A query projecting only scalar aggregates without GROUP BY produces at "
                "most one row. DISTINCT cannot remove another row.",
                "Every projection is an aggregate; no GROUP BY, DISTINCT ON or window expression.",
                "Remove the outer DISTINCT after confirming the query's intended "
                "semantics. No speedup is asserted.",
                "structural",
            )


def function_filter(tree) -> Iterator[Finding]:
    for where in tree.find_all(exp.Where):
        for node in where.walk():
            if isinstance(node, exp.Func) and not isinstance(
                node, (exp.AggFunc, exp.Connector, exp.SubqueryPredicate)
            ):
                columns = [
                    c
                    for c in node.find_all(exp.Column)
                    if c.find_ancestor(exp.Select) is node.find_ancestor(exp.Select)
                ]
                if columns and node.find_ancestor(exp.Where) is where:
                    yield finding(
                        node,
                        "QF006",
                        "Function on a filtered column",
                        "medium",
                        "filter",
                        "An expression around a filtered column may not match an ordinary "
                        "index on that column. Expression indexes and planner "
                        "transformations can change this.",
                        "A WHERE expression applies a function to column references.",
                        "Check the predicate and actual indexes. Consider an equivalent "
                        "range predicate or matching expression index only after plan "
                        "verification.",
                    )


def large_offset(tree) -> Iterator[Finding]:
    for node in tree.find_all(exp.Offset):
        value = node.expression
        if isinstance(value, exp.Literal) and not value.is_string:
            try:
                large = int(value.this) >= 10000
            except ValueError:
                large = False
            if large:
                yield finding(
                    node,
                    "QF007",
                    "Large OFFSET pagination",
                    "medium",
                    "pagination",
                    "Skipping many rows may require substantial work. Actual cost depends "
                    "on the plan and dataset.",
                    "Literal OFFSET is at least the documented 10,000-row heuristic threshold.",
                    "Consider keyset pagination with a stable unique ordering when the "
                    "product's navigation semantics allow it.",
                )


RULES: tuple[Callable[[exp.Expression], Iterator[Finding]], ...] = (
    select_star,
    cartesian_join,
    unbounded_write,
    leading_wildcard,
    redundant_distinct,
    function_filter,
    large_offset,
)
