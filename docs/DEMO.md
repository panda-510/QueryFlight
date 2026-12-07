# Demo scenarios
1. N+1: orders endpoint loads related customers lazily; compare with eager loading. Show measured query count and same response semantics.
2. Missing index: filter orders by fixed selective predicate at increasing dataset sizes; capture plan and latency; create allowlisted index in disposable DB; repeat same workload and report actual result even if slower.
3. Regression: save baseline from optimized endpoint, run inefficient variant under matching conditions, show threshold result and evidence. No fabricated values.
Demo script: open overview → trace → finding → scale chart → index experiment → baseline comparison. Record actual run IDs and environment. Reset synthetic fixture before demo. Keep a local runnable fallback if hosting fails.
