"""Thin CLI for the loopback QueryFlight service."""

import argparse
import json
import os
import re
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit
from uuid import UUID

import httpx

import gate_cli
from app.http_target import JSON_SEQUENCE_HELP

API = "/api/benchmarks"


def parse():
    p = argparse.ArgumentParser(prog="queryflight", description="Local QueryFlight client")
    p.add_argument("--version", action="version", version="queryflight 0.1.0")
    p.add_argument(
        "--service",
        default=os.getenv("QF_SERVICE", "http://127.0.0.1:8000"),
        help="Loopback service URL",
    )
    p.add_argument("--json", action="store_true", help="Print machine-readable output")
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("status", help="Service readiness")
    sub.add_parser("analyze", help="Read SQL from stdin for static analysis")
    b = sub.add_parser("benchmark", help="Benchmark a registered test application")
    b.add_argument(
        "config", nargs="?", type=Path, help="JSON workload with QF_INPUT_ environment references"
    )
    b.add_argument("--url", help="Non-secret URL for a simple GET")
    b.add_argument("--endpoint-id", help="Select one definition from a JSON endpoints list")
    b.add_argument("--base-url", help="Override the registered origin of the chosen definition")
    b.add_argument("--requests", type=int)
    b.add_argument("--concurrency", type=int)
    b.add_argument("--seconds", type=float, help="Overall deadline including warm-up (max 14400)")
    b.add_argument("--rate", type=float, help="Maximum starts per second (0.1 to 500)")
    b.add_argument(
        "--confirm", action="store_true", help="Accept writes or 1,000+ requests including warm-ups"
    )
    b.add_argument("--detach", action="store_true", help="Return a job ID immediately")
    b.add_argument("--preview", action="store_true", help="Validate without starting")
    b.add_argument("--out", type=Path)
    for cmd in ("results", "cancel"):
        q = sub.add_parser(cmd, help="Fetch a run" if cmd == "results" else "Cancel an HTTP run")
        q.add_argument("id", type=UUID)
        if cmd == "results":
            q.add_argument("--simulation", action="store_true")
            q.add_argument("--out", type=Path)
    gate_cli.register(sub)
    return p.parse_args()


def expand(obj):
    if isinstance(obj, dict):
        if (
            set(obj) == {"env"}
            and isinstance(obj["env"], str)
            and re.fullmatch("QF_INPUT_[A-Z0-9_]+", obj["env"])
        ):
            return os.environ[obj["env"]]
        return {k: expand(v) for k, v in obj.items()}
    return [expand(v) for v in obj] if isinstance(obj, list) else obj


def call(client, path, body=None):
    r = client.get(path) if body is None else client.post(path, json=body)
    r.raise_for_status()
    return r.json()


