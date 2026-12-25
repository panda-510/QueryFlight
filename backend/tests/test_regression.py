import json
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import regression as g
from app.regression_api import router

CTX = g.Context(environment="ci", workload="get-v1", dataset="seed", revision="a")


def raw():
    return dict(
        version="qf-http-1",
        state="completed",
        id=str(uuid4()),
        methodology=g.HTTP_METHOD,
        plan=dict(
            endpoint_id="items",
            method="GET",
            environment="test",
            requests=100,
            concurrency=2,
            warmup=0,
            seconds=10,
            rate=None,
            timeout=1,
            expected=[200],
            content_type="application/json",
            auth="basic",
            endpoint_version="qf-endpoint-1",
        ),
        **{
            k: dict(
                scheduled=n,
                started=n,
                completed=n,
                successful=n,
                failed=0,
                cancelled=0,
                never_started=0,
                in_flight=0,
                timeouts=0,
                errors={},
                statuses={"200": n},
                elapsed=1,
                rps=n,
                error_rate=0,
                latency_ms=dict.fromkeys(g.TIMES, 10),
            )
            for k, n in (("warmup", 0), ("measured", 100))
        },
    )


def sample():
    return g.from_result(raw(), CTX.model_copy())


def budget(**rules):
    return g.Budget(version="qf-budget-1", id="test", rules=rules)


def rule(k, **kw):
    return dict(unit=g.METRICS[k][1], **kw)


@pytest.mark.parametrize(
    "key,value",
    [
        ("version", "future"),
        ("state", "cancelled"),
        ("state", "running"),
        ("methodology", "different"),
    ],
)
def test_version(key, value):
    r = raw()
    r[key] = value
    with pytest.raises(ValueError):
        g.from_result(r, CTX)


@pytest.mark.parametrize(
    "key,value",
    [
        ("started", 99),
        ("completed", 0),
        ("cancelled", 1),
        ("in_flight", 2),
        ("elapsed", -1),
        ("rps", 99),
        ("statuses", {"503": 100}),
        ("failed", 1),
        ("error_rate", 0.1),
    ],
)
def test_accounting(key, value):
    r = raw()
    r["measured"][key] = value
    with pytest.raises(ValueError):
        g.from_result(r, CTX)


@pytest.mark.parametrize(
    "r",
    [
        {},
        {"absolute": -1},
        {"unit": "s", "absolute": 10},
        {"relative": float("inf")},
        {"absolute": True},
        {"absolute": 101},
        {"absolute": 1, "required": False},
        {"absolute": 5, "tolerance": 1},
    ],
)
def test_bad_budget(r):
    with pytest.raises(ValueError):
        budget(error={"unit": "%", **r})


@pytest.mark.parametrize(
    "k,v",
    [
        ("concurrency", 3),
        ("requests", 90),
        ("endpoint_id", "other"),
        ("warmup", 1),
        ("seconds", 20),
        ("expected", [201]),
        ("rate", 5),
        ("timeout", 3),
        ("method", "POST"),
    ],
)
def test_different(k, v):
    a, b = sample(), sample()
    setattr(b.data.plan, k, v)
    result = g.evaluate(a, b, budget(p95=rule("p95", absolute=100)))
    assert (
        result["state"] == "incompatible" and "plan." + k in result["compatibility"]["differences"]
    )
    assert result["metrics"][0]["delta"] is None


def test_identity():
    a, b = sample(), sample()
    b.context.revision = "changed"
    assert g.compatibility(a, b)["compatible"]
    for key in ("environment", "dataset", "workload"):
        c = sample()
        setattr(c.context, key, "other")
        assert not g.compatibility(a, c)["compatible"]


@pytest.mark.parametrize(
    "k,old,new,threshold,tolerance,state",
    [
        ("p95", 9, 10, 11.11111111111111, 0, "failed"),
        ("p95", 9, 10, 11.111111111111112, 0, "passed"),
        ("p95", 10, 11, 10, 0, "passed"),
        ("p95", 10, 12, 10, 0, "failed"),
        ("p95", 10, 12, 10, 2, "passed"),
        ("p95", 0.1, 0.11, 10, 0, "passed"),
        ("p95", 10, 0, 0, 0, "passed"),
        ("p95", 0, 0, 0, 0, "passed"),
        ("p95", 0, 1, 1, 0, "inconclusive"),
        ("p95", 1e-310, 10, 0, 0, "inconclusive"),
        ("rps", 100, 50, 49, 0, "failed"),
        ("rps", 100, 50, 50, 0, "passed"),
        ("rps", 100, 200, 0, 0, "passed"),
        ("error", 0, 2, 1, 0, "failed"),
        ("error", 20, 21, 1, 0, "passed"),
    ],
)
def test_boundaries(k, old, new, threshold, tolerance, state):
    a, b = sample(), sample()
    for s, n in ((a, old), (b, new)):
        if k == "p95":
            s.data.latency = dict.fromkeys(g.TIMES, n)
        if k == "rps":
            s.data.elapsed = 100 / n
        if k == "error":
            s.data.failed = n
    r = g.evaluate(a, b, budget(**{k: rule(k, relative=threshold, tolerance=tolerance)}))
    assert r["state"] == state
    json.dumps(r, allow_nan=False)
    if not old:
        assert r["metrics"][0]["regression_pct"] is None


