# Day 5 runtime performance intelligence

Day 5 extends the existing full-instrumentation workflow. It uses completed, sanitized traces to produce deterministic observations, with no runtime AI, SQL execution, network calls, parameter tracking or persistent analysis storage. Execution plans and database-only integration remain future milestones.

## Execution flow and files

1. The existing mounted demo executes fixed read-only PostgreSQL operations. `app/instrumentation/demo.py` adds five-order lazy/eager ORM scenarios; `current_trace_id()` exposes only the active correlation ID to match each response to its trace. Capture/listener lifecycle and redaction are unchanged.
2. The existing bounded collector retains frozen `RequestTrace`/`SQLTrace` objects. Analysis never mutates them or runs in middleware/listeners.
3. `GET /api/traces/{id}` calls `app/runtime_analysis/engine.py` after selecting one completed trace. `GET /api/traces` remains summary-only and does not invoke analysis. Retrieval is outside instrumentation.
4. The engine groups by the existing `(fingerprint_version, fingerprint)` pair, computes recorded metrics, optionally parses a bounded set of sanitized statements using the existing SQLGlot parser, and produces typed results from `runtime_analysis/models.py`.
5. React `runtime-findings.tsx` displays evidence, groups and event links inside the existing Explorer. Links open/focus the original SQL event, whose existing Analyzer action passes only sanitized SQL to static analysis. `runtime-comparison.tsx` generates three fixed requests and compares their actual results/counts.

No competing SQL fingerprint is introduced. Stable group/finding IDs hash rule namespace, trace/group references and event orders only, never parameter values. No parameter hashes are captured. No new dependency, service, database or background worker is needed.

## Rules and conservative criteria

Engine/rule version: `qf-runtime-rules-v1`. All comparisons are inclusive (`>=`), in milliseconds where applicable.

| Rule | Observation | Criteria and confidence |
|---|---|---|
| QFR001 | Potential N+1 relationship-loading pattern | Initial successful single-table SELECT without WHERE, projecting an `id` column; a subsequent different-table SELECT group meets both count thresholds and uses a single equality lookup with a placeholder (optionally PostgreSQL type-cast). Same namespace, child lookup column follows singular-parent-table + `_id` naming convention, same sanitized child statement, all retained events successful. Medium confidence: structural/ordering evidence, **not** verified foreign-key, loop or parameter-diversity evidence. |
| QFR002 | Repeated-query candidate | Same versioned fingerprint reaches repetition count; insufficient QFR001 evidence. Low confidence about avoidable work. Applies to reads/writes; writes are never relationship-loading N+1. |
| QFR003 | Slow SQL execution (successful or failed) | One recorded cursor duration reaches slow threshold. High confidence in the observed threshold crossing, **not** in inefficiency or root cause. |
| QFR004 | High cumulative repeated SQL cost | A repeated group reaches cumulative duration threshold. Low confidence about avoidable work. Several individually fast events can qualify. |

QFR001 includes repetition and any high-cost signal rather than generating redundant QFR002/QFR004 findings. Otherwise QFR004 incorporates repetition. Individual slow events remain separate observations with their own event references. Results sort deterministically by severity, first event order, rule and ID.

Structural evidence excludes joins, CTEs, nested SELECTs, aggregates, grouping, HAVING, DISTINCT and row locks. The initial query must be the first retained event. Same-table or unrelated-key lookups, IN batching and any retained SQL failure do not qualify as N+1. Transaction/session operations and recognized `pg_catalog`/`information_schema`/`pg_` catalog reads are suppressed from repetition/N+1 rules when identifiable; they can still produce slow-event observations. Missing fingerprints are kept as separate events, never grouped by SQL text or a shared null key.

Severity measures potential recorded impact: high when the event/group duration reaches five times the slow threshold; otherwise medium for slow/high-cost observations or group cumulative duration at the cumulative threshold; otherwise low. A fast N+1 candidate can have low severity and medium confidence. Severity is a triage convention, not predicted HTTP savings.

Recommendations are conditional: inspect relationship access, consider eager loading/batching or request-scoped reuse where equivalent, verify results and measure. Slow-event recommendations suggest later plan investigation without executing EXPLAIN, asserting root causes, suggesting a specific index or generating replacement SQL.

## Configuration

Use `.env` through existing Settings/Compose conventions. Restart the application after changes. Inputs are configuration, not per-request user overrides.

| Environment variable | Default | Valid bounds |
|---|---:|---|
| `RUNTIME_ANALYSIS__REPEAT_MIN` | 3 | integer 2–100 |
| `RUNTIME_ANALYSIS__NPLUS_MIN` | 3 | integer 3–100 and at least repetition minimum |
| `RUNTIME_ANALYSIS__SLOW_MS` | 100 | finite number >0 and ≤60,000 ms |
| `RUNTIME_ANALYSIS__CUMULATIVE_MS` | 50 | finite number >0 and ≤600,000 ms |
| `RUNTIME_ANALYSIS__MAX_FINDINGS` | 20 | integer 1–100 |

Three repetitions avoid treating every pair as suspicious. A 100 ms cursor threshold highlights notable local operations, while 50 ms cumulative can reveal repeated individually fast work. These are starting heuristics, not universal performance standards. Low-cost demo N+1 is detected from structure/count; no artificial delay inflates demo timings. Excessive, negative, nonfinite and inconsistent thresholds are rejected at startup.

## API contract and resource bounds

Detail adds `analysis` without removing existing fields. Older UI responses lacking it show an explicit unavailable state, while captured events remain inspectable.

