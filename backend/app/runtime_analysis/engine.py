"""Bounded post-capture heuristics. No parameter access, SQL execution or external I/O."""

from hashlib import sha256
from math import fsum, isfinite

from sqlglot import exp

from app.analysis.parser import parse_sql
from app.instrumentation.models import RequestTrace
from app.runtime_analysis.models import DetectionConfig, QueryGroup, RuntimeAnalysis, RuntimeFinding

VERSION = "qf-runtime-rules-v1"
MAX_EVENTS = 100
MAX_PARSE_GROUPS = 16
MAX_PARSE_CHARS = 32768
PRIVACY_LIMITS = [
    "Parameter values and equality, returned rows and application loop intent are unavailable.",
    "Identical fingerprints do not establish identical inputs, results or redundant work.",
    "Intentional batching, independent operations and retries may produce similar patterns.",
    "Cumulative cursor durations may overlap; they are not exclusive wall time or latency savings.",
]


def identity(*parts: str) -> str:
    # Stable result identity only; this does not replace SQL fingerprints or track parameters.
    return sha256("\n".join((VERSION, *parts)).encode()).hexdigest()[:24]


def read_shape(statement: str):
    tree = parse_sql(statement)
    if not isinstance(tree, exp.Select):
        return None
    if any(tree.args.get(k) for k in ("with_", "joins", "group", "having", "distinct", "locks")):
        return None
    if len(list(tree.find_all(exp.Select))) != 1 or tree.find(exp.AggFunc):
        return None
    tables = list(tree.find_all(exp.Table))
    if len(tables) != 1:
        return None
    table = tables[0]
    if table.db.lower() in {"pg_catalog", "information_schema"} or table.name.startswith("pg_"):
        return {"system": True}
    projections = {
        c.name.lower() for projection in tree.expressions for c in projection.find_all(exp.Column)
    }
    lookup = None
    where = tree.args.get("where")
    if where and isinstance(where.this, exp.EQ):
        left, right = where.this.this, where.this.expression
        if isinstance(right, exp.Column):
            left, right = right, left
        while isinstance(right, exp.Cast):
            right = right.this
        if isinstance(left, exp.Column) and isinstance(right, (exp.Placeholder, exp.Parameter)):
            lookup = left.name.lower()
    return {
        "system": False,
        "table": table.name.lower(),
        "namespace": (table.catalog.lower(), table.db.lower()),
        "collection": where is None and "id" in projections,
        "lookup": lookup,
    }


def analyze(trace: RequestTrace, config: DetectionConfig | None = None) -> RuntimeAnalysis:
    config = config or DetectionConfig()
    try:
        return _analyze(trace, config)
    except Exception:
        # Do not disclose SQL/parser/exception contents or interfere with trace retrieval.
        return RuntimeAnalysis(
            engine_version=VERSION,
            trace_id=trace.trace_id,
            status="unavailable",
            thresholds=config,
            incomplete_reasons=[
                "Runtime analysis could not be completed safely. Captured events remain available."
            ],
        )


