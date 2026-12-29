import json

import pytest

from app.plans.eligibility import eligible_sql
from app.plans.models import PlanFailure, PlanLimits
from app.plans.parser import parse_plan


@pytest.mark.parametrize(
    "sql",
    [
        "UPDATE orders SET status = 'shipped'",
        "DELETE FROM orders",
        "INSERT INTO orders (id) VALUES (99)",
        "SELECT * FROM orders; SELECT * FROM customers",
        "WITH x AS (SELECT * FROM orders) SELECT * FROM x",
        "SELECT * FROM orders WHERE id IN (SELECT id FROM customers)",
        "SELECT pg_sleep(10) FROM orders",
        "SELECT * FROM public.orders FOR UPDATE",
        "SELECT * FROM pg_catalog.pg_roles",
        "SELECT * FROM orders WHERE id = $1",
        "EXPLAIN ANALYZE SELECT * FROM orders",
    ],
)
def test_plan_eligibility_rejects_unsafe_or_unbound_constructs(sql):
    with pytest.raises(PlanFailure):
        eligible_sql(sql, PlanLimits())


def test_plan_eligibility_binds_literals_and_qualifies_managed_tables():
    query = eligible_sql(
        "SELECT id FROM orders WHERE status = 'private-demo-value' LIMIT 10", PlanLimits()
    )
    assert "public.orders" in query.statement
    assert "private-demo-value" not in query.statement
    assert query.parameters == {"qf_0": 10, "qf_1": "private-demo-value"}


def test_external_plan_rejects_out_of_scope_or_unknown_column_qualifiers():
    external = {"permitted_schemas": {"app"}, "managed_tables": None}
    valid = eligible_sql("SELECT app.orders.id FROM app.orders", PlanLimits(), **external)
    assert "app.orders.id" in valid.statement
    for sql in (
        "SELECT public.orders.id FROM app.orders",
        "SELECT hidden.id FROM app.orders o",
    ):
        with pytest.raises(PlanFailure):
            eligible_sql(sql, PlanLimits(), **external)


def test_plan_eligibility_rejects_nonliteral_and_unbounded_pagination():
    for sql in (
        "SELECT id FROM orders LIMIT id",
        "SELECT id FROM orders LIMIT 10001",
        "SELECT id FROM orders OFFSET -1",
    ):
        with pytest.raises(PlanFailure):
            eligible_sql(sql, PlanLimits())


def test_parser_preserves_unknown_node_children_and_redacts_conditions():
    raw = json.dumps(
        [
            {
                "Plan": {
                    "Node Type": "Future PostgreSQL Node",
                    "Startup Cost": 0,
                    "Total Cost": 2.4,
                    "Plan Rows": 4,
                    "Filter": "(secret_column = 'private-demo-value' AND id = 312)",
                    "Plans": [
                        {
                            "Node Type": "Seq Scan",
                            "Relation Name": "orders",
                            "Plan Rows": 4,
                        }
                    ],
                }
            }
        ]
    )
    result = parse_plan(raw, "17.0", PlanLimits())
    assert result.plan_type == "estimated"
    assert result.node_count == 2
    assert result.root.node_type == "Future PostgreSQL Node"
    assert result.root.children[0].node_type == "Seq Scan"
    assert "private-demo-value" not in json.dumps(result.model_dump())
    assert "312" not in json.dumps(result.model_dump())


def test_parser_rejects_malformed_child_shapes_and_bounds_tree():
    with pytest.raises(PlanFailure):
        parse_plan('[{"Plan":{"Node Type":"Seq Scan","Plans":[null]}}]', "17", PlanLimits())
    limits = PlanLimits(max_nodes=1)
    with pytest.raises(PlanFailure):
        parse_plan(
            '[{"Plan":{"Node Type":"Hash Join","Plans":[{"Node Type":"Seq Scan"}]}}]',
            "17",
            limits,
        )


@pytest.mark.parametrize("clause", ["ORDER BY 1", "ORDER BY (1) DESC", "GROUP BY 1"])
def test_ordinals_are_not_rewritten_as_constants(clause):
    with pytest.raises(PlanFailure, match="column names"):
        eligible_sql(f"SELECT id FROM orders {clause}", PlanLimits())


def test_named_order_retains_bound_pagination():
    result = eligible_sql("SELECT id FROM orders ORDER BY id LIMIT 1", PlanLimits())
    assert "ORDER BY id LIMIT %(qf_0)s" in result.statement
    assert result.parameters == {"qf_0": 1}
