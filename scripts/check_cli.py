"""Run from repository root against a dedicated QueryFlight + api-demo project."""

import json
import os
import signal
import subprocess
import tempfile
from pathlib import Path

ORIGIN = "http://api-fixture:9090"


def cli(*args, code=0, stdin=None):
    proc = subprocess.run(
        ["./queryflight", *args],
        check=False,
        text=True,
        capture_output=True,
        input=stdin,
        timeout=15,
        env={**os.environ, "QF_INPUT_FIXTURE": "synthetic"},
    )
    assert proc.returncode == code, (args[0], proc.returncode)
    assert "synthetic" not in proc.stdout + proc.stderr
    return proc.stdout


def verify(folder):
    assert "benchmark" in cli("--help")
    assert "queryflight" in cli("--version")
    assert "ok" in cli("status")
    assert "fingerprint" in json.loads(cli("--json", "analyze", stdin="SELECT 1"))
    cli("--service", "http://127.0.0.1:1", "status", code=3)
    cli("benchmark", "--url", "file:///invalid", code=2)
    cli("benchmark", "--url", ORIGIN + "/ok", "--requests", "10001", code=2)
    large = json.loads(
        cli(
            "--json",
            "benchmark",
            "--url",
            ORIGIN + "/ok",
            "--requests",
            "1000000",
            "--seconds",
            "14400",
            "--rate",
            "200",
            "--preview",
        )
    )
    assert large["confirmation_required"] and large["requests"] == 1000000
    cfg = folder / "input.json"
    cfg.write_text(
        json.dumps(
            {
                "endpoint": {
                    "id": "demo",
                    "name": "Demo",
                    "method": "POST",
                    "url": ORIGIN + "/items/{id}",
                    "path": {"id": "7"},
                    "query": {"page": "2"},
                    "headers": {"X-Case": "ok"},
                    "body": '{"item":7}',
                    "expected": [201],
                    "auth": {"kind": "bearer", "value": {"env": "QF_INPUT_FIXTURE"}},
                },
                "requests": 5,
                "concurrency": 2,
            }
        )
    )
    cli("benchmark", cfg, code=2)
    cli("benchmark", cfg, "--base-url", "http://other.invalid", "--preview", code=2)
    assert "eligible" in cli("benchmark", cfg, "--preview")
    data = json.loads(cli("--json", "benchmark", cfg, "--confirm"))
    assert data["measured"]["successful"] == 5
    out = folder / "report.json"
    assert "5 completed" in cli("results", data["id"], "--out", out)
    assert data == json.loads(out.read_text()) and "synthetic" not in out.read_text()
    cfg.write_text(
        json.dumps(
            {
                "endpoints": [
                    {"id": "other", "name": "Other", "url": "http://other.invalid/bad"},
                    {
                        "id": "selected",
                        "name": "Chosen",
                        "url": "http://example.invalid/ok",
                    },
                ]
            }
        )
    )
    chosen = json.loads(
        cli(
            "--json",
            "benchmark",
            cfg,
            "--endpoint-id",
            "selected",
            "--base-url",
            ORIGIN,
            "--requests",
            "1",
            "--concurrency",
            "1",
        )
    )
    assert chosen["measured"]["successful"] == 1 and chosen["plan"]["endpoint_id"] == "selected"
    delayed = {
        "endpoint": {
            "id": "slow",
            "name": "Delayed",
            "url": ORIGIN + "/ok",
            "query": {"ms": "300"},
        },
        "requests": 30,
        "concurrency": 1,
        "seconds": 0.1,
    }
    cfg.write_text(json.dumps(delayed))
    assert json.loads(cli("--json", "benchmark", cfg, code=4))["reason"] == "deadline"
    delayed["seconds"] = 25
    cfg.write_text(json.dumps(delayed))
    job = json.loads(cli("--json", "benchmark", cfg, "--detach"))
    cli("cancel", job["id"])
    assert json.loads(cli("--json", "results", job["id"], code=130))["state"] == "cancelled"
    proc = subprocess.Popen(
        ["./queryflight", "benchmark", str(cfg)],
        stderr=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
    )
    key = proc.stderr.readline().split()[0]
    proc.send_signal(signal.SIGINT)
    assert proc.wait(timeout=6) == 130
    result = json.loads(cli("--json", "results", key, code=130))
    assert result["state"] == "cancelled" and result["measured"]["in_flight"] == 0
    assert "1 completed" in cli(
        "benchmark", "--url", ORIGIN + "/ok", "--requests", "1", "--concurrency", "1"
    )
    print(
        "CLI verified: help, version, readiness, analysis, validation, auth, exports, deadline, "
        "cancel, SIGINT, reuse and exit codes 0/2/3/4/130."
    )


def stats():
    cmd = [
        "docker",
        "compose",
        "-p",
        os.environ["COMPOSE_PROJECT_NAME"],
        "--profile",
        "api-demo",
        "exec",
        "-T",
        "api-fixture",
        "python",
        "-c",
        "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:9090/stats').read().decode())",
    ]
    return json.loads(subprocess.check_output(cmd, timeout=10))


def checkpoint(folder, destination):
    runs = []
    for count, workers in [(100, 1), (1000, 10)]:
        before = stats()
        assert before["live"] == 0
        result = json.loads(
            cli(
                "--json",
                "benchmark",
                "--url",
                ORIGIN + "/ok",
                "--requests",
                str(count),
                "--concurrency",
                str(workers),
                *(("--confirm",) if count == 1000 else ()),
            )
        )
        after = stats()
        m = result["measured"]
        assert (
            after["started"] - before["started"]
            == after["completed"] - before["completed"]
            == count
        )
        assert (
            m["successful"] == m["completed"] == count
            and m["peak"] <= workers
            and not after["live"]
        )
        assert sum(w["count"] for w in m["series"]) == count
        assert abs(m["rps"] - count / m["elapsed"]) < 1e-6
        print(count, m["peak"], m["elapsed"], m["rps"], m["latency_ms"], m["errors"])
        runs.append({"before": before, "after": after, "result": result})
    with destination.open("x") as out:
        json.dump(
            {
                "fixture": "GET /ok, no artificial delay, HTTP/1.1, 0.5 CPU, 128 MiB",
                "note": "Target peak is cumulative since fixture startup.",
                "runs": runs,
            },
            out,
            indent=2,
        )
        out.write("\n")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as temp:
        if os.getenv("QF_CHECKPOINT"):
            checkpoint(Path(temp), Path(os.environ["QF_CHECKPOINT"]))
        else:
            verify(Path(temp))
