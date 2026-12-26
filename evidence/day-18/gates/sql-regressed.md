## Performance gate — failed

Metric | Baseline | Current | Change | Policy | Result
---|---:|---:|---:|---|---
SQL queries (count) | 2 | 6 | 4 | Required | failed — Hard absolute limit breached.
Potential N+1 findings (count) | 0 | 1 | 1 | Required | failed — Hard absolute limit breached.
Repeated fingerprint executions (count) | 0 | 4 | 4 | Advisory | inconclusive — Relative change undefined. Set an absolute limit.

Single trace. Findings are inferred. Repeated shapes do not prove equal values.
