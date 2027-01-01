from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.experiments import classify, nodes, router, validate
from app.index_candidates import Run, Selection, analyze
from app.sandbox import SandboxError, TableSpec


def table(name):
    return TableSpec(
        schema_name="app",
        name=name,
        columns=[
            dict(name=k, data_type="integer", nullable=False, identity="")
            for k in ("id", "region", "amount", "customer")
        ],
        constraints=[dict(name="pk", kind="p", columns=["id"])],
        indexes=[dict(name="existing", columns=["amount", "customer"], unique=False)],
    )


def selection(query):
    return Selection(sandbox_id=uuid4(), dataset_id=uuid4(), sql=query)


def test_rank_bound_predicates():
    body = selection(
        "SELECT s.id FROM sales s JOIN people p ON s.customer=p.id "
        "WHERE s.amount > 55123 AND s.region=13 ORDER BY s.id"
    )
    query, choices = analyze(body, [table("sales"), table("people")])
    assert choices[0].columns == ["region", "customer", "amount"]
    assert choices[0].overlap == ["existing"]
    assert "55123" not in query.statement + str(choices)
    assert 55123 in query.parameters.values()
    assert all(c.table == "sales" for c in choices)
    assert analyze(selection("SELECT * FROM sales ORDER BY customer"), [table("sales")])[1][
        0
    ].columns == ["customer"]


@pytest.mark.parametrize(
    "query",
    [
        "SELECT * FROM sales WHERE id=2",
        "SELECT * FROM sales WHERE amount>4",
        "SELECT region FROM sales",
        "SELECT * FROM sales WHERE region=2 OR customer=3",
    ],
)
def test_no_blind_candidates(query):
    assert analyze(selection(query), [table("sales")])[1] == []


@pytest.mark.parametrize(
    "query",
    [
        "SELECT pg_sleep(1) FROM sales",
        "DROP TABLE sales",
        "SELECT * FROM sales; DELETE FROM sales",
        "SELECT * FROM public.sales",
        "SELECT * FROM qf_internal.identity",
        "SELECT * FROM unverified",
        "SELECT secret FROM sales",
        "SELECT * FROM sales FOR UPDATE",
        "SELECT * INTO stolen FROM sales",
        "SELECT * FROM sales a(x)",
        "SELECT nextval('seq') FROM sales",
    ],
)
def test_reject(query):
    with pytest.raises(SandboxError):
        analyze(selection(query), [table("sales")])


def test_manual_and_fingerprint():
    body = selection("SELECT * FROM sales WHERE region=2 AND amount>4")
    with pytest.raises(ValidationError):
        Run(**body.model_dump(), table="sales", columns=["region);--"])
    for keys, code in [
        (["region", "region"], "invalid_candidate"),
        (["id"], "invalid_candidate"),
        (["amount"], "equivalent_index"),
    ]:
        with pytest.raises(SandboxError) as err:
            analyze(Run(**body.model_dump(), table="sales", columns=keys), [table("sales")])
        assert err.value.code == code
    with pytest.raises(SandboxError, match="schema changes"):
        validate(
            body,
            [table("sales")],
            dict(
                state="ready",
                verified=True,
                id=str(body.dataset_id),
                sandbox_id=str(body.sandbox_id),
                schema_hash="changed",
            ),
        )


def test_comparisons():
    assert classify([3] * 3, [6] * 3) == ("regressed", -100, 0.5)
    assert classify([6] * 3, [3] * 3) == ("improved", 50, 2)
    assert classify([10] * 3, [9.9] * 3)[0] == "no meaningful improvement"
    assert classify([1, 2, 40], [0.1] * 3)[0] == "inconclusive"
    for sample in [[], [0], [None], [-1], [float("nan")]]:
        assert classify(sample, [1] * 3) == ("inconclusive", None, None)


def test_plan_projection_and_input_privacy():
    root = {
        "Node Type": "Index Scan",
        "Index Name": "qf_candidate",
        "Index Cond": "private",
        "Actual Rows": 1,
        "Plan Rows": 1,
        "Actual Loops": 1,
    }
    node = next(nodes(root, "different"))
    assert not node.candidate and "private" not in str(node)
    app = FastAPI()
    app.include_router(router)
    client = TestClient(app)
    for payload, status in [
        ({"sql": "private", "url": "private"}, 422),
        ({"sql": "private" * 5000}, 413),
    ]:
        response = client.post("/api/experiments", json=payload)
        assert response.status_code == status and "private" not in response.text
