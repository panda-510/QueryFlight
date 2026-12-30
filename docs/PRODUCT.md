# Product vision and scope

**Current scope** · See the [supported modes](../README.md#choose-your-integration) and [accepted capabilities](../evidence/acceptance/MATRIX.md). PostgreSQL experiments use synthetic rows. HTTP requests reach the authorized target. Traces require in-process integration.

## Historical vision and proposed requirements

The following planning record includes aspirations beyond the frozen product. See the [final security and integration assessment](../evidence/final-hardening/README.md) for later corrections and the current release boundary.

QueryFlight — Test your backend at tomorrow’s scale, today.

QueryFlight aims to be a plug-and-play, local-first performance engineering platform that individuals and companies can integrate into existing projects with minimal effort. The intended lifecycle is detect → analyze → simulate → optimize → verify → prevent performance regressions before production. This is product direction, not a claim of complete implementation.

The supported stack remains Python, FastAPI, SQLAlchemy 2 and PostgreSQL. SQLite stores local workspace metadata only. Runtime analysis is deterministic, without LLMs or external AI API keys. The hosted demo must never execute arbitrary user SQL, run arbitrary repositories or connect to production databases.

## Implemented baseline and subsequent milestones

Day 1 provides Docker Compose, the local dashboard, fixed synthetic shop, health checks, metadata and development CI. Day 2 provides parser-only PostgreSQL analysis, fingerprints and seven static rules in the SQL Analyzer. Day 3 adds opt-in ASGI/SQLAlchemy instrumentation, bounded in-memory request/SQL correlation, cursor timing, SQL sanitization, optional source metadata and a separate local demo. See [architecture](ARCHITECTURE.md), [static analysis](SQL_ANALYSIS.md) and [runtime contracts](RUNTIME.md).

Day 4 adds a bounded read-only Request Explorer and real guided demo over the shared collector; see [REQUEST_EXPLORER.md](REQUEST_EXPLORER.md). Day 5 adds deterministic runtime N+1/repetition/slow/cumulative candidates and a measured lazy/eager comparison; see [RUNTIME_INTELLIGENCE.md](RUNTIME_INTELLIGENCE.md). Day 6 adds PostgreSQL estimated plans; Day 7 adds a configured database-only mode; Day 8 adds a disposable sandbox and Day 9 adds [synthetic data](SYNTHETIC_DATA.md). Days 10–15 added index experiments, scale simulations, CLI, API benchmarking, budgets, CI and browser onboarding. See the [verified feature freeze](../evidence/day-15/README.md).

## Three independent integration modes

Each mode must work without requiring either of the other modes. Share result contracts and laboratory services when actual implementation warrants it.

| Mode | Intended capability | Boundaries | Current status |
|---|---|---|---|
| Database-only | Analyze SQL, execution plans and indexes without application code changes | Explicitly configured PostgreSQL connections and least-privilege access. Optimization experiments only in isolated databases. Distinguish static findings, estimated plans and measured results; EXPLAIN ANALYZE executes SQL. | Static analysis, external PostgreSQL catalog exploration and estimated plans exist. Day 8 supplies an isolated schema-only sandbox; Day 9 adds synthetic data. Index and scale experiments run on synthetic data. |
| API-only | Benchmark explicitly configured, authorized endpoints without application code changes; measure HTTP latency, throughput, status and errors | Local development/test defaults; configurable parameters, concurrency and request budgets. Explicit configuration for potentially state-changing requests. No arbitrary hosted target URLs. | Verified via authenticated HTTP. Cannot attribute internal SQL or detect runtime N+1 without additional instrumentation. |
| Full instrumentation | Minimal SDK integration for HTTP-to-SQL correlation, runtime N+1 candidates, query timing, supported source tracing and detailed runtime analysis linked to laboratory/regression workflows | Reuse Day 3 middleware, engine listeners and bounded collector. Preserve timing/privacy/lifecycle caveats. Repeated SQL is a candidate signal, not proof of N+1. | Day 3 foundation, Day 4 Explorer and Day 5 runtime candidates exist; laboratory and regression integration remain proposed. |

## Distribution and developer experience — proposed

Prefer one primary Docker-based installation workflow, eventually one-command setup, with a core CLI for initialization, profiling, benchmarking and regression testing. Existing Compose setup still requires documented environment/password preparation and image/dependency downloads.

Long-term requirements include lightweight Python and Node.js SDKs, eventually Java/Spring Boot; automatic framework, ORM and database detection; Swagger/OpenAPI, Postman collection and cURL imports; a local dashboard; GitHub, GitLab and CI/CD integration; and a VS Code extension. Only the current Python instrumentation module and dashboard exist; packaged cross-language SDKs, automatic detection, imports and the extension are proposals. PostgreSQL remains the target database; an adapter boundary does not promise additional database support.

The usability target is installation, configuration and first profiling of a supported existing project within **five minutes**, without significant architectural changes. This is unverified. Favor minimal integration code, simple configuration, clear CLI commands, guided onboarding, helpful errors, an explicit support matrix, a preconfigured demo and progressive disclosure of advanced controls. See the proposed measurement protocol in [TESTING.md](TESTING.md).

## Enterprise requirements — proposed

- Automated PR performance checks, configurable performance budgets, merge-blocking regression gates and branch-to-branch comparisons with compatible baselines. Respect repository authorization and branch protection; current CI does not enforce performance thresholds.
- Shareable sanitized reports, automatic sensitive-data masking, configurable retention, instrumentation sampling and overhead controls. Day 3 bounds/redaction are a foundation, not a comprehensive masking or configurable sampling/retention system; unquoted identifiers remain visible.
- Self-hosted and fully offline runtime operation. Initial installation may need network access unless artifacts are preloaded. Optional GitHub/GitLab integrations require network access and explicitly configured credentials; core local analysis must work without them or runtime AI. Keep credentials out of reports, traces and browser assets.
- Isolated simulation and optimization environments, explicit authorization boundaries, least privilege and no unauthorized production changes. Explicitly configured local targets do not relax hosted-demo restrictions.

## Priorities finalized by the owner on 2026-12-13

P0 is mandatory hackathon scope, not a claim of completion or authorization to start the next milestone:

- Python FastAPI/SQLAlchemy integration; PostgreSQL support; static SQL analysis.
- Request Explorer; runtime N+1 detection; full instrumentation mode.
- Basic database-only mode; basic API-only benchmarking.
- Isolated performance laboratory; synthetic data generation; index experiments; scalability simulation.
- Core CLI; Docker-based setup; GitHub Actions regression gate; performance budgets.
- Sensitive-data masking; guided demo; automated tests and documentation.

Retain the earlier concrete laboratory acceptance targets where compatible: deterministic relational datasets at 1k/10k/100k rows, bounded benchmarks reporting p50/p95 and error counts, at least one safe index experiment, saved compatible baseline comparisons and a runnable release or separately approved public demo. These remain future deliverables; no arbitrary repository execution or production experiment access is introduced. All three guided demo scenarios must use real measurements and disclose limitations.

- Day 14 requires a PostgreSQL connection UI with custom host, port, database, credentials and TLS, plus Swagger/OpenAPI and Postman collection imports. Day 15 requires acceptance against an independent application. PostgreSQL remains the only supported database engine for this release.

### P1 — optional within the challenge

Implement only after the mandatory workflow is reliable and sufficient time remains before Day 15:

- cURL import.
- Basic automatic project detection.
- Branch-to-branch performance comparisons.
- Shareable HTML/JSON reports.
- Configurable data retention.
- Configurable instrumentation sampling.
- GitLab CI integration.
- Advanced API benchmarking.

Basic automatic project detection completes the previously truncated requirement. P0's saved baseline/budget comparison does not require P1 cross-branch orchestration; P0 basic HTTP benchmarking does not imply advanced workloads or importers. P0 sensitive-data masking remains mandatory even when optional reports, retention and sampling are deferred.

### P2 — post-hackathon only

- Node.js SDK.
- Java/Spring Boot SDK.
- VS Code extension.
- Additional database engines.
- Additional ORM adapters.
- Advanced automatic framework detection.
- Enterprise team management.
- Centralized self-hosted deployment.

P2 is prohibited during the challenge. Local self-hosted Docker/offline operation remains part of the vision and P0 setup; centralized enterprise deployment is a separate future capability. The current supported stack stays FastAPI, SQLAlchemy and PostgreSQL. Earlier optional ideas such as 1M-row runs and HypoPG remain deferred and are not additional challenge commitments.

## Delivery and acceptance

The strict timeline is **20 days total**, with five release milestones after Day 15. **Day 15 is the final feature freeze; Day 20 is the absolute internal release and submission deadline.** No extra buffer or extension is available. Days 16–20 are reserved for testing, security/performance verification, packaging, documentation and final acceptance/release/submission, not new features. Follow the authoritative [daily roadmap](PLAN.md).

Prefer complete, tested functionality over feature count. Simplify ambitious work without sacrificing security, correctness or usability; report schedule risk immediately and seek approval for a smaller working P0 implementation or explicit scope reduction when needed. Never expose incomplete functionality. No speculative abstractions or unnecessary dependencies.

Acceptance requires runnable documented setup, real measurements with conditions/units/errors, explicit implementation status and verified evidence. The five-minute integration experience remains an unverified usability target. Days 1–8 were merged with owner approval. Day 9 generation is authorized for draft publication. Merge requires separate approval.

## Day 16 authorized onboarding exception

Start in Overview and choose database-only catalog inspection, API-only testing or in-process FastAPI and SQLAlchemy capture. Only the last path requires application code changes. Explore demo requires no external setup. Connections shows the local server and browser context. Settings supports cleanup. The [storage policy](SECURITY.md) defines what can resume after restart. The Day 15 freeze otherwise remains in force. Day 20 remains the deadline.

## Day 17 authorized measurement exception

Extend the existing API-only workflow to bounded single-machine workloads of up to one million total attempts, including warm-ups. Make success, throughput, rejected traffic and measurement uncertainty visible. Preserve the Day 16 setup and authorization boundary. No distributed generator or changes to the other integration modes. Day 18 is separately authorized for verification, narrow presentation guidance and confirmed defects only. The accepted backend contracts and Day 20 deadline remain unchanged.
