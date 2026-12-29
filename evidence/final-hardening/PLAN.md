# Initial investigation and remediation order

Baseline 8940c85, PR 21 merged. Isolated backend without database flags yielded 395 passes and 54 skips. Source of findings is the owner brief. Original severities and the underlying report were unavailable at intake. Ratings here are independent. No production traffic or source mutation authorized.

1. SEC01–04 and 06. Main app has uneven local request policies, particularly plans and bodyless actions. Add one ASGI boundary, coordinate browser and CLI callers, preserve generation checks and Swagger access. Check negative and positive controls.
2. SEC05. Named table checks do not establish descendant safety. Fail closed for inheritance, partitions, unsupported referential actions and unsafe role grants. Parser probe showed ORDER BY 1 becoming a bound literal. Preserve positional semantics or explicitly reject. Classify server SQL errors without echoing values.
3. Integration. Local probes found quoted fingerprints colliding, namespace and worker launch failures, source attribution drift and inconsistent imported headers and media. Correct only supported contracts. Keep limits, private inputs, redirect refusal and network pins.
4. SEC07–08. Constrain the already non-root app service. Check temporary CA retirement, IndexedDB failure reporting, operator lifecycle and file permissions.
5. Verify isolated PostgreSQL, real HTTP and packaged browser workflows, independent host and workload controls. Compare resource use with earlier evidence. Record residuals and review status before any release decision.
