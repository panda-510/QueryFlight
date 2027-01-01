import pytest
from sqlglot import exp

from app.analysis.fingerprint import fingerprint
from app.analysis.parser import AnalysisFailure, parse_sql
from app.analysis.rules import RULES
from app.analysis.service import analyze


@pytest.mark.parametrize(
    ("rule", "positive", "negative"),
    [
        (0, "SELECT o.* FROM orders o", "SELECT COUNT(*) FROM orders"),
        (1, "SELECT a.id FROM a JOIN b ON TRUE", "SELECT a.id FROM a CROSS JOIN b"),
        (1, "SELECT a.id FROM a, b", "SELECT a.id FROM a, b WHERE a.id = b.id"),
        (1, "SELECT a.id FROM a, b", "SELECT a.id FROM a JOIN b USING (id)"),
        (1, "SELECT a.id FROM a, b", "SELECT a.id FROM a NATURAL JOIN b"),
        (2, "UPDATE orders SET status = 'paid'", "UPDATE orders SET status='paid' WHERE id=1"),
        (2, "DELETE FROM orders", "DELETE FROM orders WHERE id = 1"),
        (
            3,
            "SELECT id FROM a WHERE name ILIKE '%demo'",
            "SELECT id FROM a WHERE name LIKE 'demo%'",
        ),
        (
            3,
            "SELECT id FROM a WHERE name LIKE '_demo'",
            "SELECT id FROM a WHERE name LIKE :pattern",
        ),
        (
            3,
            "SELECT id FROM a WHERE name LIKE '%demo'",
            "SELECT id FROM a WHERE name LIKE '%demo' ESCAPE '!'",
        ),
        (4, "SELECT DISTINCT COUNT(*) FROM a", "SELECT DISTINCT name FROM a"),
        (
            4,
            "SELECT DISTINCT SUM(total) AS total FROM a",
            "SELECT DISTINCT COUNT(*) FROM a GROUP BY id",
        ),
        (4, "SELECT DISTINCT MAX(id) FROM a", "SELECT DISTINCT ON (id) id FROM a"),
        (4, "SELECT DISTINCT MIN(id) FROM a", "SELECT DISTINCT COUNT(*) OVER () FROM a"),
        (
            5,
            "SELECT id FROM a WHERE LOWER(name) = 'demo'",
            "SELECT id FROM a WHERE name = LOWER('DEMO')",
        ),
        (
            5,
            "SELECT id FROM a WHERE CAST(created AS DATE) = CURRENT_DATE",
            "SELECT LOWER(name) FROM a",
        ),
        (6, "SELECT id FROM a OFFSET 10000", "SELECT id FROM a OFFSET 9999"),
        (6, "SELECT id FROM a OFFSET 10001", "SELECT id FROM a OFFSET :offset"),
    ],
)
def test_rules_positive_and_negative(rule, positive, negative):
    findings = list(RULES[rule](parse_sql(positive)))
    assert findings
    assert not list(RULES[rule](parse_sql(negative)))
    for finding in findings:
        assert finding.rule_id == f"QF{rule + 1:03}"
        assert finding.evidence and finding.recommendation and finding.sql_fragment
        assert finding.verification_status == "not_runtime_verified"


def test_expression_index_caveat_and_source_anchor():
    result = analyze("SELECT * FROM a WHERE LOWER(name) = 'demo'")
    assert result.findings[0].location.start == 7
    function = next(f for f in result.findings if f.rule_id == "QF006")
    assert function.certainty == "potential"
    assert "Expression indexes" in function.explanation


def test_complex_structure():
    result = analyze("""WITH totals AS (
        SELECT customer_id, SUM(total) AS amount FROM orders
        WHERE total > 0 GROUP BY customer_id HAVING SUM(total) > 100
    ) SELECT c.id, t.amount, RANK() OVER (ORDER BY t.amount DESC) AS rank
      FROM customers c LEFT JOIN totals t ON c.id = t.customer_id
      WHERE c.id IN (SELECT customer_id FROM orders WHERE status = 'paid')
      ORDER BY t.amount DESC LIMIT 20 OFFSET 10""")
    s = result.structure
    assert s.query_type == "SELECT" and len(s.blocks) == 3
    assert len(s.ctes) == 1 and len(s.subqueries) == 1
    outer = s.blocks[0]
    assert outer.joins[0].kind == "LEFT"
    assert outer.joins[0].column_relationships == ["c.id = t.customer_id"]
    assert outer.limit == "LIMIT 20" and outer.offset == "OFFSET 10"
    assert outer.windows and outer.order_by
    assert outer.aggregates == []
    assert not any(f.startswith("status =") for f in outer.filters)
    grouped = next(b for b in s.blocks if b.group_by)
    assert grouped.aggregates and grouped.having
    assert any(t.name == "totals" and t.kind == "cte_reference" for t in s.tables)
    assert s.ast["type"] == "Select"


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT payload->>'name', id::text FROM events WHERE name ILIKE 'demo%'",
        "SELECT DISTINCT ON (customer_id) id FROM orders ORDER BY customer_id, id DESC",
        "SELECT COUNT(*) FILTER (WHERE status = 'paid') FROM orders",
        "SELECT id FROM a UNION ALL SELECT id FROM b",
        "WITH RECURSIVE n AS (SELECT 1 AS x UNION ALL SELECT x + 1 FROM n WHERE x < 3) "
        "SELECT x FROM n",
        "INSERT INTO orders (id) VALUES (1) RETURNING id",
    ],
)
def test_postgres_constructs(sql):
    assert analyze(sql).structure.ast


