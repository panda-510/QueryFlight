# Performance budgets

Start with a repeatable workload and a correctness check. A fast HTTP 503 can otherwise look like an improvement. See the [CI walkthrough](CI_INTEGRATION.md), [portable example](../examples/performance/baseline.json) and [real failing report](../evidence/day-13/regressed.json).

## Review a run in the browser

1. Complete an [HTTP benchmark](API_BENCHMARKING.md) or capture a request in [Request Explorer](REQUEST_EXPLORER.md). Open **Baselines**. Reload to refresh the latest completed HTTP job and ten recent traces.
2. Enter public workload, dataset, environment and revision labels. Give every change to route semantics, payload, parameters or identity scope a new workload ID. Record fixture, machine class and network differences in the dataset and environment labels. Never put credentials or hashes of secrets in labels.
3. Choose the reference measurement, inspect the workload and metrics, then export the baseline for review. Alternatively import a saved baseline or a completed result. New observations require labels. Saved snapshots carry their own labels.
4. Select a separate current run. Enable metrics or import a [budget](../examples/performance/budget.json), set thresholds, validate, preview compatibility and evaluate. Review status changes, unavailable observations and advisories before downloading the JSON report.

The form highlights invalid fields before sending a request. For each enabled metric, enter an absolute limit, a regression limit or both. Zero is valid. Keep tolerance at zero unless you specify a regression limit. Invalid edits remain visible until you leave the form and clear the saved policy so an older threshold cannot silently return. Export important policies before editing.

The page holds one reference and one current selection. Replacing or clearing the reference asks for confirmation. This browser restores both selections, rules and the last evaluation. Saved results includes up to ten completed HTTP snapshots, the latest completed scale export and the last cleaned-up index comparison. Use Measurement to select a retained HTTP run, even after the backend restarts. Export important results before browser cleanup. Files persist under operator control. No automatic promotion. Approve a baseline through review of the reference revision, workload, data, environment, sample size, response correctness and policy. Store approved files separately from untrusted revisions. To refresh, generate a candidate under another name, compare with the existing reference, explain the change and obtain approval. A failed gate never updates a file. Delete obsolete copies through your normal file or repository workflow.

## File contracts

All files and management request bodies are limited to 256 KiB each, including the JSON wrapper. Duplicate keys and non-finite numbers are rejected. Public labels use 1–64 ASCII letters, digits, dots, underscores or hyphens, beginning with a letter or digit. Treat all files as untrusted data. Validation alone cannot authenticate provenance or detect false public labels.

- `qf-baseline-1` holds a UUID, creation time in UTC, result ID, completed state, four public context labels and a validated measurement projection. The current side may use the same portable format. HTTP stores the public plan, latency aggregates, sample count, elapsed time, failures, timeouts and statuses. Successes equal samples minus failures. No URL, credentials, headers, query values, bodies, trace SQL or database connection details are needed.
- `qf-budget-1` holds a public policy ID and a nonempty rules object. At least one rule must be required. Each rule has an exact unit, an absolute limit or relative limit or both, optional tolerance (default zero) and required flag (default true). The [example](../examples/performance/budget.json) uses required zero errors and timeouts with advisory p95. Choose application-specific limits.
- `qf-report-1` holds a fresh ID and UTC time, both snapshots, policy ID, compatibility, missing metrics, warnings, limitations, overall state and per-metric values, units, thresholds, signed differences, relative regressions, reasons and states. Evaluation is deterministic apart from generated identifiers and timestamps.

| Source | Keys | Unit | Absolute threshold |
|---|---|---|---|
| HTTP | p50, p90, p95, p99, mean | ms | maximum |
| HTTP | rps | req/s | minimum |
| HTTP | error, timeout | % | maximum |
| Runtime | queries, repeated, nplus, slow | count | maximum |
| Runtime | sql_ms | ms | maximum |
| Scale Lab | execution_ms | ms | maximum |