def test_hard_limits_and_optional():
    a, b = sample(), sample()
    b.data.latency = dict.fromkeys(g.TIMES, 11)
    policy = budget(
        p95=rule("p95", absolute=10, relative=50, tolerance=100),
        queries=rule("queries", absolute=2),
    )
    r = g.evaluate(a, b, policy)
    assert r["state"] == "failed" and r["missing"] == ["queries"]
    assert g.evaluate(a, a, policy)["state"] == "inconclusive"
    policy.rules["queries"].required = False
    assert g.evaluate(a, a, policy)["state"] == "passed"
    assert g.evaluate(a, b, budget(rps=rule("rps", absolute=101)))["state"] == "failed"


@pytest.mark.parametrize(
    "data", [b'{"x":1,"x":2}', b'{"x":NaN}', b"1e9999", b" " * (g.MAX_FILE + 1), b"{"]
)
def test_bad_import(data):
    with pytest.raises(ValueError):
        g.decode(data)


def test_api():
    app = FastAPI()
    app.include_router(router)
    app.state.benchmarks = SimpleNamespace(job=None)
    prefix = "/api/regressions/"
    with TestClient(app, base_url="http://localhost") as c:
        assert c.get(prefix + "capabilities").json()["max_bytes"] == g.MAX_FILE
        assert c.post(prefix + "create", json={}).status_code == 403
        c.headers["X-QueryFlight"] = "1"
        assert c.post(prefix + "validate", json={"path": "private-marker"}).status_code == 409
        assert c.post(prefix + "import", json={"v": "x" * g.MAX_FILE}).status_code == 413
        r = raw()
        r["body"] = "private-marker"
        s = c.post(prefix + "create", json=dict(context=CTX.model_dump(), result=r)).json()
        assert "private-marker" not in json.dumps(s)
        for action in ("validate", "import", "export"):
            assert c.post(prefix + action, json=s).json() == s
        policy = budget(error=rule("error", absolute=0)).model_dump()
        assert c.post(prefix + "budget", json=policy).json() == policy
        payload = dict(baseline=s, current=s, budget=policy)
        assert c.post(prefix + "preview", json=payload).json()["compatible"]
        report = c.post(prefix + "evaluate", json=payload).json()
        path = prefix + "reports/" + report["id"]
        assert c.get(path + "/export").json() == report
        c.post(prefix + "evaluate", json=payload)
        assert c.get(path).status_code == 404
        s["data"]["plan"]["headers"] = {"token": "private-marker"}
        invalid = c.post(prefix + "import", json=s)
        assert invalid.status_code == 409 and "private-marker" not in invalid.text
        assert (
            c.post(
                prefix + "create", json={"path": "/private", "context": CTX.model_dump()}
            ).status_code
            == 409
        )


def test_scale():
    plan = dict(
        id=str(uuid4()),
        candidate=None,
        primary="t",
        scales=[dict(requested=n, counts={"t": n}) for n in (10, 20)],
        schema_hash="s",
        generator="v",
        seed=1,
        distribution="uniform",
        query_fingerprint="f",
        parameters={},
        environment={},
        warmups=1,
        repetitions=3,
        trial_seconds=10,
    )
    rows = [
        dict(
            requested=n,
            cleanup=True,
            dataset=dict(schema_hash="s", actual={"t": n}, verified=True),
            baseline=dict(samples=[1, 3, 2], cost=42),
        )
        for n in (10, 20)
    ]
    r = dict(version="qf-scale-1", plan=plan, state="completed", cleanup=True, results=rows)
    a = g.from_result(r, CTX)
    assert a.data.metrics() == {"execution_ms": 2}
    plan["seed"] = 2
    assert not g.compatibility(a, g.from_result(r, CTX))["compatible"]
    assert not g.compatibility(sample(), a)["compatible"]
    r["cleanup"] = False
    with pytest.raises(ValueError):
        g.from_result(r, CTX)


@pytest.mark.parametrize("key", ["error", "timeout"])
def test_fractional_point_limits(key):
    a, b = sample(), sample()
    for s in (a, b):
        s.data.samples = s.data.plan.requests = 3
        s.data.statuses = {"200": 3}
    b.data.failed = b.data.timeouts = 1
    b.data.statuses = {"200": 2}
    for field in ("absolute", "relative"):
        policy = budget(**{key: rule(key, **{field: 33.333333333333336})})
        assert g.evaluate(a, b, policy)["state"] == "passed"
    # Difference between 2/3 and 1/3 is exactly 100/3 points.
    a.data.failed = a.data.timeouts = 1
    a.data.statuses = {"200": 2}
    b.data.failed = b.data.timeouts = 2
    b.data.statuses = {"200": 1}
    assert (
        g.evaluate(a, b, budget(**{key: rule(key, relative=33.33333333333333)}))["state"]
        == "failed"
    )


def test_throughput_uses_counts_before_display_rounding():
    a, b = sample(), sample()
    b.data.elapsed = 3
    policy = budget(rps=rule("rps", absolute=33.333333333333336))
    assert g.evaluate(a, b, policy)["state"] == "failed"


@pytest.mark.parametrize("raw_number", [b"0.1000000000000000001", b"1e-999"])
def test_lossy_import_fails_closed(raw_number):
    with pytest.raises(ValueError):
        g.decode(raw_number)


def test_large_artifact_and_method_identity():
    r = raw()
    r["plan"].update(requests=1000000, seconds=14400)
    r["measured"].update(
        scheduled=1000000,
        completed=1000000,
        successful=1000000,
        started=1000000,
        rps=1000000,
        statuses={"200": 1000000},
    )
    with pytest.raises(ValueError):
        g.from_result(r, CTX)
    r["methodology"] = g.LARGE_METHOD
    assert g.from_result(r, CTX).data.samples == 1000000
