from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.config import Settings
from app.explorer import router
from app.instrumentation import MemoryCollector
from app.instrumentation.models import RequestTrace, SourceLocation, SQLTrace
from app.instrumentation.sql import SQLNormalizer
from app.runtime_analysis import DetectionConfig, analyze

PARENT = "SELECT orders.id, orders.status FROM orders ORDER BY orders.id LIMIT :parameter"
CHILD = "SELECT order_items.id FROM order_items WHERE :parameter = order_items.order_id"


def make_trace(statements=(), durations=None, failures=(), **updates):
    identifier = uuid4().hex
    normalizer = SQLNormalizer()
    events = []
    for index, statement in enumerate(statements):
        normalized = normalizer.normalize(statement) if statement else (None, None, None)
        events.append(
            SQLTrace(
                trace_id=identifier,
                order=index + 1,
                duration_ms=durations[index] if durations else 1,
                success=index not in failures,
                statement=normalized[0],
                fingerprint=normalized[1],
                fingerprint_version=normalized[2],
            )
        )
    return RequestTrace(
        trace_id=identifier,
        method="GET",
        started_at=datetime(2026, 1, 1, tzinfo=UTC),
        route="/synthetic",
        status_code=200,
        duration_ms=20,
        outcome="completed",
        queries=tuple(events),
        dropped_queries=0,
    ).model_copy(update=updates)


def categories(result):
    return [f.category for f in result.findings]


def test_group_statistics_versions_and_sources():
    trace = make_trace([CHILD, "SELECT 1", CHILD, CHILD], [1, 4, 3, 2], failures=[2])
    source = SourceLocation(file="demo.py", line=12, function="read")
    trace = trace.model_copy(
        update={"queries": tuple(q.model_copy(update={"source": source}) for q in trace.queries)}
    )
    result = analyze(trace)
    group = result.groups[0]
    assert group.execution_count == 3
    assert (group.successful_count, group.failed_count) == (2, 1)
    assert (group.minimum_ms, group.maximum_ms, group.mean_ms, group.cumulative_ms) == (1, 3, 2, 6)
    assert group.sql_duration_share == 0.6
    assert group.event_orders == [1, 3, 4] and (group.first_order, group.last_order) == (1, 4)
    assert group.sources == [source]
    different_version = trace.queries[-1].model_copy(update={"fingerprint_version": "other"})
    changed = trace.model_copy(update={"queries": (*trace.queries[:-1], different_version)})
    assert len(analyze(changed).groups) == 3
    assert categories(result) == ["repeated_query"]


def test_nplus_requires_structure_and_preserves_original():
    trace = make_trace([PARENT, CHILD, CHILD, CHILD])
    original = trace.model_dump_json()
    result = analyze(trace)
    assert categories(result) == ["potential_nplus1"]
    finding = result.findings[0]
    assert finding.confidence == "medium" and finding.event_orders == [2, 3, 4]
    assert finding.signals == ["repetition", "potential_nplus1"]
    assert finding.fingerprint == trace.queries[1].fingerprint
    assert "not a proven defect" in finding.description
    assert any("unavailable" in s for s in finding.limitations)
    assert result == analyze(trace)
    assert trace.model_dump_json() == original


@pytest.mark.parametrize(
    "statements",
    [
        [CHILD] * 4,
        ["SELECT 1"] * 4,
        [PARENT] + ["SELECT id FROM orders WHERE id = :parameter"] * 3,
        [PARENT] + ["SELECT id FROM products WHERE id = :parameter"] * 3,
        [PARENT] + ["INSERT INTO order_items (order_id) VALUES (:parameter)"] * 3,
        [PARENT] + ["UPDATE order_items SET quantity = :parameter WHERE order_id = :parameter"] * 3,
        [PARENT] + ["DELETE FROM order_items WHERE order_id = :parameter"] * 3,
        [PARENT] + ["SELECT id FROM order_items WHERE order_id IN (:parameter, :parameter)"] * 3,
        [PARENT] + ["SELECT id FROM other.order_items WHERE order_id = :parameter"] * 3,
        ["SELECT count(id) FROM orders"] + [CHILD] * 3,
        ["SELECT id FROM orders WHERE id = :parameter"] + [CHILD] * 3,
    ],
)
def test_repetition_is_not_sufficient_nplus_evidence(statements):
    result = analyze(make_trace(statements))
    assert "potential_nplus1" not in categories(result)
    assert "repeated_query" in categories(result)


def test_failed_retries_do_not_claim_nplus():
    result = analyze(make_trace([PARENT] + [CHILD] * 3, failures=[1]))
    assert categories(result) == ["repeated_query"]
    assert result.findings[0].observed["failed_count"] == 1


@pytest.mark.parametrize(
    "statement",
    ["BEGIN", "COMMIT", "SET search_path TO public", "SELECT oid FROM pg_catalog.pg_type"],
)
def test_transaction_and_initialization_suppression(statement):
    trace = make_trace([statement] * 3)
    # Unsupported statements may lack a fingerprint; no repeat evidence is then inferred.
    result = analyze(trace)
    assert not result.findings
    assert not any(f.category == "potential_nplus1" for f in result.findings)


def test_slow_and_cumulative_inclusive_boundaries_and_failure():
    config = DetectionConfig(slow_ms=10, cumulative_ms=20)
    trace = make_trace(["SELECT 1"] * 3, [9, 9, 2])
    result = analyze(trace, config)
    assert categories(result) == ["high_cumulative_cost"]
    assert result.findings[0].observed["cumulative_ms"] == 20
    assert result.findings[0].thresholds["cumulative_ms"] == 20
    assert not analyze(make_trace(["SELECT 1"], [9.999]), config).findings
    slow = analyze(make_trace(["SELECT 1"], [10], failures=[0]), config).findings[0]
    assert slow.category == "slow_execution" and slow.title == "Slow failed SQL execution"
    assert slow.observed["duration_ms"] == slow.thresholds["slow_ms"] == 10
    assert slow.confidence == "high" and slow.severity == "medium"


