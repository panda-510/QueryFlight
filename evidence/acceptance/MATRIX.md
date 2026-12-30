# Product acceptance matrix

Revision `8940c857ee9506e06535433b22b26dbabb2d5bab`. Each numbered row is one acceptance capability or control, not an endpoint count or single test. Fresh means directly exercised during this audit. Reused means previous evidence is the primary basis, even if inspected again. The [release record](../../docs/RELEASE_QA.md#measured-verification) and [verified CI runs](README.md#ci-and-revision) support the linked regression sources. Partial indicates a bounded gap. Scope and exclusions are in the [decision record](README.md).

## Installation and shell

| Feature | Expected behaviour | Actual behaviour | Verification method | Evidence | Status |
|---|---|---|---|---|---|
| 1. GitHub checkout and configuration | Clone develop and generate private settings without editing code | Exact revision, four random settings and file mode 0600 | **Fresh** · GitHub clone + README generator | [A](a.md)  | PASS |
| 2. Docker build and cold database initialization | Start the dashboard and both PostgreSQL services | Three healthy services after 10.936 s with cached layers | **Fresh** · Compose on free loopback ports | [A](a.md)  | PASS |
| 3. Readiness and health | Confirm PostgreSQL and SQLite independently of UI | Both ready, live and ready returned 200 | **Fresh** · Host CLI + packaged HTTP | [A](a.md) [static](static.txt) | PASS |
| 4. Host CLI installation | Run the wrapper from locked dependencies | Frozen environment with 30 packages, version 0.1.0, JSON status also worked from another directory | **Fresh** · uv + CLI | [A](a.md)  | PASS |
| 5. Restart and safe removal | Preserve existing local state and resume | Four volume names retained, same shop summary after restart | **Fresh** · Compose down and up | [A](a.md)  | PASS |
| 6. Prepared offline use | Serve the lab without internet after provisioning | Five 200 responses including eager route and matching trace, offline gates exited 0 and 5 | **Fresh** · Separate project, two internal networks | [A](a.md)  | PASS |
| 7. Full uninstall instructions | Distinguish preserving from deleting volumes | Instructions distinguish both, destructive removal deliberately not executed | **Fresh** · Documentation and non-destructive rehearsal | [A](a.md) | PARTIAL |
| 8. Seeded shop and summary | Expose all four counts, list and detail | 12 products, 8 customers, 16 orders, 32 items. Order 1 returned 200 and unknown order 404 | **Fresh** · Summary, catalog evidence and route calls | [A](a.md) [static](static.txt) | PASS |
| 9. API reference and routing | Serve docs and separate UI errors from backend errors | Docs 200, unknown page HTML 404, missing API and asset JSON 404, unknown POST 404 | **Fresh** · HTTP and OpenAPI inventory | [A](a.md) [routes](openapi-paths.txt) | PASS |

## Static SQL and instrumentation

| Feature | Expected behaviour | Actual behaviour | Verification method | Evidence | Status |
|---|---|---|---|---|---|
| 10. PostgreSQL structure and syntax | Parse supported statements and reject invalid syntax | SELECT and synthetic DML analyzed, malformed SQL, DDL and multiple statements returned distinct 422 codes | **Fresh** · Packaged POSTs and in-process API | [C](c.md) [static](static.txt) | PASS |
| 11. Static rule catalog | Surface all seven rules with advice | QF001–007 returned evidence, recommendations and unverified-runtime status | **Fresh** · Four targeted synthetic statements | [C](c.md) [static](static.txt) | PASS |
| 12. Fingerprint stability | Group equivalent structures across literal changes | Two numeric literals yielded the same fingerprint prefix 6ce11a6d3cbf4d86 | **Fresh** · Packaged analyzer and independent check | [C](c.md) [static](static.txt) | PASS |
| 13. Non-execution boundary | Avoid a database for static analysis | A nonexistent table produced a structural warning. Analyzer worked without a database and worker only parsed input | **Fresh** · Independent router + worker inspection | [C](c.md)  | PASS |
| 14. AST, CTEs and limits | Expose structure and bound complexity and concurrency | Nested structure and limit regressions covered in accepted backend and browser suites | **Reused** · Existing parser, API and editor cases | [sql](../../backend/tests/test_analysis.py) | PASS |
| 15. External FastAPI adapter | Attach SQLAlchemy listeners and a shared in-process reader | Independent host traced three route types on a disposable PostgreSQL cluster | **Fresh** · FastAPI + SQLAlchemy integration | [C](c.md)  | PASS |
| 16. Concurrent attribution | Keep overlapping calls isolated | Nine trace IDs, 36 events, no event attached to a different request | **Fresh** · Concurrent calls and detail checks | [C](c.md)  | PASS |
| 17. Explorer filtering and retention boundary | Bound pages, analyze details and avoid recursive capture | Three matching traces at page size one, no list analysis or new trace from retrieval | **Fresh** · Reader API and collector inspection | [C](c.md)  | PASS |
| 18. SQL timing and masking | Record cursor durations and fingerprints without exposing values | Header, path, query, literal and bind markers absent from serialized details | **Fresh** · Canaries + inspected event fields | [C](c.md)  | PASS |
| 19. N+1 detection | Flag structural evidence conservatively | One parent read followed by four related lookups produced QFR001 | **Fresh** · Controlled author route | [C](c.md)  | PASS |
| 20. Repetition | Group repeated shapes without asserting identical parameters | Four same-table reads triggered QFR002 | **Fresh** · Independent repeated route | [C](c.md)  | PASS |
| 21. Slow SQL | Explain observed threshold crossings | Deliberate 110 ms delay yielded 115.060–115.763 ms cursor totals and QFR003 | **Fresh** · Independent delay control | [C](c.md)  | PASS |
| 22. Cumulative SQL cost | Recognize inclusive cumulative thresholds | Regression asserts 20 ms at a 20 ms threshold and merged N+1 signals | **Reused** · Existing runtime rule tests | [runtime](../../backend/tests/test_runtime_analysis.py) | PASS |
| 23. Listener cleanup | Release connections and listeners at shutdown | Zero checkouts, listeners detached, disposable cluster stopped | **Fresh** · Integration teardown | [C](c.md)  | PASS |
| 24. Instrumentation overhead characterization | Report measured overhead with scope limits | Historical 500 samples per mode, median 0.3982 to 0.4298 ms. Current overhead not remeasured | **Reused** · Day 3 in-process single-query trial | [overhead](../day-03-benchmark.json) | PARTIAL |

## PostgreSQL and isolated experiments

| Feature | Expected behaviour | Actual behaviour | Verification method | Evidence | Status |
|---|---|---|---|---|---|
| 25. Profile creation and lifecycle | Verify, save, connect, disconnect, reconnect and remove | Operator and browser profiles exercised, profile switch and removal succeeded | **Fresh** · Packaged database workflow | [B](b.md)  | PASS |
| 26. Least privilege and invalid login | Allow reads and deny writes | SELECT allowed and four write privileges denied on each table. Bad password rejected | **Fresh** · Privilege inspection and browser | [B](b.md)  | PASS |
| 27. TLS validation | Fail closed on missing trust or mismatched host | Both negative cases returned 409, corrected configuration returned 200 | **Fresh** · Controlled connection attempts | [B](b.md)  | PASS |
| 28. Profile privacy and stale state | Avoid secret refill or silent context changes | Password remained blank on edit, stale tab rejected with 409 | **Fresh** · Two browser contexts | [B](b.md)  | PASS |
| 29. Metadata inspection and schema analysis | Resolve permitted columns, keys and indexes | Catalog metadata and schema analysis worked without disclosing sample value | **Fresh** · Browser + disposable fixture | [B](b.md)  | PASS |
| 30. Estimated source plan | Return an eligible plan without running the statement | Explicit planning returned estimates, separated from measured experiments | **Fresh** · Browser and estimator contract | [B](b.md)  | PASS |
| 31. Plan restrictions and redaction | Reject unsafe SQL and bound planning | Least-privilege, timeout, unsafe expression and error handling covered on accepted tree | **Reused** · PostgreSQL plan and integration tests | [plan](../../backend/tests/test_plans_postgres.py) | PASS |
| 32. Compatibility preview | Handle unsupported objects and missing parents | Unsupported selection refused and absent parent identified | **Fresh** · Packaged preview | [B](b.md)  | PASS |
| 33. Isolated recreation | Create only supported schema in an empty database | Empty supported table with index verified before generation | **Fresh** · Sandbox detail and fixture check | [B](b.md)  | PASS |
| 34. Serial keys and omitted defaults | Rebuild fresh identities without replaying defaults | Live R01 preview passed 3/3, three sequences aligned, timestamp default omitted | **Reused** · Owner-approved live evidence and unchanged sandbox paths | [r01](../../docs/RELEASE_QA.md#r01-live-browser-acceptance) | PASS |
| 35. Relational integrity | Preserve PKs, FKs and supported indexes | Three primary and two foreign keys validated, no orphan references, five indexes | **Reused** · Live R01 catalog inspection | [r01](../../docs/RELEASE_QA.md#r01-live-browser-acceptance) | PASS |
| 36. Seeded skewed generation | Generate bounded synthetic rows and clear them | Two verified 1,000-row seed 73 generations separated by clearing | **Fresh** · Packaged browser | [B](b.md)  | PASS |
| 37. Reproducibility and uniform distribution | Repeat identical seed and distinguish skew | Equality and distribution-change assertions on uniform 100+900 fixture | **Reused** · Generator integration test | [generator](../../backend/tests/test_sandbox.py) | PASS |
| 38. Generation limits | Refuse an aggregate over one million | 1,000,001 rejected | **Fresh** · Browser preview | [B](b.md)  | PASS |
| 39. Million-row positive control | Complete a bounded million-row fixture | One million distinct keys verified on narrow synthetic fixture, large controls passed again on approved code | **Reused** · Existing PostgreSQL evidence | [large](../../docs/SYNTHETIC_DATA.md) | PASS |
| 40. Storage and concurrency | Bound workers, reserve space and serialize conflicting operations | Storage refusal and lifecycle conflict regression controls passed | **Reused** · Existing safety and storage tests | [generator](../../backend/tests/test_sandbox.py) | PASS |
| 41. Cancellation and recovery | Rollback incomplete rows and recover safely | Real third-scale cancellation left zero rows. Confirmed clearing reset all three identities. New UI recovery responses were simulated | **Reused** · R01 live and controlled fault evidence | [r01](../../docs/RELEASE_QA.md#r01-live-browser-acceptance) | PASS |
| 42. Ownership refusal | Prevent deletion on mismatched identity or ownership | Partial creation, wrong ownership, sentinel preservation and concurrent lifecycle controls covered | **Reused** · Existing safety tests | [generator](../../backend/tests/test_sandbox.py) | PASS |
| 43. Deletion and source preservation | Remove only the owned sandbox | Ledger deleted and database absent. Source dump digest identical before and after | **Fresh** · Catalog check and SHA-256 comparison | [B](b.md)  | PASS |
| 44. Index suggestions | Surface eligible candidates with supporting evidence | External equality filter suggested customer_id. Duplicate key and covered-index controls retained | **Reused** · R01 and recommendation tests | [r01](../../docs/RELEASE_QA.md#r01-live-browser-acceptance) | PASS |
| 45. Index experiment | Compare the same synthetic workload and rollback | Sequential to index scan, 0.035 to 0.004 ms. Rollback verified and unsafe candidate refused | **Fresh** · Browser trial | [B](b.md) [index](b-index.png) | PASS |
| 46. Small-effect interpretation | Avoid unjustified improvement claims | 0.031 ms saving fell below the 0.1 ms criterion | **Fresh** · Actual experiment classification | [B](b.md) [index](b-index.png) | PASS |
| 47. Variability handling | Treat unstable measurements conservatively | Classification cases cover wide samples and inconclusive results | **Reused** · Existing experiment tests | [variance](../../backend/tests/test_experiments.py) | PASS |
| 48. Scale Lab and charts | Compare multiple sizes with verified cleanup | Paired 1k and 10k runs, equivalent results and rollback. Chart controls and baseline-only run worked | **Fresh** · Browser, one warm-up and three timed samples per arm | [B](b.md) [scale](b-scale.png) | PASS |
| 49. Scale export | Export measured evidence without filter values | Two scales exported without the filter literal | **Fresh** · Export inspection | [B](b.md)  | PASS |
| 50. Larger paired scale | Verify comparison at 100k orders | 110,100 total synthetic rows, 10 returned on both sides, 2.175 vs 0.008 ms medians | **Reused** · R01 approved measurements | [r01](../../docs/RELEASE_QA.md#r01-live-browser-acceptance) | PASS |

## Browser navigation and workspace

| Feature | Expected behaviour | Actual behaviour | Verification method | Evidence | Status |
|---|---|---|---|---|---|
| 51. Navigation and layout | Reach every supported page | 12 routes returned 200 at both widths with one main landmark, one current link and no page overflow | **Fresh** · Chromium desktop and mobile emulation | [F](f.md)  | PASS |
| 52. Keyboard and theme | Support skip link, dark default and persistent light choice | Focus moved to main, theme survived reload and editor theme followed settings | **Fresh** · Keyboard and navigation checks | [F](f.md)  | PASS |
| 53. Guided onboarding | Skip and resume setup and reach a working demo | Guide choice persisted and a live request returned five orders | **Fresh** · Fresh installation browser | [F](f.md)  | PASS |
| 54. Missing route and service recovery | Show useful recovery paths | Unknown page and refresh returned 404. Injected summary 503 recovered via keyboard retry | **Fresh** · Live routing and single simulated outage | [F](f.md)  | PASS |
| 55. Loading, empty and damaged states | Recover without stale workspace data | Busy, unavailable, stale and damaged-record cases covered by accepted browser suite | **Reused** · Workspace and foundation tests | [workspace](../../frontend/tests/workspace.spec.ts) | PASS |
| 56. Browser workspace and settings | Restore public state and clear selected records | Saved templates, trace filters, numeric settings and cleanup tested. Private values require re-entry | **Reused** · Persistence controls on same tree | [workspace](../../frontend/tests/workspace.spec.ts) | PASS |
| 57. Guided query comparison | Show actual equivalent lazy and eager results | Five orders each, 6 vs 2 queries. Healthy control issued 1 query. N+1 text included evidence and qualification | **Fresh** · Packaged capture | [F](f.md) [compare](f-comparison-1440.png) | PASS |
| 58. Trace to editor handoff | Keep source context and safe SQL | Expanded query 2 via keyboard and opened sanitized lookup with capture note | **Fresh** · Explorer navigation | [F](f.md)  | PASS |

## HTTP integration and workload execution

| Feature | Expected behaviour | Actual behaviour | Verification method | Evidence | Status |
|---|---|---|---|---|---|
| 59. Manual request configuration | Use explicit endpoints with headers and parameters | Path, query, custom header and JSON supplied to three confirmed POSTs, each 201 | **Fresh** · Packaged CLI and receiver | [D](d.md)  | PASS |
| 60. Specification discovery and imports | Preview direct URL, JSON, YAML, Swagger 2 and Postman | Supported formats produced operations without workload calls. HTML rejected with 409 | **Fresh** · Packaged import endpoint | [D](d.md)  | PASS |
| 61. Collection to benchmark | Select, configure, export and revoke a target | Selected operation handoff, unresolved variables, export and revocation covered on approved tree | **Reused** · Packaged integration test | [api](../../frontend/tests/api-benchmark.spec.ts) | PASS |
| 62. Authentication | Use runtime credentials for authorized calls | Bearer, Basic and header API key succeeded independently | **Fresh** · Checked one-call writes | [D](d.md)  | PASS |
| 63. HTTP methods and CRUD | Execute all seven methods on controlled service | POST created, GET retrieved, HEAD and OPTIONS returned no bodies, PUT replaced, PATCH changed one field, DELETE removed one row | **Reused** · PostgreSQL-backed CRUD and same-tree tests | [crud](../day-17/HTTP.md) | PASS |
| 64. Sequence validation | Require valid syntax and confirmation | Unquoted JSON exited 2 with safe advice. Quoted JSON write refused without confirmation. Form preview required confirmation | **Fresh** · CLI negative and positive previews | [D](d.md)  | PASS |
| 65. Sequence substitution | Generate distinct values including warm-ups | Five numbered inserts verified. Text, form and query-key controls also exercised | **Reused** · Independent receiver and PostgreSQL checks | [crud](../day-17/HTTP.md) | PASS |
| 66. Destination and redirect policy | Restrict network destinations and reject redirects | Unregistered port returned 409 and 302 produced only one fixture call | **Fresh** · Receipt counters and CLI | [D](d.md)  | PASS |
| 67. DNS and TLS protections | Check every answer, reject changes, pin one destination | Mixed answers, changed sets, restart and revoke controls covered. No failover permitted | **Reused** · Controlled resolution and authorization tests | [dns](../../backend/tests/test_onboarding.py) | PASS |
| 68. Workload boundary | Require explicit confirmation at 1,000 calls | No flag at 1,000 exited 2 with zero traffic. 999 accepted without it | **Fresh** · Receiver deltas | [D](d.md)  | PASS |
| 69. Confirmed checkpoint | Permit approved high-volume trial | QF_CHECKPOINT completed 100 and 1,000 at concurrency 1 and 10 with zero errors or live calls | **Reused** · Accepted checkpoint export | [checkpoint](../release-qa/fixes/checkpoint.json) | PASS |
| 70. Concurrent measurement and export | Account for starts, completions and elapsed time | 999/999 at peak 10, 4.567381 s, 218.725/s, p95 50.244 ms and p99 61.178 ms. Export matched stdout | **Fresh** · Receiver, recalculation and results CLI | [D](d.md)  | PASS |
| 71. Failures and timeout | Record HTTP and network outcomes separately | 302, 429, 503 and deliberate timeout each counted once. Seven total test starts and completions including three valid writes | **Fresh** · Fixture + 50 ms deadline | [D](d.md)  | PASS |
| 72. Rate limiting and goodput | Exclude failed completions from successful throughput | Ten sequential 429s, ten Retry-After indications and zero goodput. Rate-limit guidance appeared | **Fresh** · Real browser and rate cap | [rate](ratelimit.png) | PASS |
| 73. Cancellation and restart prevention | Reattach after refresh, stop and reuse | 100-call paced run cancelled after reload. One start observed before cancellation, next benchmark completed | **Fresh** · Browser with start-request observer | [lead](README.md#lead-checks) | PASS |
| 74. Large transport controls | Keep million-call run bounded with attributable outcomes | Corrected 10-worker trial had 1,000,000 receipts in 269.048 s. Original timeout trials remain documented | **Reused** · Historical worker-isolation control | [million](../day-17/HTTP.md#corrected-ten-worker-control) | PASS |
| 75. Endpoint authorization lifecycle | Authorize, persist, recheck and revoke | Same-tree authorization and expiry tests cover state changes. Credentials excluded from saved templates | **Reused** · Controlled browser and resolver evidence | [dns](../../backend/tests/test_onboarding.py) | PASS |

## Baselines, CLI and automation

| Feature | Expected behaviour | Actual behaviour | Verification method | Evidence | Status |
|---|---|---|---|---|---|
| 76. Create and manage references | Label real measurements and protect replacement | Keyboard creation, dismissed clear and confirmed reimport all worked | **Fresh** · Packaged Chromium | [E](e.md)  | PASS |
| 77. Budget form validation | Prevent invalid requests and preserve zero | Invalid labels, missing or lossy limits and underflow blocked locally. Zero validated and survived reload | **Fresh** · Desktop and mobile validation | [E](e.md)  | PASS |
| 78. Policy removal | Never silently restore obsolete limits | Removing the last rule followed by reload left the rule absent | **Fresh** · Browser persistence | [E](e.md)  | PASS |
| 79. Regression detection | Distinguish genuine failure from recovery | 2 to 6 queries gave +4 and 200% regression, corrected run passed | **Fresh** · Browser and offline replay | [E](e.md) [budget](e-budget.png) | PASS |
| 80. Incompatible and missing metrics | Reject unjustified comparisons | Missing p95 inconclusive, mixed sources incompatible. Both returned 6 | **Fresh** · Portable snapshots and CLI | [E](e.md)  | PASS |
| 81. Portable comparison and gates | Reproduce results across UI and CLI | Offline gate reproduced metric row, exit 5. Equality at six passed compare with 0. Markdown report available | **Fresh** · Export validation and replay | [E](e.md)  | PASS |
| 82. HTTP and scale budgets | Evaluate compatible result types on the right metric | HTTP controls returned 0/5/0. Scale-only snapshots compared largest-scale medians, paired runs excluded | **Reused** · Prior release QA and actual R01 | [r01](../../docs/RELEASE_QA.md#r01-live-browser-acceptance) | PASS |
| 83. CLI lifecycle and automation | Support reusable files, analysis, results and cancellation | Standard verification covered help, status, analysis, authorization, exports, deadline, cancellation, SIGINT and 0/2/3/4/130 | **Reused** · Previously accepted CLI script | [cli](../../scripts/check_cli.py) | PASS |
| 84. CLI independence and JSON | Run from another project directory | Fresh installed wrapper returned ready JSON from outside checkout using explicit service address | **Fresh** · External working directory | [lead](README.md#lead-checks) | PASS |
| 85. Offline budget validation | Use files without live service dependency | Reference and policy validated, offline compare and gate agreed with browser | **Fresh** · Installed CLI | [E](e.md)  | PASS |
| 86. GitHub Actions gate | Use base policy and propagate unexpected failures | Seven SHA-bound head checks, including performance, and three develop checks passed | **Reused** · Existing run records rechecked live | [ci](README.md#ci-and-revision) | PASS |

## Safety and platform boundaries

| Feature | Expected behaviour | Actual behaviour | Verification method | Evidence | Status |
|---|---|---|---|---|---|
| 87. Browser origin guard | Refuse unrelated origins | Mismatched origin returned 403 on connections list | **Fresh** · Packaged negative probe | [static](static.txt) | PASS |
| 88. Sensitive data in operational evidence | Avoid credential disclosure | No sampled secret markers in logs, reviewed captures or staged evidence. Scan limits apply | **Fresh** · Fixture value checks and visual inspection | [lead](README.md#lead-checks) | PASS |
| 89. Process and resource controls | Bound traces, requests and worker lifetimes | Historical large controls released permits and workers. Time and resource limits are machine-specific | **Reused** · HTTP worker measurements and safety regressions | [million](../day-17/HTTP.md#corrected-ten-worker-control) | PASS |
| 90. HTTP stop attribution | Distinguish shutdown from operator intent | Shutdown can still be labeled operator cancellation. No observed counter or cleanup error | **Reused** · Known QF-R08 diagnostic issue | [qa](../../docs/RELEASE_QA.md) | PARTIAL |
