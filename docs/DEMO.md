# Demo scenarios

## Available after Day 4

Start the documented Compose environment. Open Overview → **Explore runtime demo** → **Generate demo traffic**. Select a captured request, expand its SQL, copy sanitized SQL or open it in SQL Analyzer. This generates three real, fixed local requests through the mounted Day 3 app: one query, three queries and an intentional SQL failure/HTTP 503. Read-only trace retrieval shares its bounded collector in the same process. See [REQUEST_EXPLORER.md](REQUEST_EXPLORER.md) for limits, timing meanings and process boundaries. No terminal interaction is needed after startup, no arbitrary target is accepted, and no performance values are hardcoded.

## Planned later scenarios — not implemented

The scenarios below describe the longer-term laboratory and regression workflow, not currently available demo capabilities. Do not present them as working or replace them with simulated metrics.

1. N+1: orders endpoint loads related customers lazily; compare with eager loading. Show measured query count and same response semantics.
2. Missing index: filter orders by fixed selective predicate at increasing dataset sizes; capture plan and latency; create allowlisted index in disposable DB; repeat same workload and report actual result even if slower.
3. Regression: save baseline from optimized endpoint, run inefficient variant under matching conditions, show threshold result and evidence. No fabricated values.
Demo script: open overview → trace → finding → scale chart → index experiment → baseline comparison. Record actual run IDs and environment. Reset synthetic fixture before demo. Keep a local runnable fallback if hosting fails.