def test_nplus_merges_cumulative_and_repetition_evidence():
    result = analyze(make_trace([PARENT] + [CHILD] * 3, [1, 20, 20, 20]))
    assert categories(result) == ["potential_nplus1"]
    assert result.findings[0].signals == ["repetition", "high_cumulative_cost", "potential_nplus1"]
    assert result.findings[0].severity == "medium"


def test_multiple_groups_zero_durations_and_missing_sql():
    trace = make_trace(["SELECT 1"] * 3 + [CHILD] * 3, [0] * 6)
    result = analyze(trace)
    assert len(result.groups) == len(result.findings) == 2
    assert all(g.sql_duration_share is None and g.mean_ms == 0 for g in result.groups)
    missing = analyze(make_trace([None] * 3))
    assert missing.status == "partial" and missing.ungrouped_events == 3
    assert len(missing.groups) == 3 and missing.findings == []
    assert all(g.sources == [] for g in result.groups)


def test_empty_healthy_and_count_boundary():
    assert analyze(make_trace()).status == "complete"
    assert analyze(make_trace()).groups == []
    for statements in [["SELECT 1"], [PARENT, CHILD, CHILD]]:
        assert analyze(make_trace(statements)).findings == []
    assert categories(analyze(make_trace([PARENT] + [CHILD] * 3))) == ["potential_nplus1"]


def test_truncation_and_finding_bounds():
    result = analyze(
        make_trace(["SELECT 1"] * 105, [100] * 105, dropped_queries=2),
        DetectionConfig(max_findings=2),
    )
    assert result.status == "partial" and result.analyzed_events == 100
    assert result.finding_count == len(result.findings) == 2
    assert result.omitted_findings == 99
    assert len(result.groups[0].event_orders) == 100
    assert len(result.model_dump_json()) < 100_000


def test_structural_budget_is_bounded():
    statements = [f"SELECT id FROM table_{i} WHERE key_id = :parameter" for i in range(25)]
    trace = make_trace([s for s in statements for _ in range(3)])
    result = analyze(trace, DetectionConfig(max_findings=100))
    assert result.status == "partial"
    assert any("budget" in reason for reason in result.incomplete_reasons)
    assert len(result.findings) == 25


def test_cross_request_rejection_and_concurrent_purity():
    traces = [make_trace([PARENT] + [CHILD] * 3) for _ in range(12)]
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(analyze, traces))
    assert len({r.findings[0].finding_id for r in results}) == 12
    assert all(r.trace_id == t.trace_id for r, t in zip(results, traces, strict=True))
    foreign = traces[0].model_copy(update={"queries": traces[1].queries})
    assert analyze(foreign).status == "unavailable"


@pytest.mark.parametrize(
    "values",
    [
        {"repeat_min": 1},
        {"nplus_min": 2},
        {"repeat_min": 4},
        {"slow_ms": 0},
        {"slow_ms": float("nan")},
        {"cumulative_ms": -1},
        {"cumulative_ms": 600001},
        {"max_findings": 101},
        {"max_findings": 0},
    ],
)
def test_invalid_thresholds(values):
    with pytest.raises(ValidationError):
        DetectionConfig(**values)


def test_environment_thresholds(monkeypatch):
    monkeypatch.setenv("RUNTIME_ANALYSIS__SLOW_MS", "42")
    assert Settings(postgres_password="synthetic-test-only").runtime_analysis.slow_ms == 42


def test_privacy_and_analysis_failure(monkeypatch):
    trace = make_trace(["SELECT 'synthetic-secret-xyz', 827182"] * 3)
    result = analyze(trace)
    serialized = result.model_dump_json()
    assert "synthetic-secret-xyz" not in serialized and "827182" not in serialized
    assert "parameter_hash" not in serialized and "savings" not in result.findings[0].observed

    def fail(*args):
        raise ValueError("private parser contents")

    monkeypatch.setattr("app.runtime_analysis.engine.read_shape", fail)
    assert "private parser contents" not in analyze(trace).model_dump_json()
    monkeypatch.setattr("app.runtime_analysis.engine._analyze", fail)
    assert analyze(trace).status == "unavailable"
    assert "private parser contents" not in analyze(trace).model_dump_json()


def test_detail_contract_no_analysis_on_list_or_recursion(monkeypatch):
    app = FastAPI()
    app.state.trace_collector = MemoryCollector()
    app.state.explorer_settings = Settings(postgres_password="synthetic-test-only")
    app.include_router(router)
    trace = make_trace([PARENT] + [CHILD] * 3)
    app.state.trace_collector.request_completed(trace)
    calls = []

    def observed(trace, config):
        calls.append(trace.trace_id)
        return analyze(trace, config)

    monkeypatch.setattr("app.explorer.analyze", observed)
    with TestClient(app) as client:
        assert "analysis" not in client.get("/api/traces").json()["items"][0]
        assert not calls
        response = client.get("/api/traces/" + trace.trace_id)
        assert response.status_code == 200
        assert response.json()["analysis"]["findings"][0]["category"] == "potential_nplus1"
        assert calls == [trace.trace_id]
        assert len(app.state.trace_collector.snapshot()) == 1


def test_psycopg_typed_parameter_lookup():
    child = (
        "SELECT order_items.id FROM order_items WHERE %(param_1)s::INTEGER = order_items.order_id"
    )
    result = analyze(make_trace([PARENT] + [child] * 3))
    assert categories(result) == ["potential_nplus1"]
