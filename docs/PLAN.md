# Strict 20-day roadmap

Authoritative owner-approved schedule as of 2026-12-18. Days 1–7 are merged; Day 8 is the current milestone, with **13 days remaining including Day 8** and eight feature-development milestones remaining including today. QueryFlight must be completed, tested, documented, packaged and submitted within these 20 days. **Day 15 is the final feature freeze. Day 20 is the absolute internal release and submission deadline.** There is no additional buffer or deadline extension. Day numbers are project milestones; no calendar start date is inferred.

## Authoritative daily milestones

| Day | Milestone | Status / acceptance focus |
|---|---|---|
| 1 | Project foundation | Completed — [PR #1](https://github.com/panda-510/QueryFlight/pull/1): runnable dashboard, shop, databases, health, Compose and CI |
| 2 | Static SQL Analyzer | Completed — [PR #2](https://github.com/panda-510/QueryFlight/pull/2): bounded parser-only analysis and UI |
| 3 | Runtime instrumentation | Completed — [PR #3](https://github.com/panda-510/QueryFlight/pull/3): request/SQL correlation, sanitization, isolation and measured overhead |
| 4 | Request Explorer | Completed — [PR #5](https://github.com/panda-510/QueryFlight/pull/5), merged as `caf5d7f`; bounded read-only list/detail, real guided demo and privacy regressions. |
| 5 | Runtime N+1 detection | Completed — [PR #6](https://github.com/panda-510/QueryFlight/pull/6), merged as `86860c2`; deterministic runtime findings, groups and the real lazy/eager comparison. |
| 6 | PostgreSQL execution plan analysis | Completed — [PR #7](https://github.com/panda-510/QueryFlight/pull/7): bounded estimated JSON plans and least-privilege planning access |
| 7 | Database-only integration | Completed — [PR #8](https://github.com/panda-510/QueryFlight/pull/8): operator-configured, read-only PostgreSQL source profile and catalog-only exploration |
| 8 | Isolated database sandbox | Implemented and locally verified on `feature/day-08-isolated-sandbox`; draft PR publication pending. Schema-only recreation, identity-checked lifecycle and mobile/desktop lab workflow |
| 9 | Synthetic data generation | Planned — deterministic relational fixtures with integrity, size bounds and reproducibility |
| 10 | Index experimentation | Planned — allowlisted index experiment with identical workloads, actual measurements and cleanup |
| 11 | Scalability simulation | Planned — bounded growth experiments, comparable workload conditions and honest uncertainty |
| 12 | Core CLI and basic API-only benchmarking | Planned — initialization/profiling/benchmark/regression entry points as available; authorized local/test HTTP workloads, bounded parameters/concurrency/requests, latency, throughput, statuses and errors |
| 13 | Performance budgets and CI/CD regression gates | Planned — compatible saved baselines, configurable budgets and a verified GitHub Actions gate; complete CLI regression flow. Cross-branch comparison and GitLab integration are optional P1. |
| 14 | Integration workflows and developer onboarding | Planned — three independent mode journeys, minimal supported-project setup, guided demo and measured onboarding trial |
| 15 | Product integration, UI polish and feature freeze | Planned — complete P0 integration, usability/accessibility and state handling; final feature freeze |
| 16 | Comprehensive functional and integration testing | Planned — verify completed workflows and regressions; fix defects only |
| 17 | Security review and performance verification | Planned — verify masking, authorization, isolation, bounds and reproducible measurements; fix defects only |
| 18 | Docker packaging and installation verification | Planned — verify release artifacts, fresh installation and prepared offline runtime; no new features |
| 19 | Documentation, demonstration and Codex evidence pack | Planned — reconcile supported capabilities, limitations, actual runs and submission links |
| 20 | Final acceptance, release and submission | Planned — final acceptance and authorized release/submission within the absolute deadline |

## Dependencies and scope controls

[PRODUCT.md](PRODUCT.md) defines mandatory P0, optional P1 and post-hackathon P2. Reuse Day 3 instrumentation and current module boundaries. Days 1–7 are merged. Day 8 implementation, branch publication and draft PR are authorized; merging still requires separate approval.

- Deliver complete, tested P0 workflows before optional features. P1 is allowed only when the mandatory workflow is reliable and sufficient time remains before the freeze. Do not implement P2 during this challenge.
- Days 16–20 are reserved for verification, necessary defect fixes, packaging, documentation and release/submission. They cannot be consumed by new feature work or used as a contingency extension.
- Preserve security, correctness and usability. Do not expose incomplete functionality, create speculative abstractions or add unnecessary dependencies. Report schedule risks immediately.
- If a mandatory capability becomes infeasible, propose a smaller complete implementation or explicit scope reduction for owner approval. Do not silently drop P0, move it after the freeze or extend the deadline.
- Masking, authorization, least privilege, bounded execution and cleanup apply throughout, not just on Day 17. Day 8 supplies an isolated schema-only PostgreSQL sandbox; Day 9 may add bounded synthetic data only after its own authorization. Day 6 plans remain estimates, not measured results.
- Index/scale experiments need a minimal internal benchmark executor and matching workload metadata by Days 10–11. Day 12 adds the user-facing CLI and basic API-only workflow; avoid duplicating benchmark logic. Day 13 adds budget/regression evaluation to that CLI.
- Publication and release still follow repository approval rules. The owner authorized Day 8 implementation, feature push and a draft PR; merge and any product release still require explicit approval.

## Feasibility and evidence

The largest remaining risks are completing isolated experiments and useful three-mode workflows before the freeze, then delivering reliable CLI/budget/onboarding integration on Days 12–15. Prefer the basic P0 workflows, one controlled index experiment and bounded fixture sizes; defer all P1 if needed. Any reduction to mandatory acceptance requires approval. The five-minute integration target is unverified and is measured, not assumed.

Historical decisions, plans and test results remain in [PROGRESS.md](PROGRESS.md), [DECISIONS.md](DECISIONS.md) and [the evidence log](../evidence/LOG.md), with superseded instructions identified. Starter prompts are historical references, not an alternate schedule. The roadmap finalization itself was documentation-only; the later Day 4 implementation is recorded in PROGRESS.md.