Values must be finite and nonnegative. Absolute counts and count tolerances are integers. Rate percentages and their point limits cannot exceed 100. For more than 10,000 measured requests, HTTP percentiles use approximate nearest ranks in logarithmic bins. The methodology is part of comparison identity. Smaller trials use exact nearest rank. Both methods include completed errors and timeouts and exclude warm-ups and cancellations. Throughput divides completions by elapsed measured seconds. Status codes are retained and checked against expected statuses during execution. Use an error rule to enforce correctness. Below 100 samples a tail warning is shown. Even larger samples can be noisy.

Runtime captures must be complete, successful HTTP 200 traces with complete analysis and no dropped events. Queries and cumulative cursor time are observed. Repeated counts sum executions beyond the first per analyzed fingerprint group. They do not establish identical parameter values. Potential N+1 and slow findings are rule outputs. The two fixed orders routes represent the same five-order workload, verified by comparing response data. Other supported demo routes retain their identity. One trace provides no timing confidence. HTTP-only results cannot establish SQL activity.

For a completed baseline-only `qf-scale-1` run, the engine takes the median of the largest scale's measured execution samples. It requires verified datasets and cleanup, matching scale sequence, query shape, parameter types, schema, generation settings, environment and trial settings. The profile digest uses public configuration, excluding literal parameter values. Verify values privately through workload identity. Indexed trials, standalone index reports and planner estimates are excluded.

## Evaluation rules

Source, workload, dataset and environment must match. HTTP also checks endpoint ID, method, benchmark environment, content and auth types, expected statuses, counts, warm-ups, concurrency, deadlines, rate cap, version and methodology. Runtime checks method, operation, rule version and detection thresholds. Different revisions are allowed. Reusing the same result ID produces a warning. Review private request equivalence separately, including imported endpoint definitions.

The signed delta is current minus baseline. Relative regression is 100 times delta divided by baseline, with the sign reversed for throughput. Negative means improvement. For error and timeout budgets the relative limit uses **percentage points** and the report also shows percent change when defined. A rise from 2% to 3% is one point and a 50% relative increase.

Absolute limits apply independently. A relative violation requires both a regression strictly above the configured limit and deterioration strictly above tolerance in the metric's native unit (points for rates). Equality passes. At zero baseline the relative percentage is null. Deterioration beyond tolerance with a required percent comparison is inconclusive. No deterioration passes that check. Point checks still work. Missing required measurements are inconclusive. Optional failures or missing values remain visible without blocking. Incompatibility takes precedence, then required failure, then inconclusive, then passed. Invalid inputs are rejected before evaluation.

No cross-trial aggregation or confidence claim is made. CPU scheduling, cache state, container allocation, transient network delays and shared runners affect timing. Keep timing policies advisory until calibrated and prefer stable correctness and query-count gates.

## Local API

GET `/api/regressions/capabilities` lists metrics, byte limit and eligible latest HTTP job. POST actions under the same prefix require loopback management protections, a fixed-length JSON body and `X-QueryFlight: 1`. Use `create` with context plus exactly one of job ID, trace ID or result object (keys `job`, `trace`, `result`). Use `validate`, `import` or `export` with a snapshot, and `budget` with a policy. POST `preview` with baseline and current, then `evaluate` with those and budget. GET `reports/{id}` or `reports/{id}/export` returns the latest evaluation until replacement or restart. No server-side path selection or baseline database. Keep the unauthenticated service loopback-only.

### Threshold precision

The evaluator compares exact ratios of accepted decimal measurements and thresholds. HTTP throughput uses the sample count divided by measured elapsed seconds. Error and timeout points use count ratios. The evaluator rounds only for report display. Two displayed numbers can appear equal on opposite sides of a boundary. Decimal JSON inputs that lose precision when converted to the supported numeric representation are rejected. Use ordinary round-trip JSON numbers. A relative change too large to represent remains undefined and cannot pass a required deterioration check beyond tolerance.
