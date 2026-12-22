"""Run only against an isolated Compose demo project. No production credentials."""

import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import httpx

policy = Path(sys.argv[1])
out = Path(sys.argv[2])
out.mkdir(exist_ok=False, parents=True)
api = httpx.Client(
    base_url=os.getenv("QF_SERVICE", "http://127.0.0.1:8000"),
    trust_env=False,
    headers={"X-QueryFlight": "1"},
)


def cli(*args, code=0):
    result = subprocess.run(
        ["./queryflight", *map(str, args)], capture_output=True, text=True, timeout=55
    )
    if result.returncode != code:
        raise RuntimeError(f"{args[0]} expected {code}, got {result.returncode}")
    return result.stdout


def store(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n")


def fixture(regressed):
    subprocess.run(
        [
            "docker",
            "compose",
            "--profile",
            "api-demo",
            "up",
            "--wait",
            "--wait-timeout",
            "60",
            "--no-deps",
            "api-fixture",
        ],
        env=dict(os.environ, FIXTURE_REGRESSED=str(int(regressed))),
        check=True,
        timeout=80,
    )


def gate(label, base, current, budget, code, *args):
    file = out / (label + ".json")
    summary = out / (label + ".md")
    result = json.loads(
        cli(
            "--json",
            "gate",
            base,
            current,
            budget,
            *args,
            "--out",
            file,
            "--summary",
            summary,
            code=code,
        )
    )
    assert result == json.loads(file.read_text()) and result["state"] == (
        "passed" if not code else "failed"
    )
    print(
        label,
        result["state"],
        "exit",
        code,
        [(r["metric"], r["current"]) for r in result["metrics"]],
        flush=True,
    )
    return result


def exercise(tmp):
    base = policy / "baseline.json"
    budget = policy / "budget.json"
    sql = policy / "sql.json"
    cli("baseline", "validate", base)
    cli("budget", "validate", budget)
    cli("budget", "validate", sql)
    for label, code in [("healthy", 0), ("regressed", 5), ("corrected", 0)]:
        if label != "healthy":
            fixture(code == 5)
        raw = out / (label + "-http.json")
        cli("--json", "benchmark", policy / "workload.json", "--out", raw)
        labels = [
            "--workload",
            "fixture-get-v1",
            "--dataset",
            "empty-v1",
            "--environment",
            "compose-test",
            "--revision",
            label,
        ]
        result = gate(label, base, raw, budget, code, *labels)
        assert result["current"]["data"]["statuses"] == {("503" if code else "200"): 100}
        if label == "healthy":
            f = tmp / "baseline.json"
            cli("baseline", "create", raw, *labels, "--out", f)
            cli("baseline", "create", raw, *labels, "--out", f, code=2)
            cli("baseline", "create", raw, *labels, "--out", f, "--replace")
            assert "passed" in cli("compare", base, f, budget)
            cli("gate", base, f, sql, code=6)
            cli(
                "gate",
                base,
                raw,
                budget,
                *[v if v != "empty-v1" else "other" for v in labels],
                code=6,
            )
            store(tmp / "invalid", {"token": "private-test-value"})
            assert "private-test-value" not in cli("budget", "validate", tmp / "invalid", code=2)
    print(
        "CLI checks passed, including protected replacement, incompatible and missing measurements"
    )
    reference = None
    for label, mode, code in [
        ("reference", "eager", 0),
        ("healthy", "eager", 0),
        ("regressed", "lazy", 5),
        ("corrected", "eager", 0),
    ]:
        response = api.get("/api/runtime-demo/orders-" + mode).raise_for_status().json()
        if reference is None:
            reference = response["orders"]
        assert response["orders"] == reference and len(reference) == 5
        body = dict(
            trace=response["trace_id"],
            context=dict(
                workload="orders-five",
                dataset="seed-v1",
                environment="compose-test",
                revision=label,
            ),
        )
        sample = api.post("/api/regressions/create", json=body).raise_for_status().json()
        assert sample["data"]["queries"] == (6 if code else 2)
        if label == "reference":
            ref = tmp / "sql-base"
            store(ref, sample)
            continue
        store(tmp / "current", sample)
        gate("sql-" + label, ref, tmp / "current", sql, code)
    print("Equivalent five-order payloads verified")


with TemporaryDirectory() as folder, api:
    exercise(Path(folder))
