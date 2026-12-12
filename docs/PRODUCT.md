# Product vision and scope

QueryFlight — Test your backend at tomorrow’s scale, today.

QueryFlight aims to be a plug-and-play, local-first performance engineering platform that individuals and companies can integrate into existing projects with minimal effort. The intended lifecycle is detect → analyze → simulate → optimize → verify → prevent performance regressions before production. This is product direction, not a claim of complete implementation.

The supported stack remains Python, FastAPI, SQLAlchemy 2 and PostgreSQL. SQLite stores local workspace metadata only. Runtime analysis is deterministic, without LLMs or external AI API keys. The hosted demo must never execute arbitrary user SQL, run arbitrary repositories or connect to production databases.

## Implemented baseline after Day 3

Day 1 provides Docker Compose, the local dashboard, fixed synthetic shop, health checks, metadata and development CI. Day 2 provides parser-only PostgreSQL analysis, fingerprints and seven static rules in the SQL Analyzer. Day 3 adds opt-in ASGI/SQLAlchemy instrumentation, bounded in-memory request/SQL correlation, cursor timing, SQL sanitization, optional source metadata and a separate local demo. See [architecture](ARCHITECTURE.md), [static analysis](SQL_ANALYSIS.md) and [runtime contracts](RUNTIME.md).

Request Explorer, runtime N+1 detection, execution plans, a general benchmark runner, simulation, index experiments, CLI, performance budgets and regression gates are not implemented. Existing development CI is not a performance regression gate. The Day 3 overhead experiment is not an API-only benchmarking product.

## Three independent integration modes — proposed

Each mode must work without requiring either of the other modes. Share result contracts and laboratory services when actual implementation warrants it.

| Mode | Intended capability | Boundaries | Current status |
|---|---|---|---|
| Database-only | Analyze SQL, execution plans and indexes without application code changes | Explicitly configured PostgreSQL connections and least-privilege access. Optimization experiments only in isolated databases. Distinguish static findings, estimated plans and measured results; EXPLAIN ANALYZE executes SQL. | Parser-only analysis exists; connected database-only workflow and plan/index analysis are proposed. |
| API-only | Benchmark explicitly configured, authorized endpoints without application code changes; measure HTTP latency, throughput, status and errors | Local development/test defaults; configurable parameters, concurrency and request budgets. Explicit configuration for potentially state-changing requests. No arbitrary hosted target URLs. | Proposed; cannot attribute internal SQL or detect runtime N+1 without additional instrumentation. |
| Full instrumentation | Minimal SDK integration for HTTP-to-SQL correlation, runtime N+1 candidates, query timing, supported source tracing and detailed runtime analysis linked to laboratory/regression workflows | Reuse Day 3 middleware, engine listeners and bounded collector. Preserve timing/privacy/lifecycle caveats. Repeated SQL is a candidate signal, not proof of N+1. | Day 3 foundation exists; Explorer, N+1, laboratory and regression integration remain proposed. |

## Distribution and developer experience — proposed

Prefer one primary Docker-based installation workflow, eventually one-command setup, with a core CLI for initialization, profiling, benchmarking and regression testing. Existing Compose setup still requires documented environment/password preparation and image/dependency downloads.

Long-term requirements include lightweight Python and Node.js SDKs, eventually Java/Spring Boot; automatic framework, ORM and database detection; Swagger/OpenAPI, Postman collection and cURL imports; a local dashboard; GitHub, GitLab and CI/CD integration; and a VS Code extension. Only the current Python instrumentation module and dashboard exist; packaged cross-language SDKs, automatic detection, imports and the extension are proposals. PostgreSQL remains the target database; an adapter boundary does not promise additional database support.

The usability target is installation, configuration and first profiling of a supported existing project within **five minutes**, without significant architectural changes. This is unverified. Favor minimal integration code, simple configuration, clear CLI commands, guided onboarding, helpful errors, an explicit support matrix, a preconfigured demo and progressive disclosure of advanced controls. See the proposed measurement protocol in [TESTING.md](TESTING.md).

## Enterprise requirements — proposed

- Automated PR performance checks, configurable performance budgets, merge-blocking regression gates and branch-to-branch comparisons with compatible baselines. Respect repository authorization and branch protection; current CI does not enforce performance thresholds.
- Shareable sanitized reports, automatic sensitive-data masking, configurable retention, instrumentation sampling and overhead controls. Day 3 bounds/redaction are a foundation, not a comprehensive masking or configurable sampling/retention system; unquoted identifiers remain visible.
- Self-hosted and fully offline runtime operation. Initial installation may need network access unless artifacts are preloaded. Optional GitHub/GitLab integrations require network access and explicitly configured credentials; core local analysis must work without them or runtime AI. Keep credentials out of reports, traces and browser assets.
- Isolated simulation and optimization environments, explicit authorization boundaries, least privilege and no unauthorized production changes. Explicitly configured local targets do not relax hosted-demo restrictions.

## Priorities from the 2026-12-12 owner update

P0 is mandatory hackathon scope, not a claim of completion or authorization to start the next milestone:

- Python FastAPI/SQLAlchemy integration; PostgreSQL support; static SQL analysis.
- Request Explorer; runtime N+1 detection; full instrumentation mode.
- Basic database-only mode; basic API-only benchmarking.
- Isolated performance laboratory; synthetic data generation; index experiments; scalability simulation.
- Core CLI; Docker-based setup; GitHub Actions regression gate; performance budgets.
- Sensitive-data masking; guided demo; automated tests and documentation.

Retain the earlier concrete laboratory acceptance targets where compatible: deterministic relational datasets at 1k/10k/100k rows, bounded benchmarks reporting p50/p95 and error counts, at least one safe index experiment, saved compatible baseline comparisons and a runnable release or separately approved public demo. These remain future deliverables; no arbitrary repository execution or production experiment access is introduced. All three guided demo scenarios must use real measurements and disclose limitations.

P1 is optional within the 20-day deadline and follows P0: Swagger/OpenAPI, Postman collection and cURL imports. The supplied attachment ends at “Basic automatic project”; that incomplete priority item awaits clarification. Automatic detection remains a proposed requirement from the complete distribution section, without an invented P1 definition.

Node.js, Java/Spring Boot, GitLab-specific integration, VS Code and remaining enterprise capabilities have no assigned delivery milestone in the supplied update. Do not promise their delivery within 20 days. The former P1 classification of CLI and CI regression gates is superseded: both are now P0. Earlier optional ideas such as 1M-row runs and HypoPG remain deferred, without a new commitment.

Acceptance requires runnable documented setup, real measurements with conditions/units/errors, explicit implementation status and verified evidence. The [roadmap](PLAN.md) orders dependencies and records scheduling constraints. Day 4 requires a separate implementation request.