def _analyze(trace: RequestTrace, config: DetectionConfig) -> RuntimeAnalysis:
    events = sorted(trace.queries[:MAX_EVENTS], key=lambda q: q.order)
    if any(
        q.trace_id != trace.trace_id or not isfinite(q.duration_ms) or q.duration_ms < 0
        for q in events
    ):
        raise ValueError("Invalid event ownership or duration")
    if len({q.order for q in events}) != len(events):
        raise ValueError("Ambiguous event ordering")
    reasons = []
    if trace.dropped_queries or len(trace.queries) > MAX_EVENTS:
        reasons.append(
            "Trace is truncated; analysis uses only retained events within the 100-event bound."
        )
    buckets = {}
    for q in events:
        key = (
            (q.fingerprint_version, q.fingerprint)
            if q.fingerprint and q.fingerprint_version
            else (None, str(q.order))
        )
        buckets.setdefault(key, []).append(q)
    total = fsum(q.duration_ms for q in events)
    groups = []
    members = {}
    ungrouped = 0
    for key, queries in buckets.items():
        first = queries[0]
        known = bool(first.fingerprint and first.fingerprint_version)
        if not known:
            ungrouped += len(queries)
        values = [q.duration_ms for q in queries]
        duration = fsum(values)
        sources = {
            (q.source.file, q.source.line, q.source.function): q.source for q in queries if q.source
        }
        group = QueryGroup(
            group_id=identity(trace.trace_id, *[str(x) for x in key]),
            fingerprint=first.fingerprint if known else None,
            fingerprint_version=first.fingerprint_version if known else None,
            representative_order=next((q.order for q in queries if q.statement is not None), None),
            execution_count=len(queries),
            successful_count=sum(q.success for q in queries),
            failed_count=sum(not q.success for q in queries),
            cumulative_ms=duration,
            minimum_ms=min(values),
            maximum_ms=max(values),
            mean_ms=duration / len(values),
            sql_duration_share=duration / total if total > 0 else None,
            first_order=first.order,
            last_order=queries[-1].order,
            event_orders=[q.order for q in queries],
            sources=[sources[k] for k in sorted(sources)],
        )
        groups.append(group)
        members[group.group_id] = queries
    if ungrouped:
        reasons.append(
            "Some events lack a versioned fingerprint and remain separate; repetition "
            "cannot be established for them."
        )
    if any(q.statement is None for q in events):
        reasons.append("Some sanitized SQL is unavailable; structural evidence is incomplete.")
    parsed = {}
    parse_chars = 0

    def shape(statement):
        nonlocal parse_chars
        if not statement:
            reasons.append(
                "Some SQL representations are unavailable; structural evidence is incomplete."
            )
            return None
        if statement in parsed:
            return parsed[statement]
        if (
            len(statement) > 4096
            or len(parsed) >= MAX_PARSE_GROUPS
            or parse_chars + len(statement) > MAX_PARSE_CHARS
        ):
            reasons.append(
                "Structural parsing budget reached; grouping and duration rules still use "
                "retained events."
            )
            return None
        parse_chars += len(statement)
        try:
            parsed[statement] = read_shape(statement)
        except Exception:
            parsed[statement] = None
            reasons.append(
                "A sanitized statement could not be structurally analyzed; no raw SQL "
                "fallback was used."
            )
        return parsed[statement]

    parent = (
        shape(events[0].statement)
        if events and any(g.execution_count >= config.nplus_min for g in groups)
        else None
    )
    findings = []

    def finding(
        group,
        category,
        rule,
        title,
        description,
        orders,
        metrics,
        thresholds,
        evidence,
        recommendation,
        confidence="low",
        signals=None,
    ):
        findings.append(
            RuntimeFinding(
                finding_id=identity(
                    trace.trace_id, rule, group.group_id, ",".join(map(str, orders))
                ),
                rule_id=rule,
                rule_version=VERSION,
                category=category,
                title=title,
                description=description,
                severity="high"
                if metrics.get("duration_ms", metrics.get("cumulative_ms", 0)) >= config.slow_ms * 5
                else "medium"
                if category in {"slow_execution", "high_cumulative_cost"}
                or metrics.get("cumulative_ms", 0) >= config.cumulative_ms
                else "low",
                confidence=confidence,
                trace_id=trace.trace_id,
                group_id=group.group_id,
                fingerprint=group.fingerprint,
                fingerprint_version=group.fingerprint_version,
                event_orders=orders,
                observed=metrics,
                thresholds=thresholds,
                signals=signals or [category],
                evidence=evidence,
                limitations=list(PRIVACY_LIMITS),
                recommendation=recommendation,
            )
        )

    for group in groups:
        queries = members[group.group_id]
        if group.fingerprint and group.execution_count >= config.repeat_min:
            statement = next((q.statement for q in queries if q.statement is not None), "")
            prefix = statement.lstrip().split(maxsplit=1)[0].upper() if statement.strip() else ""
            structure = shape(statement)
            suppressed = prefix in {
                "BEGIN",
                "START",
                "COMMIT",
                "ROLLBACK",
                "SAVEPOINT",
                "RELEASE",
                "SET",
                "SHOW",
            } or (structure and structure.get("system"))
            if suppressed:
                group.suppression_reason = (
                    "Transaction/session/catalog operations are excluded from repetition and "
                    "N+1 heuristics."
                )
            else:
                parent_table = (
                    parent.get("table", "") if parent and not parent.get("system") else ""
                )
                # Naming convention only, not FK verification. Exclude same-table reads.
                nplus = bool(
                    parent
                    and parent.get("collection")
                    and structure
                    and not structure.get("system")
                    and group.execution_count >= config.nplus_min
                    and group.failed_count == 0
                    and events[0].success
                    and group.first_order > events[0].order
                    and structure["namespace"] == parent["namespace"]
                    and structure["table"] != parent_table
                    and structure["lookup"] == parent_table.removesuffix("s") + "_id"
                    and all(q.statement == statement for q in queries)
                    and not any(not q.success for q in events)
                )
                high_cost = group.cumulative_ms >= config.cumulative_ms
                metrics = {
                    "execution_count": group.execution_count,
                    "cumulative_ms": group.cumulative_ms,
                    "mean_ms": group.mean_ms,
                    "failed_count": group.failed_count,
                }
                if group.sql_duration_share is not None:
                    metrics["sql_duration_share"] = group.sql_duration_share
                thresholds = {
                    "repeat_min": config.repeat_min,
                    "nplus_min": config.nplus_min,
                    "cumulative_ms": config.cumulative_ms,
                }
                evidence = [
                    (
                        f"{group.execution_count} events share the same fingerprint and version "
                        "within this request."
                    ),
                    f"Recorded orders: {', '.join(map(str, group.event_orders))}.",
                ]
                if group.sources:
                    evidence.append(
                        "Available source locations are listed with the query group; matching "
                        "locations do not prove a loop."
                    )
                signals = ["repetition"] + (["high_cumulative_cost"] if high_cost else [])
                if nplus:
                    evidence.append(
                        f"Initial event {events[0].order} is a collection SELECT projecting id; "
                        f"subsequent successful SELECTs use a single {structure['lookup']} "
                        "equality lookup on a different table. The column/table naming convention "
                        "suggests a relationship, not a verified foreign key."
                    )
                    finding(
                        group,
                        "potential_nplus1",
                        "QFR001",
                        "Potential N+1 relationship-loading pattern",
                        (
                            "An initial collection read is followed by repeated "
                            "relationship-shaped "
                            "lookups. This is a candidate, not a proven defect."
                        ),
                        group.event_orders,
                        metrics,
                        thresholds,
                        evidence,
                        (
                            "Inspect relationship access in application loops. Consider SQLAlchemy "
                            "selectinload/joinedload or batching where semantics permit; verify "
                            "equivalent results and measure in isolation."
                        ),
                        "medium",
                        signals + ["potential_nplus1"],
                    )
                else:
                    finding(
                        group,
                        "high_cumulative_cost" if high_cost else "repeated_query",
                        "QFR004" if high_cost else "QFR002",
                        "High cumulative repeated SQL cost"
                        if high_cost
                        else "Repeated-query candidate",
                        (
                            "Repeated structure was observed; evidence is insufficient to classify "
                            "relationship-loading N+1. Executions need not be redundant."
                        ),
                        group.event_orders,
                        metrics,
                        thresholds,
                        evidence,
                        (
                            "Investigate whether repeated retrieval or writes are necessary and "
                            "whether inputs differ. Consider request-scoped reuse, set-based "
                            "operations or batching only when semantically appropriate; measure "
                            "changes."
                        ),
                        "low",
                        signals,
                    )
        for q in queries:
            if q.duration_ms >= config.slow_ms:
                finding(
                    group,
                    "slow_execution",
                    "QFR003",
                    "Slow SQL execution" if q.success else "Slow failed SQL execution",
                    (
                        "This recorded cursor operation met the configured duration threshold; "
                        "this does not establish inherent inefficiency or a root cause."
                    ),
                    [q.order],
                    {"duration_ms": q.duration_ms, "successful": int(q.success)},
                    {"slow_ms": config.slow_ms},
                    [
                        (
                            f"Event {q.order} {'succeeded' if q.success else 'failed'}; cursor "
                            "duration is recorded, not estimated."
                        )
                    ],
                    (
                        "Inspect the execution plan in a later verified workflow; investigate "
                        "filters, joins, sorting, load or contention as possibilities. Benchmark "
                        "changes in an isolated environment; no specific index or cause is "
                        "established."
                    ),
                    "high",
                )
    findings.sort(
        key=lambda f: (
            {"high": 0, "medium": 1, "low": 2}[f.severity],
            f.event_orders[0],
            f.rule_id,
            f.finding_id,
        )
    )
    omitted = max(0, len(findings) - config.max_findings)
    if omitted:
        reasons.append("Finding limit reached; additional findings were omitted.")
    reasons = list(dict.fromkeys(reasons))
    return RuntimeAnalysis(
        engine_version=VERSION,
        trace_id=trace.trace_id,
        status="partial" if reasons else "complete",
        thresholds=config,
        groups=groups,
        findings=findings[: config.max_findings],
        finding_count=min(len(findings), config.max_findings),
        omitted_findings=omitted,
        analyzed_events=len(events),
        ungrouped_events=ungrouped,
        incomplete_reasons=reasons,
    )
