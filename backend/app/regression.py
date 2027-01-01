"""Offline performance gates. Only the explicitly public projection crosses the file boundary."""

import hashlib
import json
import math
from datetime import UTC, datetime
from decimal import Decimal
from fractions import Fraction
from statistics import median
from sys import float_info
from typing import Annotated, Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.runtime_analysis.models import DetectionConfig

MAX_FILE = 262144
Label = Annotated[str, Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")]
Number = Annotated[float, Field(ge=0, le=1e15)]
Count = Annotated[int, Field(ge=0, le=10000)]
HttpCount = Annotated[int, Field(ge=0, le=1_000_000)]
Status = Annotated[str, Field(pattern="^[2-5][0-9]{2}$")]
HTTP_METHOD = (
    "Closed loop. Nearest rank in ms, including failures and timeouts. "
    "Excludes cancellations, rate waits and warm-ups. Windows use completion time."
)
LARGE_METHOD = (
    "Closed loop. Approximate nearest ranks in 2% logarithmic bins (1 ns floor). "
    "Includes failures and timeouts. Excludes cancellations, rate waits and warm-ups."
)
TIMES = ("p50", "p90", "p95", "p99", "mean")
METRICS = {
    **{k: (k.upper() + " latency", "ms") for k in TIMES},
    "execution_ms": ("Scale execution median", "ms"),
    "rps": ("Throughput", "req/s"),
    "error": ("Error rate", "%"),
    "timeout": ("Timeout rate", "%"),
    "queries": ("SQL queries", "count"),
    "repeated": ("Repeated fingerprint executions", "count"),
    "sql_ms": ("Cumulative SQL time", "ms"),
    "nplus": ("Potential N+1 findings", "count"),
    "slow": ("Slow execution findings", "count"),
}


def require(condition):
    if not condition:
        raise ValueError("Invalid or incomplete measurement or policy")


def decode(raw):
    def pairs(items):
        obj = dict(items)
        require(len(obj) == len(items))
        return obj

    def finite(value):
        n = float(value)
        require(math.isfinite(n) and Decimal(str(n)) == Decimal(value))
        return n

    require(len(raw) <= MAX_FILE)
    return json.loads(raw, object_pairs_hook=pairs, parse_float=finite, parse_constant=finite)


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class Context(Strict):
    workload: Label
    dataset: Label
    environment: Label
    revision: Label


class Plan(Strict):
    endpoint_id: Label
    method: Literal["GET", "POST", "PUT", "DELETE", "PATCH", "HEAD", "OPTIONS"]
    environment: Literal["local", "development", "test"]
    requests: int = Field(ge=1, le=1_000_000)
    concurrency: int = Field(ge=1, le=50)
    warmup: int = Field(ge=0, le=100)
    seconds: float = Field(ge=0.1, le=14400)
    rate: Annotated[float, Field(ge=0.1, le=500)] | None
    expected: list[Annotated[int, Field(ge=200, le=599)]] = Field(min_length=1, max_length=32)
    timeout: float = Field(ge=0.05, le=30)
    content_type: Literal["application/json", "text/plain", "application/x-www-form-urlencoded"]
    auth: Literal["none", "bearer", "basic", "header", "query"]
    endpoint_version: Literal["qf-endpoint-1"]


class HTTP(Strict):
    source: Literal["qf-http-1"]
    methodology: Literal[HTTP_METHOD, LARGE_METHOD]
    plan: Plan
    samples: HttpCount
    failed: HttpCount
    timeouts: HttpCount
    statuses: dict[Status, HttpCount]
    elapsed: float = Field(gt=0, le=86400)
    latency: dict[str, Number]

    @model_validator(mode="after")
    def valid(self):
        p = self.plan
        require(p.requests + p.warmup <= 1_000_000)
        require(self.methodology == (LARGE_METHOD if p.requests > 10000 else HTTP_METHOD))
        require(self.samples == p.requests and self.timeouts <= self.failed <= self.samples)
        require(len(set(p.expected)) == len(p.expected))
        require(self.samples - self.failed <= sum(self.statuses.get(str(k), 0) for k in p.expected))
        require(all(self.statuses.values()))
        require(sum(self.statuses.values()) <= self.samples and self.samples / self.elapsed <= 1e15)
        require(set(self.latency) == set(TIMES))
        ranks = [self.latency[k] for k in TIMES[:-1]]
        require(ranks == sorted(ranks))
        return self

    def metrics(self):
        return dict(
            **self.latency,
            rps=self.samples / self.elapsed,
            error=100 * self.failed / self.samples,
            timeout=100 * self.timeouts / self.samples,
        )

    def identity(self):
        return self.plan.model_dump() | {"methodology": self.methodology}


class Runtime(Strict):
    source: Literal["qf-runtime-1"]
    endpoint_id: Label
    method: Label
    engine: Label
    thresholds: DetectionConfig
    samples: Literal[1]
    queries: Count
    repeated: Count
    nplus: Count
    slow: Count
    sql_ms: Number

    @model_validator(mode="after")
    def valid(self):
        require(max(self.nplus, self.slow, self.repeated) <= self.queries)
        return self

    def metrics(self):
        return self.model_dump(include={"queries", "repeated", "sql_ms", "nplus", "slow"})

    def identity(self):
        return self.model_dump(exclude=set(self.metrics()))


class Scale(Strict):
    source: Literal["qf-scale-1"]
    endpoint_id: Literal["largest-scale"]
    profile: str = Field(pattern="^[a-f0-9]{64}$")
    samples: int = Field(ge=3, le=7)
    rows: int = Field(ge=1, le=10000000)
    execution_ms: Number

    def identity(self):
        return self.model_dump(exclude={"execution_ms"})

    def metrics(self):
        return {"execution_ms": self.execution_ms}


class Snapshot(Strict):
    version: Literal["qf-baseline-1"]
    id: str = Field(pattern=r"^[a-f0-9-]{32,36}$")
    result_id: str = Field(pattern=r"^[a-f0-9-]{32,36}$")
    created: str = Field(pattern=r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
    state: Literal["completed"]
    context: Context
    data: HTTP | Runtime | Scale

    @model_validator(mode="after")
    def valid(self):
        UUID(self.id)
        UUID(self.result_id)
        datetime.strptime(self.created, "%Y-%m-%dT%H:%M:%SZ")
        return self


def stamp():
    return dict(id=str(uuid4()), created=datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"))


def snapshot(data, context, result_id):
    return Snapshot(
        **stamp(),
        version="qf-baseline-1",
        result_id=result_id,
        state="completed",
        context=context,
        data=data,
    )


def from_result(raw, context):
    if not isinstance(raw, dict) or raw.get("version") != "qf-scale-1":
        return from_http(raw, context)
    plan = raw["plan"]
    scales = plan["scales"]
    require(raw["state"] == "completed" and raw["cleanup"] is True and plan["candidate"] is None)
    require(2 <= len(scales) == len(raw["results"]) <= 4)
    require(1 <= plan["warmups"] <= 2)
    previous = 0
    for scale, result in zip(scales, raw["results"], strict=True):
        dataset = result["dataset"]
        require(result["cleanup"] is True and dataset["verified"] is True)
        require(
            dataset["schema_hash"] == plan["schema_hash"] and dataset["actual"] == scale["counts"]
        )
        require(
            previous
            < scale["requested"]
            == result["requested"]
            == dataset["actual"][plan["primary"]]
        )
        previous = scale["requested"]
        samples = result["baseline"]["samples"]
        require(len(samples) == plan["repetitions"] and 3 <= len(samples) <= 7)
        require(all(type(n) in (float, int) and 0 <= n <= 1e15 for n in samples))
    # Only public shape, generator settings and machine configuration. Never hash literal inputs.
    identity = {
        k: plan[k]
        for k in (
            "schema_hash",
            "generator",
            "seed",
            "distribution",
            "primary",
            "query_fingerprint",
            "parameters",
            "environment",
            "warmups",
            "repetitions",
            "trial_seconds",
        )
    }
    identity["counts"] = [s["counts"] for s in scales]
    profile = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
    return snapshot(
        Scale(
            source="qf-scale-1",
            endpoint_id="largest-scale",
            profile=profile,
            samples=len(samples),
            rows=previous,
            execution_ms=median(samples),
        ),
        context,
        plan["id"],
    )


def from_http(raw, context):
    require(isinstance(raw, dict) and raw["state"] == "completed" and raw["version"] == "qf-http-1")
    require(raw.get("reason") is None)
    p = raw["plan"].copy()
    p.pop("private_inputs", None)
    p.pop("confirmation_required", None)
    plan = Plan.model_validate(p)
    for key, total in (("warmup", plan.warmup), ("measured", plan.requests)):
        m = raw[key]
        for field in (
            "scheduled",
            "started",
            "completed",
            "cancelled",
            "never_started",
            "in_flight",
            "successful",
            "failed",
            "timeouts",
        ):
            require(type(m[field]) is int and 0 <= m[field] <= total)
        require(
            m["scheduled"]
            == m["started"]
            == m["completed"]
            == total
            == m["successful"] + m["failed"]
        )
        require(not (m["cancelled"] or m["never_started"] or m["in_flight"]))
        require(all(type(n) is int and 0 < n <= total for n in m["errors"].values()))
        require(
            sum(m["errors"].values()) == m["failed"]
            and m["errors"].get("timeout", 0) == m["timeouts"]
        )
    require(type(m["elapsed"]) in (int, float) and m["elapsed"] > 0)
    require(all(type(m[k]) in (int, float) for k in ("rps", "error_rate")))
    require(
        math.isclose(m["rps"], total / m["elapsed"])
        and math.isclose(m["error_rate"], m["failed"] / total)
    )
    return snapshot(
        HTTP(
            source=raw["version"],
            methodology=raw["methodology"],
            plan=plan,
            samples=total,
            failed=m["failed"],
            timeouts=m["timeouts"],
            statuses=m["statuses"],
            elapsed=m["elapsed"],
            latency={k: m["latency_ms"][k] for k in TIMES},
        ),
        context,
        raw["id"],
    )


def from_trace(trace, context):
    a = trace.analysis
    require(trace.outcome == "completed" and trace.status_code == 200 and not trace.dropped_queries)
    require(a.status == "complete" and not a.omitted_findings and not a.ungrouped_events)
    require(all(q.success for q in trace.queries))
    route = trace.route.split("/")[-1]
    if route in ("orders-eager", "orders-lazy"):
        route = "orders-five"
    return snapshot(
        Runtime(
            source="qf-runtime-1",
            endpoint_id=route,
            method=trace.method,
            engine=a.engine_version,
            thresholds=a.thresholds,
            samples=1,
            queries=trace.query_count,
            sql_ms=trace.sql_duration_ms,
            repeated=sum(g.execution_count - 1 for g in a.groups),
            nplus=sum(f.category == "potential_nplus1" for f in a.findings),
            slow=sum(f.category == "slow_execution" for f in a.findings),
        ),
        context,
        trace.trace_id,
    )


class Rule(Strict):
    unit: Literal["ms", "req/s", "%", "count"]
    absolute: Number | None = None
    relative: Number | None = None
    tolerance: Number = 0
    required: bool = True


class Budget(Strict):
    version: Literal["qf-budget-1"]
    id: Label
    rules: dict[str, Rule] = Field(min_length=1, max_length=len(METRICS))

    @model_validator(mode="after")
    def valid(self):
        require(any(r.required for r in self.rules.values()))
        for k, r in self.rules.items():
            require(k in METRICS and r.unit == METRICS[k][1])
            require(r.relative is not None or (r.absolute is not None and not r.tolerance))
            if r.unit == "%":
                require(max(r.absolute or 0, r.relative or 0, r.tolerance) <= 100)
            if r.unit == "count":
                require(all(float(n).is_integer() for n in (r.absolute or 0, r.tolerance)))
        return self


def compatibility(base, current):
    def identity(s):
        return {
            "source": s.data.source,
            **s.context.model_dump(exclude={"revision"}),
            **{"plan." + k: v for k, v in s.data.identity().items()},
        }

    a, b = identity(base), identity(current)
    differences = sorted(k for k in a.keys() | b.keys() if a.get(k) != b.get(k))
    warnings = []
    if base.result_id == current.result_id:
        warnings.append("Same result ID. Self-comparison cannot establish independent behavior.")
    if current.data.samples < 100 and not isinstance(current.data, Runtime):
        warnings.append("Small sample. Tail percentiles and timing changes may be unstable.")
    if isinstance(current.data, Scale):
        warnings.append("Largest scale only. Check parameter values privately.")
    if isinstance(current.data, Runtime):
        warnings.append(
            "Single trace. Findings are inferred. Repeated shapes do not prove equal values."
        )
    elif (
        isinstance(base.data, HTTP)
        and isinstance(current.data, HTTP)
        and current.data.statuses != base.data.statuses
    ):
        warnings.append("HTTP status distribution changed. Review correctness before latency.")
    return dict(compatible=not differences, differences=differences, warnings=warnings)


def exact_value(data, key, value):
    """Compare public decimal values and count ratios before rounding for display."""
    if key == "rps":
        return data.samples / Fraction(str(data.elapsed))
    if key in ("error", "timeout"):
        count = data.failed if key == "error" else data.timeouts
        return Fraction(100 * count, data.samples)
    return Fraction(str(value))


def evaluate(base, current, budget):
    check = compatibility(base, current)
    rows = []
    missing = []
    for key, rule in budget.rules.items():
        name, unit = METRICS[key]
        a, b = base.data.metrics().get(key), current.data.metrics().get(key)
        delta = relative = None
        if not check["compatible"]:
            state, reason = "incompatible", "Different workloads. Align the listed fields."
        elif a is None or b is None:
            missing.append(key)
            state, reason = (
                "inconclusive",
                "Measurement unavailable. Select the appropriate source.",
            )
        else:
            old = exact_value(base.data, key, a)
            new = exact_value(current.data, key, b)
            delta = float(new - old)
            direction = -1 if key == "rps" else 1
            change = direction * (new - old)
            percent = 100 * change / old if old else None
            if percent is not None and abs(percent) <= float_info.max:
                relative = float(percent)
            else:
                percent = None
            regression = change if unit == "%" else percent
            state, reason = "passed", "Within budget."
            if rule.absolute is not None and direction * (new - Fraction(str(rule.absolute))) > 0:
                state, reason = "failed", "Hard absolute limit breached."
            elif rule.relative is not None and change > Fraction(str(rule.tolerance)):
                if regression is None:
                    state, reason = (
                        "inconclusive",
                        "Relative change undefined. Set an absolute limit.",
                    )
                elif regression > Fraction(str(rule.relative)):
                    state, reason = "failed", "Regression exceeds threshold and tolerance."
        rows.append(
            dict(
                metric=key,
                name=name,
                unit=unit,
                baseline=a,
                current=b,
                delta=delta,
                regression_pct=relative,
                threshold=rule.model_dump(),
                state=state,
                reason=reason,
            )
        )
    states = {r["state"] for r in rows if r["threshold"]["required"]}
    outcome = next(s for s in ("incompatible", "failed", "inconclusive", "passed") if s in states)
    return dict(
        **stamp(),
        version="qf-report-1",
        state=outcome,
        baseline=base.model_dump(),
        current=current.model_dump(),
        budget=budget.id,
        compatibility=check,
        metrics=rows,
        missing=missing,
        limitations="One trial. Verify public labels. No statistical confidence.",
    )


def markdown(report):
    lines = [
        "## Performance gate — " + report["state"],
        "",
        "Metric | Baseline | Current | Change | Policy | Result",
        "---|---:|---:|---:|---|---",
    ]
    for r in report["metrics"]:
        values = ["—" if r[k] is None else f"{r[k]:.6g}" for k in ("baseline", "current", "delta")]
        policy = "Required" if r["threshold"]["required"] else "Advisory"
        lines.append(
            " | ".join(
                [
                    r["name"] + " (" + r["unit"] + ")",
                    *values,
                    policy,
                    r["state"] + " — " + r["reason"],
                ]
            )
        )
    return (
        "\n".join(
            lines
            + ["", *report["compatibility"]["differences"], *report["compatibility"]["warnings"]]
        )
        + "\n"
    )
