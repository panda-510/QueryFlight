"""Pure-engine microbenchmark; synthetic zero-duration events, no SQL or HTTP execution.

Run from backend: .venv/bin/python scripts/benchmark_runtime_analysis.py
"""

import json
import platform
import statistics
import sys
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path
from time import perf_counter_ns

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.instrumentation.models import RequestTrace, SQLTrace  # noqa: E402
from app.instrumentation.sql import SQLNormalizer  # noqa: E402
from app.runtime_analysis import analyze  # noqa: E402


def fixture(count):
    normalizer = SQLNormalizer()
    statements = ["SELECT orders.id FROM orders"] + [
        "SELECT order_items.id FROM order_items WHERE order_id = :parameter"
    ] * (count - 1)
    queries = []
    for order, statement in enumerate(statements, 1):
        sql, fingerprint, fingerprint_version = normalizer.normalize(statement)
        queries.append(
            SQLTrace(
                trace_id="synthetic-benchmark",
                order=order,
                duration_ms=0,
                success=True,
                statement=sql,
                fingerprint=fingerprint,
                fingerprint_version=fingerprint_version,
            )
        )
    return RequestTrace(
        trace_id="synthetic-benchmark",
        method="GET",
        started_at=datetime(2026, 1, 1, tzinfo=UTC),
        route="/synthetic-benchmark",
        status_code=200,
        duration_ms=0,
        outcome="completed",
        queries=tuple(queries),
        dropped_queries=0,
    )


def main():
    results = []
    for count in [1, 6, 100]:
        trace = fixture(count)
        for _ in range(20):
            analyze(trace)
        samples = []
        for _ in range(200):
            start = perf_counter_ns()
            result = analyze(trace)
            samples.append((perf_counter_ns() - start) / 1_000_000)
            assert result.status == "complete"
        ordered = sorted(samples)
        results.append(
            {
                "events": count,
                "groups": len(result.groups),
                "findings": len(result.findings),
                "p50_ms": statistics.median(samples),
                "p95_ms": ordered[189],
                "minimum_ms": min(samples),
                "maximum_ms": max(samples),
                "samples_ms": samples,
            }
        )
    print(
        json.dumps(
            {
                "experiment": (
                    "Day 5 pure post-capture analysis; not application latency or capture overhead"
                ),
                "python": platform.python_version(),
                "os": platform.system(),
                "architecture": platform.machine(),
                "sqlglot": version("sqlglot"),
                "pydantic": version("pydantic"),
                "warmup_per_case": 20,
                "samples_per_case": 200,
                "concurrency": 1,
                "dataset": (
                    "Synthetic immutable traces with zero SQL durations; prepared before timing"
                ),
                "timed": (
                    "Grouping, bounded structural parsing and finding construction; "
                    "no response serialization"
                ),
                "excluded": (
                    "Database, HTTP, instrumentation, SQL normalization, frontend; "
                    "no timing CI gate"
                ),
                "cache": "No persistent analysis cache; process warmup only",
                "results": results,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