def run(a, c):
    if a.command == "status":
        return call(c, "/api/health/ready")
    if a.command == "analyze":
        return call(c, "/api/analysis/sql", {"sql": sys.stdin.read(32001)})
    if a.command == "results":
        return call(c, ("/api/simulations" if a.simulation else API) + "/" + str(a.id) + "/export")
    if a.command == "cancel":
        return call(c, f"{API}/{a.id}/cancel", {})
    if bool(a.url) == bool(a.config):
        raise ValueError
    if a.config:
        with a.config.open("rb") as f:
            data = f.read(65537)
        if len(data) > 65536:
            raise ValueError
        config = json.loads(data)
        if not isinstance(config, dict):
            raise ValueError
        if a.endpoint_id:
            choices = config.pop("endpoints")
            if not isinstance(choices, list) or "endpoint" in config:
                raise ValueError
            [config["endpoint"]] = [
                e for e in choices if isinstance(e, dict) and e.get("id") == a.endpoint_id
            ]
        endpoint = config["endpoint"]
        if not isinstance(endpoint, dict):
            raise ValueError
        if a.base_url:
            if not re.fullmatch(r"https?://[a-z0-9.-]+(:[0-9]+)?", a.base_url):
                raise ValueError
            if any(endpoint.get(k) for k in ("auth", "headers", "query", "body", "path")):
                raise ValueError  # Never carry private inputs to another origin.
            original = urlsplit(endpoint["url"])
            if (
                original.scheme not in ("http", "https")
                or original.query
                or original.fragment
                or original.username is not None
            ):
                raise ValueError
            endpoint["url"] = a.base_url + (original.path or "/")
        for k in ("concurrency", "requests"):
            if getattr(a, k) is not None:
                config[k] = getattr(a, k)
        for field in ("auth", "headers", "path", "query", "body"):
            if field in endpoint:
                endpoint[field] = expand(endpoint[field])
    else:
        if a.endpoint_id or a.base_url:
            raise ValueError
        config = dict(
            endpoint=dict(id="manual", name="Manual", url=a.url),
            requests=a.requests if a.requests is not None else 100,
            concurrency=a.concurrency if a.concurrency is not None else 5,
        )
    for field in ("rate", "seconds"):
        if getattr(a, field) is not None:
            config[field] = getattr(a, field)
    plan = call(c, API + "/preview", config)
    if a.preview:
        return plan
    if plan["confirmation_required"] and not a.confirm:
        print(
            "Writes or high volume require --confirm. Target changes cannot be undone.",
            file=sys.stderr,
        )
        raise ValueError
    path = API + "/" + str(UUID(plan["id"]))
    try:
        result = call(c, path + "/start", {"confirm": a.confirm})
        if a.detach:
            return result
        while result["state"] not in ("completed", "cancelled", "failed"):
            if not a.json:
                print(
                    result["id"],
                    result["state"],
                    result["measured"]["completed"],
                    "completed",
                    file=sys.stderr,
                )
            time.sleep(1 if result["plan"]["requests"] > 10000 else 0.25)
            result = call(c, path)
        return result
    except KeyboardInterrupt:
        call(c, path + "/cancel", {})
        raise


def main():
    a = parse()
    try:
        if a.command in ("gate", "compare", "budget", "baseline"):
            return gate_cli.run(a)
        if not re.fullmatch(r"https?://(127\.0\.0\.1|localhost|\[::1\])(:\d{1,5})?", a.service):
            raise ValueError
        with httpx.Client(
            headers={"X-QueryFlight": "1"}, base_url=a.service, trust_env=False, timeout=10
        ) as c:
            result = run(a, c)
        data = json.dumps(result, indent=None if a.json else 2)
        if getattr(a, "out", None):
            with a.out.open("x") as f:
                f.write(data + "\n")
        if not a.json and "measured" in result:
            m = result["measured"]
            print(
                result["id"], result["state"], m["completed"], "completed,", m["failed"], "failed"
            )
            print(
                "Requests/s",
                m["rps"],
                "Goodput/s",
                m.get("goodput"),
                "HTTP 429",
                m["statuses"].get("429", 0),
            )
            print("Latency (ms)", m["latency_ms"], result["methodology"])
        else:
            print(data)
        if a.command != "cancel" and result.get("state") in ("cancelled", "cancelling"):
            return 130
        return 4 if result.get("state") in ("failed", "recovery required") else 0
    except KeyboardInterrupt:
        return 130
    except httpx.HTTPStatusError as e:
        # Only print trusted local guidance. Never echo a service error or private body.
        if e.response.status_code == 409 and len(e.response.content) < 512:
            try:
                if e.response.json() == {"message": JSON_SEQUENCE_HELP}:
                    print(JSON_SEQUENCE_HELP, file=sys.stderr)
                    return 2
            except ValueError:
                pass
        print(
            "Service rejected request. Check configuration, authorization and active job.",
            file=sys.stderr,
        )
        return 2 if e.response.status_code < 500 else 3
    except httpx.HTTPError:
        print("QueryFlight service unavailable.", file=sys.stderr)
        return 3
    except (
        ArithmeticError,
        AttributeError,
        ValueError,
        KeyError,
        OSError,
        TypeError,
        RecursionError,
        httpx.InvalidURL,
    ):
        print("Check file, environment references, options and output path.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
