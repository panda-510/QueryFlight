"""Small conservative schema lookups over the existing static SQL AST."""

from sqlalchemy import text
from sqlglot import exp

from app.analysis.structure import cte_reference


def observe_schema(connection, profile, source: str, tree: exp.Expression) -> list[dict]:
    tables = list(tree.find_all(exp.Table))
    if any(identifier.args.get("quoted") for identifier in tree.find_all(exp.Identifier)):
        return [_uncertain("Quoted identifiers are outside the conservative schema resolver.")]
    if len(tables) > 12:
        return [
            {
                "code": "context_limit",
                "title": "Insufficient context",
                "detail": "Schema resolution is limited to twelve relation references per query.",
                "confidence": "low",
                "evidence": [],
            }
        ]
    if any(table.catalog for table in tables):
        return [
            {
                "code": "context_unavailable",
                "title": "Insufficient context",
                "detail": "Cross-database references are outside the configured schema scope.",
                "confidence": "low",
                "evidence": [],
            }
        ]

    resolved: dict[int, dict] = {}
    observations: list[dict] = []
    ctes = {id(table) for table in tables if cte_reference(table)}
    for table in tables:
        if id(table) in ctes:
            continue
        name = table.name
        if not name or len(name) > 63:
            observations.append(_uncertain("Table identifier could not be resolved safely."))
            continue
        if table.db and table.db not in profile.permitted_schemas:
            observations.append(
                _uncertain("Qualified table is outside the permitted schema scope.")
            )
            continue
        candidates = [table.db] if table.db else profile.permitted_schemas
        matches = []
        for candidate_schema in candidates:
            relation = connection.execute(
                text(
                    "SELECT c.oid,c.relkind FROM pg_class c "
                    "JOIN pg_namespace n ON n.oid=c.relnamespace "
                    "WHERE n.nspname=:schema AND c.relname=:table "
                    "AND c.relkind IN ('r','p','v','m')"
                ),
                {"schema": candidate_schema, "table": name},
            ).one_or_none()
            if relation is not None:
                matches.append((candidate_schema, relation))
        if len(matches) > 1:
            observations.append(
                _uncertain(f"{name} exists in multiple permitted schemas; qualify the table.")
            )
            continue
        if not matches:
            observations.append(
                {
                    "code": "table_unresolved",
                    "title": "Table not found in permitted schemas",
                    "detail": f"{name} was not found in the explicitly permitted schema scope.",
                    "confidence": "medium",
                    "evidence": [name],
                }
            )
            continue
        schema, relation = matches[0]
        resolved[id(table)] = {
            "schema": schema,
            "name": name,
            "oid": relation[0],
            "kind": relation[1],
            "alias": table.alias_or_name,
        }
        if relation[1] not in {"r", "p"}:
            observations.append(
                _uncertain(f"{schema}.{name} is not a base table; column lineage is not inferred.")
            )

    if tree.find(exp.CTE, exp.Subquery, exp.Union, exp.Intersect, exp.Except):
        observations.append(
            _uncertain(
                "CTEs, subqueries and set operations are left to static analysis; schema "
                "resolution is incomplete."
            )
        )
        return observations[:40]

    aliases: dict[str, dict] = {}
    for table in tables:
        item = resolved.get(id(table))
        if item:
            aliases[item["alias"].lower()] = item

    columns_by_oid: dict[int, set[str]] = {}
    columns_capped: set[int] = set()
    indexes_by_oid = {}
    for item in resolved.values():
        if item["kind"] not in {"r", "p"}:
            continue
        rows = connection.execute(
            text(
                "SELECT a.attname FROM pg_attribute a WHERE a.attrelid=:oid "
                "AND a.attnum>0 AND NOT a.attisdropped LIMIT 257"
            ),
            {"oid": item["oid"]},
        ).all()
        if len(rows) > 256:
            columns_capped.add(item["oid"])
        columns_by_oid[item["oid"]] = {row[0].lower() for row in rows[:256]}
        indexes = connection.execute(
            text(
                "SELECT i.relname, array(SELECT a.attname FROM unnest(ix.indkey) "
                "WITH ORDINALITY k(attnum,ord) JOIN pg_attribute a ON a.attrelid=ix.indrelid "
                "AND a.attnum=k.attnum WHERE k.ord<=ix.indnkeyatts ORDER BY k.ord) "
                ", ix.indisvalid AND ix.indisready AND ix.indislive AND ix.indpred IS NULL "
                "AND ix.indexprs IS NULL AND am.amname='btree', "
                "NOT ix.indisunique AND NOT ix.indisexclusion AND NOT ix.indisclustered "
                "AND NOT ix.indisreplident AND i.relkind='i' AND NOT i.relispartition "
                "AND ix.indnatts=ix.indnkeyatts AND i.reloptions IS NULL "
                "AND NOT EXISTS(SELECT FROM pg_constraint co WHERE co.conindid=i.oid), "
                "ix.indkey::text, ix.indclass::text, ix.indcollation::text, "
                "ix.indoption::text, i.reltablespace "
                "FROM pg_index ix JOIN pg_class i ON i.oid=ix.indexrelid "
                "JOIN pg_am am ON am.oid=i.relam "
                "WHERE ix.indrelid=:oid ORDER BY i.relname LIMIT 65"
            ),
            {"oid": item["oid"]},
        ).all()

        indexes_by_oid[item["oid"]] = [row for row in indexes[:64] if row[2]]
        if len(indexes) > 64 or len(resolved) != 1 or item["kind"] != "r":
            continue
        seen = {}
        for index in indexes:
            if not index[2] or not index[3]:
                continue
            signature = tuple(index[4:])
            previous = seen.setdefault(signature, index[0])
            if previous != index[0]:
                observations.append(
                    {
                        "code": "matching_btree_keys",
                        "title": "Matching B-tree definitions",
                        "detail": "These ordinary indexes have matching ordered keys, operator "
                        "classes, collations and sorting. Check usage and dependencies before "
                        "drawing conclusions about redundancy.",
                        "confidence": "medium",
                        "evidence": [previous, index[0]],
                    }
                )
        if all(row[2] for row in indexes):
            foreign_keys = connection.execute(
                text(
                    "SELECT a.attname FROM pg_constraint k JOIN pg_attribute a "
                    "ON a.attrelid=k.conrelid AND a.attnum=k.conkey[1] "
                    "WHERE k.conrelid=:oid AND k.contype='f' AND k.convalidated "
                    "AND cardinality(k.conkey)=1 ORDER BY k.conname LIMIT 16"
                ),
                {"oid": item["oid"]},
            ).scalars()
            for key in foreign_keys:
                if not any(row[1] and row[1][0] == key for row in indexes):
                    observations.append(
                        {
                            "code": "foreign_key_review",
                            "title": "Foreign key without a leading B-tree key",
                            "detail": "Check join frequency and parent updates or deletes. "
                            "A foreign key alone does not establish a performance problem.",
                            "confidence": "low",
                            "evidence": [f"{item['schema']}.{item['name']}.{key}"],
                        }
                    )

    aliases_in_query = {
        alias.lower() for item in resolved.values() for alias in (item["alias"], item["name"])
    }
    projection_aliases = {
        projection.alias.lower()
        for projection in tree.expressions
        if isinstance(projection, exp.Alias) and projection.alias
    }
    uncertain = False
    for column in tree.find_all(exp.Column):
        if isinstance(column.this, exp.Star):
            continue
        name = column.name.lower()
        qualifier = column.table.lower() if column.table else None
        if qualifier and qualifier not in aliases_in_query:
            uncertain = True
            observations.append(_uncertain(f"Qualifier {qualifier} could not be resolved."))
            continue
        if not qualifier and name in projection_aliases:
            continue
        candidates = [
            item
            for item in resolved.values()
            if not qualifier or qualifier in {item["alias"].lower(), item["name"].lower()}
        ]
        if any(item["oid"] in columns_capped for item in candidates):
            uncertain = True
            observations.append(_uncertain("Column metadata exceeded its bounded lookup limit."))
            continue
        matching = [item for item in candidates if name in columns_by_oid.get(item["oid"], set())]
        if len(matching) == 0:
            uncertain = True
            observations.append(
                _uncertain(
                    f"Column {name} could not be resolved unambiguously in permitted "
                    "table metadata."
                )
            )
        elif len(matching) > 1:
            uncertain = True
            observations.append(_uncertain(f"Column {name} is ambiguous across referenced tables."))

    if any(
        isinstance(item, exp.Star)
        or (isinstance(item, exp.Column) and isinstance(item.this, exp.Star))
        for item in tree.expressions
    ):
        observations.append(
            {
                "code": "select_star",
                "title": "Projection includes all columns",
                "detail": "SELECT * requests every visible column; narrow projections when "
                "callers need fewer fields.",
                "confidence": "low",
                "evidence": ["SELECT *"],
            }
        )

    for equality in tree.find_all(exp.EQ):
        if not isinstance(equality.this, exp.Column) or not isinstance(
            equality.expression, (exp.Column, exp.Literal)
        ):
            continue
        col = equality.this
        candidates = [
            item
            for item in resolved.values()
            if not col.table or col.table.lower() in {item["alias"].lower(), item["name"].lower()}
        ]
        if len(candidates) != 1:
            continue
        item = candidates[0]
        if item["kind"] not in {"r", "p"}:
            continue
        matching = [
            row[0] for row in indexes_by_oid[item["oid"]] if row[1] and row[1][0] == col.name
        ]
        if matching:
            observations.append(
                {
                    "code": "existing_index_match",
                    "title": "Existing index starts with this column",
                    "detail": f"{item['schema']}.{item['name']} has an index whose leading "
                    f"key is {col.name}; PostgreSQL may choose another plan.",
                    "confidence": "low",
                    "evidence": matching[:4],
                }
            )

    if not observations and (uncertain or not resolved):
        observations.append(
            _uncertain("Insufficient permitted schema context for reliable observations.")
        )
    if not observations:
        observations.append(
            {
                "code": "schema_checked",
                "title": "Referenced tables checked",
                "detail": "Metadata resolution completed for the referenced permitted "
                "tables; no schema-specific concern was established.",
                "confidence": "low",
                "evidence": [f"{item['schema']}.{item['name']}" for item in resolved.values()][:8],
            }
        )
    return observations[:40]


def _uncertain(detail: str) -> dict:
    return {
        "code": "insufficient_context",
        "title": "Insufficient context",
        "detail": detail,
        "confidence": "low",
        "evidence": [],
    }
