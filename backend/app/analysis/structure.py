from sqlglot import exp

from app.analysis.models import JoinInfo, QueryBlock, Structure, TableReference
from app.analysis.parser import fragment


def identifier_key(identifier: exp.Identifier) -> str:
    return identifier.name if identifier.args.get("quoted") else identifier.name.lower()


def cte_reference(table: exp.Table) -> bool:
    # Lexically scoped: a CTE in a sibling subquery must not classify an outer table.
    if table.db or table.catalog or not isinstance(table.this, exp.Identifier):
        return False
    child = table
    parent = table.parent
    while parent is not None:
        clause = parent.args.get("with_")
        if clause:
            visible = clause.expressions
            # Within a nonrecursive CTE, only preceding CTEs are visible.
            if isinstance(child, exp.With) and not clause.args.get("recursive"):
                containing = table
                while containing.parent is not clause:
                    containing = containing.parent
                if containing in visible:
                    visible = visible[: visible.index(containing)]
            if any(
                identifier_key(cte.args["alias"].this) == identifier_key(table.this)
                for cte in visible
            ):
                return True
        child, parent = parent, parent.parent
    return False


def table_info(table: exp.Table) -> TableReference:
    return TableReference(
        name=".".join(part.sql(dialect="postgres") for part in table.parts),
        alias=table.alias or None,
        kind="cte_reference" if cte_reference(table) else "relation_reference",
    )


def owned(block: exp.Expression, kind: type[exp.Expression]):
    return [
        n
        for n in block.find_all(kind)
        if n.find_ancestor(exp.Select, exp.Update, exp.Delete, exp.Insert) is block
    ]


def ast(node: exp.Expression) -> dict:
    args = {}
    for key, value in node.args.items():
        if isinstance(value, exp.Expression):
            args[key] = ast(value)
        elif isinstance(value, list):
            args[key] = [ast(v) if isinstance(v, exp.Expression) else v for v in value]
        elif isinstance(value, (str, int, float, bool)) or value is None:
            args[key] = value
    return {"type": type(node).__name__, "args": args}


def extract(tree: exp.Expression) -> Structure:
    blocks = []
    for i, block in enumerate(
        n for n in tree.walk() if isinstance(n, (exp.Select, exp.Update, exp.Delete, exp.Insert))
    ):

        def clause(key, block=block):
            return fragment(block.args.get(key))

        def expressions(key, block=block):
            node = block.args.get(key)
            return [fragment(x) for x in node.expressions] if node else []

        joins = []
        for join in owned(block, exp.Join):
            on = join.args.get("on")
            joins.append(
                JoinInfo(
                    kind=" ".join(
                        str(join.args.get(k) or "") for k in ("method", "side", "kind")
                    ).strip()
                    or "INNER/IMPLICIT",
                    relation=fragment(join.this),
                    condition=fragment(on),
                    using=[fragment(x) for x in join.args.get("using") or []],
                    column_relationships=[
                        fragment(x)
                        for x in on.find_all(exp.EQ)
                        if isinstance(x.this, exp.Column) and isinstance(x.expression, exp.Column)
                    ]
                    if on
                    else [],
                )
            )
        where = block.args.get("where")
        blocks.append(
            QueryBlock(
                id=i + 1,
                projections=[fragment(x) for x in block.expressions],
                tables=[table_info(t) for t in owned(block, exp.Table)],
                columns=sorted({fragment(c) for c in owned(block, exp.Column)}),
                joins=joins,
                where=clause("where"),
                filters=[
                    fragment(x)
                    for x in where.find_all(exp.Predicate)
                    if x.find_ancestor(exp.Select, exp.Update, exp.Delete, exp.Insert) is block
                ]
                if where
                else [],
                aggregates=[
                    fragment(x)
                    for x in owned(block, exp.AggFunc)
                    if x.find_ancestor(exp.Window) is None
                ],
                windows=[fragment(x) for x in owned(block, exp.Window)],
                group_by=expressions("group"),
                having=clause("having"),
                order_by=expressions("order"),
                limit=clause("limit"),
                offset=clause("offset"),
            )
        )
    return Structure(
        query_type=type(tree).__name__.upper(),
        tables=[table_info(t) for t in tree.find_all(exp.Table)],
        columns=sorted({fragment(c) for c in tree.find_all(exp.Column)}),
        ctes=[fragment(c) for c in tree.find_all(exp.CTE)],
        subqueries=[fragment(s) for s in tree.find_all(exp.Subquery)]
        + [fragment(s.this) for s in tree.find_all(exp.Exists)],
        blocks=blocks,
        ast=ast(tree),
    )
