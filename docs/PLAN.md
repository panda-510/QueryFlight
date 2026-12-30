# Strict 20-day roadmap

**Day 19 checkpoint** · The owner accepted the [preparation audit](../evidence/acceptance/README.md). Documentation and adoption preparation only. Day 15 remains the feature freeze. Day 20 remains pending and the absolute deadline.

Authoritative owner-approved schedule as of 2026-12-25. Day 15 closes feature development. Five release milestones remain after the freeze. QueryFlight must be completed, tested, documented, packaged and submitted within these 20 days. **Day 15 is the final feature freeze. Day 20 is the absolute internal release and submission deadline.** There is no additional buffer or deadline extension. Day numbers are project milestones; no calendar start date is inferred.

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
| 8 | Isolated database sandbox | Merged through PR #9. Schema-only recreation, identity-checked lifecycle and mobile/desktop lab workflow |
| 9 | Synthetic data generation | Merged through PR #10 — deterministic relational fixtures with integrity, size bounds and reproducibility |
| 10 | Index experimentation | Merged through PR #11 — allowlisted index experiment with identical workloads, actual measurements and cleanup |
| 11 | Scalability simulation | Merged through PR #12 — bounded growth experiments, comparable workload conditions and honest uncertainty |
| 12 | Core CLI and basic API-only benchmarking | Merged in [PR #13](https://github.com/panda-510/QueryFlight/pull/13) — status, analyze, benchmark, results and cancellation with reusable endpoint definitions and authorized local/test HTTP workloads, bounded parameters/concurrency/requests, latency, throughput, statuses and errors |
| 13 | Performance budgets and CI/CD regression gates | Completed via [PR #14](https://github.com/panda-510/QueryFlight/pull/14) — compatible saved baselines, configurable budgets and a verified GitHub Actions gate; complete CLI regression flow. Cross-branch comparison and GitLab integration are optional P1. |
| 14 | Integration workflows and developer onboarding | [Merged via PR #15](https://github.com/panda-510/QueryFlight/pull/15) — dynamic PostgreSQL UI with host, port, database, credentials and TLS, Swagger/OpenAPI and Postman imports, external onboarding |
| 15 | Product integration, UI polish and feature freeze | [Independent application acceptance and feature freeze](../evidence/day-15/README.md) — PostgreSQL, authenticated API, tracing, synthetic experiments and budget controls |
| 16 | Comprehensive functional and integration testing | Merged in [PR #17](https://github.com/panda-510/QueryFlight/pull/17) at 1e699b5. Owner-approved UI consistency, guided setup, grouped navigation, connection management, persistent workspace and API approvals, integration compatibility and regression verification. See [Day 16](../evidence/day-16/README.md) |
| 17 | Security review and performance verification | Owner-approved scalable HTTP benchmarking, observability, deterministic request bodies, single-request validation, HTTP method and configuration verification against disposable PostgreSQL, related UX and safety verification. [Measurement record](../evidence/day-17/README.md) |
| 18 | Docker packaging and installation verification | [Verification record](../evidence/day-18/README.md) — fresh checkout, prepared offline runtime, regression and safety checks, owner-authorized presentation guidance and independent review. Human usability acceptance pending |
| 19 | Documentation, demonstration and Codex evidence pack | Documentation and evidence prepared for owner review. [Submission fields](SUBMISSION.md) await final public URLs. |
| 20 | Final acceptance, release and submission | Planned — final acceptance and authorized release/submission within the absolute deadline |

## Dependencies and scope controls

[PRODUCT.md](PRODUCT.md) defines mandatory P0, optional P1 and post-hackathon P2. Reuse Day 3 instrumentation and current module boundaries. Days 1–14 are merged. Day 13 added offline comparisons, runtime budgets and a GitHub Actions gate.

- Deliver complete, tested P0 workflows before optional features. P1 is allowed only when the mandatory workflow is reliable and sufficient time remains before the freeze. Do not implement P2 during this challenge.
- Days 16–20 are reserved for verification, necessary defect fixes, packaging, documentation and release/submission. They cannot be consumed by new feature work or used as a contingency extension.
- Preserve security, correctness and usability. Do not expose incomplete functionality, create speculative abstractions or add unnecessary dependencies. Report schedule risks immediately.
- If a mandatory capability becomes infeasible, propose a smaller complete implementation or explicit scope reduction for owner approval. Do not silently drop P0, move it after the freeze or extend the deadline.
- Masking, authorization, least privilege, bounded execution and cleanup apply throughout, not just on Day 17. Day 8 supplies an isolated schema-only PostgreSQL sandbox; Day 9 adds bounded synthetic data. Day 6 plans remain estimates, not measured results.
- Index/scale experiments need a minimal internal benchmark executor and matching workload metadata by Days 10–11. Day 12 adds the user-facing CLI and basic API-only workflow; avoid duplicating benchmark logic. Day 13 adds budget/regression evaluation to that CLI.
- Publication and release still follow repository approval rules. The Day 16 exception covers UI consistency, UX, frontend state, confirmed compatibility defects, guided integration paths, connection management, persistent workspace, saved origins and security regression coverage. Preserve the previously authorized HTTP DNS exception. Day 16 is complete. Limit the Day 17 exception to the HTTP work above. The owner separately authorized Day 18 verification, confirmed defect fixes, narrowly scoped presentation and deterministic guidance. Day 17 merged through #18 at 32470d7. The owner authorized #19 subject to correcting direct unknown-page navigation, verifying the effective Day 18 diff and passing all merge gates. Stop before Day 19.

## Feasibility and evidence

The Day 15 feature set and public contracts are frozen. Preserve PostgreSQL-only target support, local single-process boundaries, setup and HTTP authorization, instrumented tracing, synthetic experiments and the existing versioned CLI and regression formats. No new features without explicit owner approval. Remaining risks include cross-platform installation, package size, project licensing and human onboarding. The timed browser workflow was automated with prerequisites ready. See the [acceptance matrix](../evidence/day-15/README.md).

Historical decisions, plans and test results remain in [PROGRESS.md](PROGRESS.md), [DECISIONS.md](DECISIONS.md) and [the evidence log](../evidence/LOG.md), with superseded instructions identified. Starter prompts are historical references, not an alternate schedule. The roadmap finalization itself was documentation-only; the later Day 4 implementation is recorded in PROGRESS.md.

## Mandatory UI-first acceptance criteria

Day 14 must let developers complete ordinary supported onboarding in the browser without editing QueryFlight source or environment files. See [tested workflows and boundaries](EXTERNAL_INTEGRATION.md) and [verification evidence](../evidence/LOG.md).

- **Connect Database** must support a custom PostgreSQL connection name, hostname, port, database, username, password and TLS configuration. Provide test connection, connect, disconnect, edit and remove actions. Support authorized local, Docker and remote PostgreSQL targets with secure server-side credential handling, read-only source inspection and the existing isolated synthetic sandbox. Never redirect external applications to a sandbox automatically.
- **Import APIs** must support a Swagger/OpenAPI specification URL, OpenAPI JSON and YAML uploads, Postman collection JSON and manual endpoint configuration. Preview collections before endpoint selection. Support base URL configuration, authentication, runtime variables, path and query parameters, headers and bodies. Provide secure browser-based target authorization. Preserve network policy, DNS pinning, certificate and hostname verification and credential privacy. Imports must never execute endpoint requests automatically. Hand selected endpoints to the Day 12 benchmark engine and results to the Day 13 regression engine.

Day 15 remains the independent application acceptance checkpoint and feature freeze. Days 16–20 remain reserved for verification, security, packaging, documentation and release. The Day 19 public README must guide developers from installation through connecting their own PostgreSQL database, importing APIs, benchmarking and configuring regression checks. Preserve tested examples, portable links, screenshots, measured HTTP and SQL reports, security guidance and limitations. Prepare a professional LinkedIn launch announcement for release by Day 20. Claims must reflect verified capabilities.