@pytest.mark.parametrize(
    ("sql", "code"),
    [
        ("", "empty_sql"),
        ("   ", "empty_sql"),
        ("-- comment", "statement_count"),
        ("SELECT FROM", "invalid_sql"),
        ("SELECT (", "invalid_sql"),
        ("SELECT 1; SELECT 2", "statement_count"),
        ("DROP TABLE orders", "unsupported_sql"),
        ("VACUUM orders", "unsupported_sql"),
        ("SHOW ALL", "unsupported_sql"),
        ("SELECT " + "(" * 41 + "1" + ")" * 41, "complexity_limit"),
        ("SELECT '" + "é" * 16000 + "'", "input_limit"),
        ("SELECT " + ",".join("x" for _ in range(2100)), "complexity_limit"),
        ("SELECT " + ",".join("a.x" for _ in range(700)), "complexity_limit"),
        ("SELECT " + ",".join("*" for _ in range(101)), "complexity_limit"),
    ],
)
def test_rejected_inputs(sql, code):
    with pytest.raises(AnalysisFailure) as error:
        analyze(sql)
    assert error.value.code == code


@pytest.mark.parametrize(
    ("left", "right"),
    [
        ("select ID from ORDERS where id=1", "SELECT id FROM orders WHERE id = 900; -- demo"),
        ("SELECT id FROM a WHERE name='one'", "SELECT id FROM a WHERE name='two'"),
        ("SELECT TRUE", "SELECT FALSE"),
    ],
)
def test_fingerprint_equivalence(left, right):
    assert analyze(left).fingerprint == analyze(right).fingerprint


@pytest.mark.parametrize(
    "other",
    [
        "SELECT id FROM b WHERE id = 1",
        "SELECT name FROM a WHERE id = 1",
        "SELECT id FROM a WHERE id > 1",
        "SELECT id FROM a WHERE id = NULL",
        "SELECT id FROM a WHERE id = '1'",
        'SELECT "ID" FROM a WHERE id = 1',
        "SELECT id FROM a JOIN b ON a.id = b.id WHERE id = 1",
    ],
)
def test_structural_fingerprint_difference(other):
    assert analyze("SELECT id FROM a WHERE id = 1").fingerprint != analyze(other).fingerprint


def test_fingerprint_does_not_mutate_original():
    tree = parse_sql("SELECT id FROM a WHERE id = 42")
    fingerprint(tree)
    assert next(tree.find_all(exp.Literal)).this == "42"


@pytest.mark.parametrize(
    ("sql", "kinds"),
    [
        ("WITH a AS (SELECT id FROM a) SELECT id FROM a", ["cte_reference", "relation_reference"]),
        (
            "WITH a AS (SELECT id FROM b), b AS (SELECT 1) SELECT id FROM a",
            ["cte_reference", "relation_reference"],
        ),
        (
            "WITH a AS (SELECT 1), b AS (SELECT id FROM a) SELECT id FROM b",
            ["cte_reference", "cte_reference"],
        ),
        (
            "SELECT id FROM a WHERE id IN (WITH a AS (SELECT 1) SELECT id FROM a)",
            ["relation_reference", "cte_reference"],
        ),
        ("WITH a AS (SELECT 1) SELECT id FROM public.a", ["relation_reference"]),
    ],
)
def test_cte_visibility(sql, kinds):
    assert [t.kind for t in analyze(sql).structure.tables] == kinds


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT id FROM a WHERE id=1 AND status='paid'",
        "SELECT id FROM a WHERE id=1 OR id=2",
        "SELECT id FROM a WHERE EXISTS (SELECT id FROM b WHERE b.id=a.id)",
    ],
)
def test_boolean_predicates_are_not_filtered_functions(sql):
    assert not list(RULES[5](parse_sql(sql)))


@pytest.mark.parametrize(("alias", "kind"), [("A", "cte_reference"), ('"A"', "relation_reference")])
def test_cte_identifier_case(alias, kind):
    assert analyze(f"WITH {alias} AS (SELECT 1) SELECT * FROM a").structure.tables[0].kind == kind


def test_exists_is_reported_as_subquery():
    result = analyze("SELECT id FROM a WHERE EXISTS (SELECT id FROM b WHERE b.id=a.id)")
    assert len(result.structure.subqueries) == 1
    assert len(result.structure.blocks) == 2


def test_negative_numeric_literals_share_fingerprint():
    assert (
        analyze("SELECT id FROM a WHERE id=-1").fingerprint
        == analyze("SELECT id FROM a WHERE id=2").fingerprint
    )


def test_cte_in_nested_nonrecursive_definition_has_correct_visibility():
    result = analyze("WITH a AS (WITH b AS (SELECT id FROM a) SELECT id FROM b) SELECT id FROM a")
    assert [t.kind for t in result.structure.tables] == [
        "cte_reference",
        "cte_reference",
        "relation_reference",
    ]
