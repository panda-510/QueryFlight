"""Bounded PostgreSQL EXPLAIN JSON parsing and estimated-only observations."""

import json
import math
import re
from hashlib import sha256
from typing import Any

from app.plans.models import PlanFailure, PlanFinding, PlanLimits, PlanNode, PlanResponse

RULE_VERSION = "qf-plan-rules-v1"
CONDITIONS = (
    "Filter",
    "Index Cond",
    "Recheck Cond",
    "Join Filter",
    "Hash Cond",
    "Merge Cond",
    "One-Time Filter",
)
WARNINGS = [
    "This is a PostgreSQL estimated plan. Costs are planner units, not elapsed time.",
    "Estimated rows are not returned-row counts. Plans omit actual loops, buffers, spills, "
    "cache hits or savings.",
    "Inclusive parent and child costs must not be added or interpreted as exclusive costs.",
    "Plan choice depends on database statistics, configuration and PostgreSQL version.",
]


def _expression(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    # Placeholder-bound plan output contains no submitted values; redact unexpected literals too.
    value = re.sub(r"'(?:''|[^'])*'", "'[redacted]'", value)
    value = re.sub(r"\b\d+(?:\.\d+)?\b", "[number]", value)
    value = re.sub(r"\b(?:true|false|null)\b", "[redacted]", value, flags=re.IGNORECASE)
    return value[:512]


def parse_plan(raw: Any, version: str, limits: PlanLimits) -> PlanResponse:
    if not isinstance(raw, (str, bytes)):
        raise PlanFailure("plan_invalid", "PostgreSQL returned an invalid estimated plan.", 502)
    if len(raw.encode("utf-8") if isinstance(raw, str) else raw) > limits.response_bytes:
        raise PlanFailure("plan_limit", "Estimated plan exceeded the response-size limit.", 413)
    try:
        data = json.loads(raw)
        root_plan = data[0]["Plan"]
        if len(data) != 1 or not isinstance(root_plan, dict):
            raise ValueError
    except (ValueError, TypeError, KeyError, IndexError, RecursionError):
        raise PlanFailure(
            "plan_invalid", "PostgreSQL returned an invalid estimated plan.", 502
        ) from None
    count = 0
    flat: list[PlanNode] = []

    def node(value: dict, depth: int, parent: str | None = None) -> PlanNode:
        nonlocal count
        count += 1
        if count > limits.max_nodes or depth > limits.max_depth:
            raise PlanFailure("plan_limit", "Plan tree exceeded the node or depth limit.", 413)
        node_id = f"plan-{count:03d}"

        def number(key):
            candidate = value.get(key)
            return (
                float(candidate)
                if isinstance(candidate, (int, float))
                and math.isfinite(candidate)
                and candidate >= 0
                else None
            )

        conditions = {
            key: safe for key in CONDITIONS if (safe := _expression(value.get(key))) is not None
        }
        children_data = value.get("Plans", [])
        if not isinstance(children_data, list):
            raise PlanFailure("plan_invalid", "PostgreSQL returned invalid child plan data.", 502)
        if any(not isinstance(child, dict) for child in children_data):
            raise PlanFailure("plan_invalid", "PostgreSQL returned invalid child plan data.", 502)
        sort_keys = value.get("Sort Key", [])
        group_keys = value.get("Group Key", [])
        if not isinstance(sort_keys, list) or not isinstance(group_keys, list):
            raise PlanFailure("plan_invalid", "PostgreSQL returned invalid plan key data.", 502)
        item = PlanNode(
            node_id=node_id,
            node_type=str(value.get("Node Type", "Unknown"))[:80],
            parent_relationship=parent,
            relation=value.get("Relation Name")
            if isinstance(value.get("Relation Name"), str)
            else None,
            schema_name=value.get("Schema") if isinstance(value.get("Schema"), str) else None,
            alias=value.get("Alias") if isinstance(value.get("Alias"), str) else None,
            index_name=value.get("Index Name")
            if isinstance(value.get("Index Name"), str)
            else None,
            join_type=value.get("Join Type") if isinstance(value.get("Join Type"), str) else None,
            strategy=value.get("Strategy") if isinstance(value.get("Strategy"), str) else None,
            startup_cost=number("Startup Cost"),
            total_cost=number("Total Cost"),
            estimated_rows=number("Plan Rows"),
            estimated_width=value.get("Plan Width")
            if isinstance(value.get("Plan Width"), int) and value.get("Plan Width") >= 0
            else None,
            parallel_aware=value.get("Parallel Aware")
            if isinstance(value.get("Parallel Aware"), bool)
            else None,
            workers_planned=value.get("Workers Planned")
            if isinstance(value.get("Workers Planned"), int) and value.get("Workers Planned") >= 0
            else None,
            conditions=conditions,
            sort_keys=[s for x in sort_keys[:32] if (s := _expression(x))],
            group_keys=[s for x in group_keys[:32] if (s := _expression(x))],
        )
        flat.append(item)
        item.children = [
            node(
                child,
                depth + 1,
                child.get("Parent Relationship")
                if isinstance(child.get("Parent Relationship"), str)
                else None,
            )
            for child in children_data
        ]
        return item

    try:
        root = node(root_plan, 0)
    except RecursionError:
        raise PlanFailure("plan_limit", "Plan exceeded safe parsing depth.", 413) from None
    findings = []

    def add(
        rule,
        category,
        title,
        description,
        severity,
        confidence,
        nodeids,
        metrics,
        evidence,
        missing,
        recommendation,
    ):
        key = sha256(f"{RULE_VERSION}:{','.join(nodeids)}:{rule}".encode()).hexdigest()[:24]
        findings.append(
            PlanFinding(
                finding_id=key,
                rule_id=rule,
                rule_version=RULE_VERSION,
                node_ids=nodeids,
                category=category,
                title=title,
                description=description,
                severity=severity,
                confidence=confidence,
                estimated_metrics=metrics,
                evidence=evidence,
                missing_evidence=missing,
                recommendation=recommendation,
            )
        )

    for item in flat:
        if item.node_type == "Seq Scan":
            add(
                "QFP001",
                "scan_observation",
                "Sequential scan observed",
                "PostgreSQL selected a sequential scan. This can suit small tables or "
                "broad retrieval.",
                "info",
                "high",
                [item.node_id],
                {"estimated_rows": item.estimated_rows} if item.estimated_rows is not None else {},
                [
                    f"Node {item.node_id} scans {item.relation or 'a relation'} sequentially; "
                    f"estimated output rows are "
                    f"{item.estimated_rows if item.estimated_rows is not None else 'unavailable'}; "
                    "rows scanned are not reported."
                ],
                ["Table size, selectivity, pages and measured workload are unavailable."],
                "Review the predicate and table size against representative workload evidence "
                "before considering an index.",
            )
        elif item.node_type in {
            "Index Scan",
            "Index Only Scan",
            "Bitmap Index Scan",
            "Bitmap Heap Scan",
        }:
            add(
                "QFP002",
                "index_usage",
                "Index access observed",
                "This plan node uses an index access strategy for the estimated plan.",
                "info",
                "high",
                [item.node_id],
                {"estimated_rows": item.estimated_rows} if item.estimated_rows is not None else {},
                [
                    f"{item.node_type}; index {item.index_name or 'name unavailable'}; "
                    f"condition {next(iter(item.conditions.values()), 'unavailable')}"
                ],
                ["One plan does not establish global index usage or measured benefit."],
                "Compare this access strategy with the expected workload and validate it later.",
            )
        elif item.node_type == "Nested Loop":
            child_rows = [
                flatnode.estimated_rows
                for flatnode in flat
                if flatnode.node_id in {c.node_id for c in item.children}
                and flatnode.estimated_rows is not None
            ]
            if (
                item.estimated_rows is not None
                and item.estimated_rows >= 100
                and child_rows
                and max(child_rows) >= 100
            ):
                add(
                    "QFP003",
                    "nested_loop_review",
                    "Nested loop with substantial estimates",
                    "Estimated cardinalities warrant review; nested loops can still suit selective "
                    "indexed inputs.",
                    "medium",
                    "low",
                    [item.node_id] + [c.node_id for c in item.children],
                    {
                        "estimated_rows": item.estimated_rows,
                        "largest_child_estimated_rows": max(child_rows),
                    },
                    [
                        f"Node {item.node_id} estimates {item.estimated_rows} rows; a direct child "
                        f"estimates {max(child_rows)} rows."
                    ],
                    [
                        "Actual iterations, parameterized index behavior, rows and time are "
                        "unavailable."
                    ],
                    "Inspect child paths and selectivity; do not infer loop counts from estimates.",
                )
        elif (
            item.node_type in {"Sort", "Incremental Sort"}
            and item.estimated_rows is not None
            and item.estimated_rows >= 1000
        ):
            add(
                "QFP004",
                "sort_review",
                "Sort with substantial estimated input",
                "The sort has substantial estimated input; PostgreSQL reports keys when available.",
                "low",
                "medium",
                [item.node_id],
                {"estimated_rows": item.estimated_rows, "estimated_total_cost": item.total_cost}
                if item.total_cost is not None
                else {"estimated_rows": item.estimated_rows},
                [
                    f"{item.node_type} estimates {item.estimated_rows} input/output rows; "
                    f"keys: {', '.join(item.sort_keys) or 'unavailable'}."
                ],
                ["Memory, disk spill, actual rows, work_mem and elapsed time are unavailable."],
                "Review required ordering and verify it on an isolated representative workload.",
            )
    omitted = max(0, len(findings) - limits.max_findings)
    return PlanResponse(
        postgres_version=version[:80],
        rule_version=RULE_VERSION,
        node_count=count,
        root_startup_cost=root.startup_cost,
        root_total_cost=root.total_cost,
        root_estimated_rows=root.estimated_rows,
        root=root,
        findings=findings[: limits.max_findings],
        omitted_findings=omitted,
        warnings=list(WARNINGS),
        limits=limits,
    )