- Analysis: engine version, trace ID, status (`complete`, `partial`, `unavailable`), effective thresholds, groups, findings, returned/omitted finding counts, analyzed/ungrouped event counts and incomplete reasons.
- Group: stable ID, existing fingerprint/version, `representative_order` referencing sanitized SQL in the original `queries` array, counts (success/failure), cumulative/min/max/mean duration, fractional share of all retained SQL duration (null for zero total), first/last order, event orders, unique available source locations and optional suppression reason. SQL text is not duplicated in each group.
- Finding: stable ID, rule/version/category, title/description, severity/confidence, trace/group/fingerprint references, associated event orders, signals, observed metrics, thresholds, supporting evidence, missing evidence/limitations and conditional recommendation. Representative SQL and sources resolve through the group/original events.

At most 100 retained events/groups, at most 100 findings (20 default), at most 16 unique structural parses and 32,768 total parsed characters per detail analysis; each statement is limited to existing 4,096 characters. Grouping is linear, with bounded event/finding sorting; parsed shapes are cached only within one call. No global/unbounded analysis cache or list-wide analysis. SQL representations unavailable through sanitization stay unavailable; no raw fallback.

Truncated capture, missing fingerprints/SQL, exhausted parsing/finding budgets and parser failures disclose partial evidence. Unsupported structural forms fall back conservatively to duration/group observations. Ordinary unexpected analysis failures produce `unavailable` with a generic message, without leaking exception/SQL contents or breaking original trace retrieval. Invalid event ownership/duration/order is rejected by that safe failure path. Existing missing/evicted trace responses remain 404, invalid IDs 422. This is bounded trusted-local analysis, not a hostile-input hosted parser sandbox or hard CPU deadline.

## Judge-friendly demonstration

Start the normal Compose app with the seeded `shop-v1` fixture. Open **Traces → Compare lazy and eager loading**. The action calls only `/api/runtime-demo/orders-lazy`, `/orders-eager` and `/healthy`, with timeouts and overlap prevention. There is no arbitrary URL/SQL executor.

- Lazy: `select(Order).order_by(Order.id).limit(5)` then access each `Order.items` relationship within the Session.
- Eager: identical read/serialization with `selectinload(Order.items)`.
- Healthy: existing single parameterized SELECT control.

The real PostgreSQL verification returned the same five orders and ten items: **6 lazy SQL executions → 2 eager executions**, plus **1 healthy control execution**. The UI computes counts and the difference from retrieved traces; these values are not hardcoded into display logic. It checks equivalent nonempty application results, rejects truncated/failed captures and provides links to all three exact trace IDs. Changed data, eviction, capture capacity or errors are reported rather than inferred. Re-run after eviction/restart.

Expand the potential N+1 finding to inspect structural evidence and qualified recommendations. Expand query groups, then **Inspect query** to focus the original captured event; use the existing SQL Analyzer handoff if desired. Eager/healthy controls do not exhibit the targeted N+1 pattern, though actual slow events can still cross thresholds under environmental load. Existing three-request demo behavior remains available.

## Verification and measurement

Unit tests cover independent grouping arithmetic, version separation, counts, boundaries, all rule categories, deduplication, false positives, missing evidence, caps, determinism, failure safety, privacy and concurrent isolation. Real PostgreSQL tests prove equivalent ORM results and query counts under concurrent requests. Existing redaction, collector and Explorer tests remain intact, including the <500,000-byte bounded detail regression. Browser tests exercise real capture → finding/group → event → static Analyzer at desktop/mobile widths, plus explicitly synthetic loading/partial/unavailable/error/overlap states.

Optional engine-only microbenchmark: `cd backend && .venv/bin/python scripts/benchmark_runtime_analysis.py`. It prepares sanitized synthetic zero-duration fixtures before timing; 20 warmup + 200 measured calls each for 1, 6 and 100 events, concurrency one, no persistent analysis cache. It measures grouping, structural parsing and finding construction, excluding DB/HTTP/capture/normalization/serialization/UI. Raw timings/environment and observed summaries are in [the benchmark artifact](../evidence/day-05-analysis-benchmark.json); actual full-suite and screenshot results belong in [the evidence log](../evidence/LOG.md). This is neither an application latency benchmark nor a universal overhead guarantee, and adds no timing CI gate.

## Limitations and privacy

Only retained, in-process evidence is available. Parameters/equality/diversity, row counts, loop intent, foreign-key relationships, indexes/plans and causal savings are unavailable. Intentional loops, independent operations, retries and batching can resemble repeated/N+1 patterns; retries with observed failures are excluded from QFR001, but successful retries cannot be distinguished. Naming convention and first-event restrictions favor false negatives; irregular table names, composite keys, complex predicates or queries preceding the parent can miss real N+1.

All duration sums may overlap and exclude connection acquisition, fetching and ORM work. They are not exclusive wall time or predicted savings. Source inspection remains opt-in. Unquoted identifiers remain visible under the existing sanitizer; this is not universal query anonymization. No parameters, hashes, row payloads or customer records are added to analysis. The small comparison response exposes only fixed synthetic order/item IDs, quantities and integer cents.

The existing light theme is preserved using shared tokens/components; no dark theme previously existed. No public-hosting controls, external transport, persistence, new integration mode, performance budgets, plan execution or Day 6 feature is added. Strict Day 15 freeze and Day 20 deadline remain unchanged; mandatory Day 5 scope is retained.
