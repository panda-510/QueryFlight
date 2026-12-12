# Milestone plan

## Completed baseline

| Milestone | Delivered scope | Reference |
|---|---|---|
| Day 1 — foundation | Dashboard, fixed shop, databases, health, Docker Compose and development CI | [PR #1](https://github.com/panda-510/QueryFlight/pull/1) |
| Day 2 — SQL analysis engine | PostgreSQL static parsing, fingerprints, rules, bounded API and analyzer UI | [PR #2](https://github.com/panda-510/QueryFlight/pull/2) |
| Day 3 — runtime foundation | Request/SQL correlation, isolation, sanitization, bounded collection, local demo and overhead experiment | [PR #3](https://github.com/panda-510/QueryFlight/pull/3), merged as `14d4aeb` |

## Revised dependency roadmap — proposed, not implementation approval

The owner's 2026-12-12 update establishes broader P0 requirements and a 20-day deadline. [PRODUCT.md](PRODUCT.md) is the priority source. This sequence replaces the provisional Day 4–10 feature assignments; it does not assign new dates or authorize Day 4.

| Sequence | P0 work and dependencies | Completion evidence required |
|---|---|---|
| 1. Make traces useful | Request Explorer and conservative runtime N+1 findings over Day 3 contracts/collector | Real request/query journey; candidate evidence, false-positive tests and isolation/redaction regressions |
| 2. Independent inputs | Basic database-only configuration/analysis with least privilege; basic API-only workloads with authorization, state-change configuration and budgets. Neither requires the SDK. | Static/estimated/measured labels; controlled PostgreSQL plans; actual HTTP latency, throughput, statuses/errors and execution bounds |
| 3. Isolated laboratory | Deterministic relational synthetic data, bounded scale jobs and cleanup; benchmark execution with controlled workloads from the appropriate mode | Reproducible datasets, isolation/quotas, warmup, sample counts, concurrency, errors and environment records |
| 4. Optimization and growth | Index experiments and scalability simulation using identical workloads; connect instrumented traces to laboratory analysis | Real before/after results, matching data/workloads, cleanup and uncertainty; no promised speedup |
| 5. Regression prevention | Compatible baselines, performance budgets and branch comparisons needed for a basic GitHub Actions gate; core CLI for initialization/profiling/benchmark/regression flows | Reproducible local/CI invocation, compatibility checks, deterministic budget cases and an actual gate run |
| 6. Usable release | Primary Docker setup, guided demo, support documentation, tests and release verification; masking throughout preceding slices | Fresh setup and three-mode journeys, privacy checks on stored/displayed/exported data, onboarding trial and actual release evidence |

Full instrumentation grows from the existing module. Privacy, authorization, timeouts, workload budgets and cleanup are acceptance criteria for every applicable slice, not deferred until release. Share contracts only when implemented consumers justify them. Node.js/Java adapters, GitLab connectors, VS Code and advanced enterprise capabilities remain proposals without dates.

P1 imports (OpenAPI, Postman and cURL) follow verified P0 if time remains. The attachment's final “Basic automatic project” bullet is incomplete; its scope/priority needs clarification.

## Scheduling and approval constraints

- The 20-day deadline does not establish a calendar start/end date in this update. No new delivery dates are asserted.
- AGENTS.md still requires stopping feature additions after Day 8 except for release correctness. The owner has not explicitly revised that freeze. Expanded P0 needs a schedule/freeze decision before committing to later feature days; document feasibility risk rather than silently weakening P0 or extending feature work.
- Day 4 remains unstarted pending separate scope approval. A bounded read-only Request Explorer is a proposed next slice, not authorization.
- Preserve meaningful feature commits and actual evidence. Publication, merge and release/hosting require approval. This requirements update includes no implementation, adapter scaffolding or refactoring.

Historical Day 1–3 plans and verification remain in [PROGRESS.md](PROGRESS.md) and [the evidence log](../evidence/LOG.md); the original ten-day plan remains in Git history.
