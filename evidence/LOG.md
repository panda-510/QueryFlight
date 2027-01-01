# Evidence log

Historical entries retain the instructions and results observed at the time. The 2026-12-13 owner-approved strict roadmap supersedes prior scheduling/freeze decisions and resolves the truncated P1 requirement; see the finalization entry below and [PLAN.md](../docs/PLAN.md). Earlier publication restrictions describe their snapshots, not the current authorization.
For each session record: date; lifecycle stage; model/effort (or unknown); capability used; prompt or sanitized excerpt; actual output; tests and results; commit/PR/CI link; human decision; limitations.

## 2026-12-16 — Day 7 database-only integration

Codex desktop. The available tool output did not expose a model identifier or token-usage count; these remain unknown. No subagents were used. Repository `performance-verification` and `ui-review` skills had already been applied for the interrupted milestone session.

### Understand

Read the supplied Day 7 requirements and the current `AGENTS.md`, `docs/PRODUCT.md`, `docs/PLAN.md`, `docs/ARCHITECTURE.md`, `docs/UI.md`, `docs/TESTING.md`, and `docs/GIT.md`. Recovered `feature/day-07-database-integration` at the unchanged Day 6 merge base `3c58580`; no staged changes or Day 7 commits existed. Preserved all pre-existing implementation edits. Confirmed `queryflight-test-db-1` was already running and healthy. An initial sandbox Docker socket call was denied; approved read-only inspection confirmed the existing service. The branch retains Day 15 feature freeze and Day 20 deadline; 14 days remain including Day 7.

### Plan

Complete only missing Day 7 pieces: verify the existing environment-configured profile, close security and lifecycle edge cases, make catalog/schema analysis conservative and bounded, preserve the Day 6 plan safety rules for explicitly enabled external profiles, finish the independent synthetic TLS PostgreSQL fixture and Database Explorer, add regression coverage/docs/evidence, then perform complete local verification and publish a draft PR. Do not create a second test database, remove unrelated containers/volumes, merge or begin Day 8.

### Build and review findings

The recovered implementation already contained the external profile configuration and secret handling, role verification, allowlisted schemas, read-only sessions, catalog APIs, external estimated-plan selection, frontend Database Explorer and CI Compose-browser changes. Completed missing caps/disclosures, conservative handling of ambiguous/missing schema scope and qualified `SELECT *`, request sequencing, setup guide and the SQL-based fixture initializer. The app receives only the public TLS certificate; the fixture's private key remains in a separate volume.

Actual failures found and fixed during verification:

- The disposable `test-db` host was permitted to disable TLS in one validator but then rejected by the remote-TLS condition. Corrected the explicit fixture exception and moved config validation before creating temporary DB objects.
- Schema-analysis response validation omitted `postgres_version`, causing a 500. Added the typed response field. Quoted SQL identifiers now return insufficient context rather than risk case-folding mismatches.
- The external plan validator rewrote qualified table names to `public`; preserved the explicitly allowed schema. Plan metadata validation also treated a three-column row as a scalar; it now reads the row tuple.
- The shell fixture initializer could not execute as a host-mounted entrypoint script in Docker Desktop. Replaced it with a `.sql` initializer that receives its password through psql's environment variable mechanism.
- Fixed UI pagination/detail cap disclosures, an initial-fetch lint/state issue, and Day 6 browser selectors affected by the external-profile label. The database UI test now runs its shared process-local lifecycle once and resizes to mobile rather than allowing a duplicate browser project to race/disconnect the profile.

No requirement was reduced. No arbitrary client-selected connection destination, production access, `EXPLAIN ANALYZE`, target-side DDL or application-record browsing was introduced. Known limitations are documented: one active in-memory profile per process, no multi-worker state sharing or auth, conservative schema resolution, stale/unavailable catalog row estimates, bounded metadata/pagination, and no setup-time claim.

### Local verification

- Final full backend suite in the existing disposable Compose test service: **223 passed**, one existing Starlette/httpx deprecation warning. This included **3 real Day 7 PostgreSQL tests** provisioning a random temporary schema/login, verifying privileges and metadata, checking schema observations and an external estimated plan, rejecting unsafe SQL/writes/out-of-scope plan column qualifiers, handling quoted identifiers conservatively, asserting unchanged fixture row counts, disconnecting and cleaning the temporary objects.
- Earlier offline targeted backend regression: **34 passed, 3 PostgreSQL-dependent tests skipped** because `RUN_POSTGRES_TESTS` was not set in the host environment. This is superseded by the full Docker result above.
- Ruff lint and formatting: passed. Frontend ESLint and TypeScript checks passed. Production frontend build passed; Vite emitted its existing chunk-size advisory (834.30 kB JS / 267.25 kB gzip).
- Isolated project `qf-day7-verification`, using separate local ports, built successfully; managed PostgreSQL, the optional synthetic TLS PostgreSQL database and the QueryFlight app all reached healthy status. The browser verified the self-signed TLS profile with `verify-full`, actual schema/table/index metadata and external plan output. Existing `queryflight-app-1`, `queryflight-db-1` and `queryflight-test-db-1` were not deleted or recreated.
- Complete Playwright suite: **39 passed, 1 skipped**. The skipped test is the duplicate mobile-project database lifecycle against one shared process-local external profile; the passing integration test captures desktop and 390×844 mobile screenshots in one workflow. Chromium initially failed before tests under sandbox restrictions; rerun with required local process permission passed. No application console errors were reported in the database workflow.
- Visually inspected [desktop database explorer](screenshots/day-07-external-database-desktop.png) and [mobile database explorer](screenshots/day-07-external-database-mobile.png). They show actual PostgreSQL catalog names/constraints/indexes, do not expose records, and wrap without horizontal mobile overflow. Planner row statistics correctly display unavailable when the synthetic fixture has not generated catalog estimates.

### Publication and external review

Pushed `feature/day-07-database-integration` to `origin` at `bfa022bab7d99914285c26a813841d97e30606df`. The implementation is recorded in four commits: `6279fe6` restricted PostgreSQL profile/catalog API; `2089ad7` Database Explorer and Analyzer context; `7246613` TLS-backed Compose fixture and CI setup; `bfa022b` docs/evidence/screenshots. Opened [draft PR #8](https://github.com/panda-510/QueryFlight/pull/8) targeting `develop`. The PR remains a draft and is unmerged.

Observed PR head `bfa022bab7d99914285c26a813841d97e30606df`, target `develop`, state `OPEN`, and mergeability `MERGEABLE`. All three required GitHub Actions jobs passed on that exact PR head: [backend](https://github.com/panda-510/QueryFlight/actions/runs/49872426289/job/153685958062), [frontend](https://github.com/panda-510/QueryFlight/actions/runs/49872426289/job/153685957446), and [compose-browser](https://github.com/panda-510/QueryFlight/actions/runs/49872426289/job/153685958147). The separate push run [49872283620](https://github.com/panda-510/QueryFlight/actions/runs/49872283620) also passed all three jobs. The PR Compose-browser job completed in 2m55s, including the database-demo TLS Compose startup and Playwright suite. No CI failure or confirmed CI finding remained.

After the evidence update was pushed as `c4b6a6c1f13657e6ee46b74f6260814b757800b2`, verified all six checks on that final evidence head: backend, frontend and compose-browser passed on both [push run 49873288613](https://github.com/panda-510/QueryFlight/actions/runs/49873288613) and [PR run 49873305076](https://github.com/panda-510/QueryFlight/actions/runs/49873305076). Each Actions browser run reported **39 passed, 1 skipped**; the skip is the documented duplicate database lifecycle against one process-local profile. No CI failures. GitHub reported non-blocking Node.js 20 action deprecation annotations.

Posted the requested [@codex review request](https://github.com/panda-510/QueryFlight/pull/8#issuecomment-7781421710). The final observed GitHub review list contained zero submitted reviews; the only issue comment was the owner's request. No external Codex response, approval or review finding is claimed. The connected Code Review diagnostics tool reported the GitHub connection unavailable, so GitHub's actual PR API was used to inspect state and checks. Local review and tests found/fixed the issues recorded above; no unresolved blocking local finding remains.

## 2026-12-08 — Day 1 foundation

Tool: Codex desktop. Exact selected model identifier and reasoning-effort setting were not exposed in this session; both recorded as **unknown**. No model names, token counts, CI runs or performance results are inferred. No subagents were used.

### Understand

Prompt excerpt: “Inspect the existing repository… scaffold React + TypeScript frontend and FastAPI backend… Do not implement Day 2 functionality.”

Capabilities used: local repository inspection, Git status/history/remote inspection, reading project docs and supplied skills. Initial evidence: one commit `d8204fe` on `main`, a modified README, untracked starter docs/prompts, and no application source. Remote `git ls-remote --heads origin` subsequently confirmed only `main` at the same commit. No working files were overwritten. The first turn stopped because the required `ui-review` skill was missing; the user supplied `.agents/skills/ui-review/SKILL.md` and `performance-verification/SKILL.md`, then asked to continue.

Scope result: foundation only. PostgreSQL owns the synthetic shop; SQLite is local metadata storage. Tracing, SQL analysis, scale jobs, benchmarking, index experiments and baselines remain unimplemented.

### Plan

Capabilities used: architecture reasoning, documented scope and branch planning. Created local `develop` from verified `main`, then `feature/01-foundation` from `develop`. Chosen flow: bootstrap fixed fixtures → one FastAPI process serves API and React build → dashboard issues real, bounded shop requests. Reused the project palette and navigation. Separate disposable PostgreSQL test service avoids changing the demo during verification. Decisions and module boundaries are recorded in `docs/DECISIONS.md` and `docs/ARCHITECTURE.md`.

### Build

Capabilities used: source/configuration editing, locked dependency installation, shadcn component generation, Docker builds and documentation. Added the runnable app, typed response schemas, deterministic fixture, health checks, persistent SQLite workspace, reusable UI elements, environment example, Docker Compose and GitHub Actions. The official shadcn Button was generated and adapted to the local class utility and individual Radix Slot package. Tailwind uses the official Vite plugin. No runtime AI SDK, external API credential or fabricated performance display was added.

Reference documentation consulted: [shadcn Button](https://ui.shadcn.com/docs/components/button) and [Tailwind Vite integration](https://tailwindcss.com/docs/installation/using-vite). These informed setup, not claims of executed verification.

### Test and review

Executed commands and observed results:

| Command | Actual result |
|---|---|
| `docker compose up --build --wait --wait-timeout 180` | Fresh PostgreSQL/metadata volumes created; database and app healthy. Rebuilt final image and both healthy again. |
| `docker compose --profile test run --build --rm test` | Final corrected test image: **20 passed, 1 warning in 1.21s**; real PostgreSQL 17 and SQLite |
| From backend: `.venv/bin/ruff check .` | All checks passed |
| From backend: `.venv/bin/ruff format --check .` | 14 files already formatted |
| From frontend: `npm run lint` | Passed with zero warnings |
| From frontend: `npm run typecheck` | Passed |
| From frontend: `npm run build` | Passed; production UI and local Swagger assets emitted |
| From frontend: `npm run test:e2e` | **8 passed (2.6s)** across 1440×1100 and 390×844 Chromium viewports |
| `git diff --check` | Passed before staging |

Backend integration assertions cover deterministic reseeding, no duplicate fixture data, relational joins, order totals/pagination, input bounds, timeout configuration, SQLite persistence, unrecognized-data refusal and sanitized HTTP 503 dependency failures. Browser assertions cover real five-order requests, navigation/direct reload, skip-link keyboard focus, document overflow, no page errors, recovery states and API documentation without external requests.

Screenshots in `screenshots/` are actual Playwright captures. `overview` and `response` use the real PostgreSQL-backed API. `loading`, `error` and `empty` deliberately gate/intercept responses to inspect UI states; they are not backend performance evidence. Visual inspection covered desktop and mobile layouts, successful response, loading, error and empty states. No clipping or document overflow was observed in the reviewed views. This was Codex self-review, not independent human approval or a complete accessibility audit.

Confirmed fixes: initial Ruff formatting; nested virtual environment entering Docker test context; redundant generated UI dependencies; unsupported ESLint version; API docs external assets and native development routing. Initial unit-only run was 3 passed / 16 skipped; integration skips were resolved by running the explicit PostgreSQL test profile. A later local-docs unit test brought the complete suite to 20 tests. One harmless Starlette test-client deprecation remains and is disclosed in `docs/KNOWN_ISSUES.md`.

Human decisions: requested Day 1 scope and local commits; supplied missing skills; no push, merge, hosted deployment or release approval given. GitHub Actions is configured but has not run remotely. No benchmark improvements or release readiness beyond this local foundation are claimed.

### Commit and clean-source verification

Local implementation commit: `3282160` — `feat(foundation): add local demo dashboard and database services`. Before committing, reviewed the staged configuration/source, ran `git diff --cached --check`, and checked all staged content for the actual ignored local password without displaying its value. Removed trailing whitespace found in the draft PR and output excerpts. No `.env`, virtual environment, node_modules or build output was staged.

Exported `git archive 3282160` into a new temporary directory, generated a separate local password without printing it, and ran `docker compose -p <unique-verification-project> up --build --wait --wait-timeout 180` with unused loopback ports. This used a clean source tree and new database volumes; normal Docker layer caching remained enabled. Verified readiness JSON, 16-order fixture count, five-order API result, root HTML, docs HTML and local Swagger bundle. All passed. Removed only this verification project's containers/network/volumes; cleanup exited 0. Actual result: `day-01-clean-start.txt`.

This evidence follow-up changes documentation only. The implementation remains exactly the code verified at `3282160`. No PR/CI link exists before an approved push.

## 2026-12-09 — Day 1 publication and remote verification

Tool: Codex desktop with Git, GitHub CLI and the PR attachment tool. Exact selected model and reasoning effort remain unknown. No subagents used. Prompt excerpt: “Day 1 implementation is approved for publication… Do not merge the PR until all required checks pass and I approve it… Do not start Day 2.”

### Review and publish

- Working tree and index were clean. Reviewed the two outgoing commits, 86 unique file versions, tracked-file inventory, ignore/build-context rules, screenshot purpose, and committed evidence for credentials, confidential data and unnecessary generated artifacts. Targeted scans checked private-key/GitHub/AWS/API-token signatures, credentialed URLs and the actual local password without printing it. Zero findings. The ten synthetic UI screenshots (about 1.3 MB) and dependency lockfiles are intentional. No claim of an exhaustive secret-detection guarantee is made.
- Verified `origin` is `https://github.com/panda-510/QueryFlight.git`, visibility **PRIVATE**, default branch `main`, and only remote `main` existed at `d8204fe`. Preserved visibility and history. `git push --atomic -u origin develop feature/01-foundation` succeeded.
- Created [PR #1](https://github.com/panda-510/QueryFlight/pull/1), `feature/01-foundation` → `develop`, titled “feat(foundation): establish local QueryFlight demo and dashboard”. Description includes implementation flow, decisions, real local results, committed screenshots and limitations. Attached the PR to this Codex task.

### Remote CI results

Observed source head: `4e62347aadcacd28733d4b7f63a739e6036827b6`.

| Run | Event | Actual conclusion |
|---|---|---|
| [48361243590](https://github.com/panda-510/QueryFlight/actions/runs/48361243590) | push | success |
| [48361283696](https://github.com/panda-510/QueryFlight/actions/runs/48361283696) | pull_request | success |

The PR run's backend, frontend and Compose/browser jobs all passed. Retrieved actual completed logs: Ruff passed; 14 Python files already formatted; **20 backend tests passed, 1 warning in 2.27s**; frontend lint/typecheck/build succeeded; Compose startup succeeded; **8 Playwright checks passed in 11.1s**. Uploaded `browser-evidence` artifact ID `16313455571` was present and unexpired, size 1,316,875 bytes. Sanitized job URLs, timestamps and selected output appear in `day-01-github-ci.json`; raw logs and credentials are not committed.

GitHub emitted non-blocking Node 20 Action runtime deprecation warnings (checkout/setup-node/setup-uv/upload-artifact); all jobs ran successfully under the runner's Node 24 policy. The existing Starlette test-client warning remains. There were no CI failures to reproduce or fix in these runs.

### Review status and constraints

[Posted `@codex review`](https://github.com/panda-510/QueryFlight/pull/1#issuecomment-7559858934). No acknowledgment, inline findings or submitted review was available at this snapshot. The installed-app listing endpoint returned HTTP 403 because the CLI token is not a GitHub App user token, so integration availability could not be independently confirmed. A review request is not a completed review or approval. The built-in check diagnostics connection was unavailable; authenticated GitHub CLI supplied the actual CI evidence instead.

Branch-protection inspection returned HTTP 403 with GitHub's plan-upgrade/public-repository requirement. No visibility, plan or protection change was made. The user's requirement still applies: all configured checks must pass and separate approval is required before merging. PR remains open; no merge, release or Day 2 implementation was performed.

This follow-up changes only documentation and evidence. The CI results above are explicitly tied to the observed head; checks for the evidence commit are monitored after pushing and the current result is reported in the PR description and task response, avoiding a self-referential evidence-commit loop.

## 2026-12-11 — Local fallback review

See [DAY_01_REVIEW.md](DAY_01_REVIEW.md) for method, independence limitations, findings, dispositions and actual verification. No GitHub Codex review occurred. No blocking finding or application source change; fresh local checks passed after starting the stopped Docker daemon. Final documentation-head CI is reported on PR #1. Merge awaits explicit owner approval.

## 2026-12-11 — Approved Day 1 merge

The owner explicitly approved merging PR #1 into develop. Rechecked the exact head `6369689f6756dec0d1fd0490864d0b6c90ab73f2`: all six backend/frontend/Compose-browser checks succeeded across [PR run 48627000176](https://github.com/panda-510/QueryFlight/actions/runs/48627000176) and [push run 48626985272](https://github.com/panda-510/QueryFlight/actions/runs/48626985272). PR was open, mergeable and targeted develop.

Merged with a merge commit and an exact-head guard, preserving the feature history. [PR #1](https://github.com/panda-510/QueryFlight/pull/1) is MERGED; merge commit `6bf06e192a68a12469ec216da6a12f5ff30b570d`; GitHub timestamp `2026-12-10T19:42:01Z` (2026-12-11 01:12:01 IST). Fetched origin, switched to local develop and fast-forwarded it to the same merge commit. Main and feature branches were retained.

This records owner approval, not a GitHub Codex review: no bot review was received. The prior local same-assistant review remains the actual review method. No Day 2 implementation, release or deployment was started. This post-merge evidence update is local and uncommitted, preserving develop's exact synchronization with origin and the repository's PR-based change workflow. Pre-merge checks above do not claim a result for any new post-merge workflow.


## 2026-12-12 — Day 2 static PostgreSQL SQL analysis

Task source: owner's attached Day 2 request, explicitly replacing the original tracing milestone. Codex was used for repository inspection, architecture planning, implementation, command/test orchestration, browser automation, screenshot inspection, local review and documentation. Exact model/effort settings were not exposed; no model identifier is invented. Applied the repository performance-verification and ui-review skills. No subagents or independent human review occurred.

### Understand

Read AGENTS.md, START_HERE.md, PRODUCT, ARCHITECTURE, UI, PLAN, TESTING, GIT and existing evidence. Inspected the Day 1 FastAPI/SQLAlchemy services, React shell, tests and Compose/CI configuration. Verified local and remote develop at `6bf06e192a68a12469ec216da6a12f5ff30b570d`. Preserved the owner's pending Day 1 evidence as separate commit `79e0a70` on `feature/day-02-sql-analysis-engine`. The remote remains panda-510/QueryFlight; no open PR existed before publication.

### Plan

Presented the sequence: parser/structure/fingerprint → conservative independently testable rules → bounded API worker and local editor UI → tests, visual review, documentation and publication. Kept Day 2 scoped to parsing only, with no target execution or runtime AI. Updated the original roadmap to make the user-approved scope change explicit.

### Build

Added `backend/app/analysis/` contracts, parser, structure, fingerprint, rules, service, worker and router. Added `/api/analysis/sql` and `/analyzer`, local CodeMirror SQL highlighting, typed HTTP client, examples and severity-grouped evidence. Decisions and full contract: `docs/DECISIONS.md`, `docs/SQL_ANALYSIS.md`. No query history or performance metrics are stored or fabricated.

### Test

Actual final local results: 104 backend tests passed with the isolated PostgreSQL test service; 14 Playwright tests passed against Docker Compose, comprising six analyzer and eight Day 1 checks at 1440×1100 and 390×844. Ruff lint/format, ESLint, Prettier, TypeScript and Vite build passed. Compose app/database reached healthy state. Full build was initially slowed by package downloads, which completed. Sanitized actual outputs: `evidence/day-02-local-tests.txt`.

Ten `day-02-*.png` screenshots were captured and visually inspected: empty, loading, findings, CTE/window structure/no-findings and parse-error in both viewports. Keyboard skip link and details activation, accessible editor name, long-input overflow and no external runtime requests were checked. Loading/busy/stale-response tests deliberately intercept HTTP; findings/structure/parse-error tests use the real API. Only existing light theme and Chromium are claimed. Day 1 screenshots regenerated by regression runs were restored to their historical committed contents.

### Review

Performed a separate same-assistant local review, not independent external approval or GitHub Codex review. Actual findings/resolutions are in `evidence/day-02-review.md`: Boolean connector false positives, CTE visibility/case, trailing comments, nested filters, EXISTS reporting, negative literal normalization, window classification, accessible editor label, safe worker failures and browser assertion/screenshot corrections. All verified issues were fixed and relevant checks rerun. Targeted credential patterns found no matches; no environment files are tracked. This scan is not a comprehensive secret audit.

### Document

Updated README, PRODUCT, ARCHITECTURE, PLAN, UI, TESTING, PROGRESS, DECISIONS, KNOWN_ISSUES and the SQL analysis guide. Recorded permissive-parser, schema/index ignorance, conservative-rule, token-location, worker-isolation, bundle-size and browser-coverage limitations. No runtime benchmark or improvement claim is made.

### Ship

Local implementation and evidence are ready for meaningful commits and the explicitly authorized feature-branch push/PR into develop. Publication/remote CI/review links will be recorded after they exist. No merge or Day 3 is authorized.

### Automate

The existing GitHub Actions backend, frontend and Compose/browser jobs automatically discover the new tests. Playwright uses two workers to match the local analysis capacity; overload is tested explicitly. Remote execution is pending publication at this snapshot, not inferred from local success.


### Day 2 publication and remote verification snapshot

Published [draft PR #2](https://github.com/panda-510/QueryFlight/pull/2) from `feature/day-02-sql-analysis-engine` into `develop` under the owner's explicit Day 2 authorization. Commits: `79e0a70` preserved Day 1 evidence; `780430d` backend; `ba8a55f` UI; `901f9b5` documentation/local verification. Reviewed all four outgoing commits (48 unique file versions): targeted credential patterns and unnecessary generated-artifact checks found no matches. Repository visibility and develop/main were not changed.

At head `901f9b53a7c9780cfe27a5a42110ed606cf5f312`, all six checks passed: [push run 48873657183](https://github.com/panda-510/QueryFlight/actions/runs/48873657183) and [PR run 48873699343](https://github.com/panda-510/QueryFlight/actions/runs/48873699343), each with backend, frontend and Compose/browser jobs. PR logs report 104 backend tests passed (one warning) and 14 browser checks passed. Machine-readable snapshot: `evidence/day-02-github-ci.json`. No CI failures required fixes.

[Requested @codex review](https://github.com/panda-510/QueryFlight/pull/2#issuecomment-7634596417). At this snapshot only the owner's request comment exists; submitted reviews and inline review comments are empty. Integration availability remains unconfirmed. No GitHub Codex review, approval, or independent human/agent review is claimed. The separate same-assistant local review and resolved findings are in `evidence/day-02-review.md`.

This evidence-only follow-up is checked again after push; its own result is reported on the PR to avoid claiming checks before they run or creating a self-referential evidence-commit loop. PR remains draft and unmerged. Owner approval is required before merge; Day 3 has not started. The temporary native server was stopped; the verified Compose application remains running locally.


## 2026-12-12 — Day 3 runtime instrumentation foundation

**Understand:** Read the owner's attached Day 3 request, AGENTS.md, relevant architecture/product/testing/plan documentation, and performance-verification skill. Inspected existing Day 1 engines/app and Day 2 parser/fingerprint modules. Verified clean local and remote develop at `aabbf6129bfe8853535336b2486b141625e5a986`; created `feature/day-03-runtime-instrumentation`. The new 20-day timeline and Day 3 scope supersede provisional milestone assumptions; Day 4 is not authorized.

**Plan:** Presented a narrow backend slice: ASGI context → SQLAlchemy event capture → bounded collector/local demo → tests and measured overhead → documentation/draft PR. No frontend redesign, duplicate foundation, new dependency or infrastructure service.

**Build:** Added `app/instrumentation/` models, collector protocol/deque, runtime middleware/listeners, bounded runtime SQL sanitizer and separate read-only demo. Reused the existing PostgreSQL parser and fingerprint function, with a runtime namespace for stricter parameter/quoted-identifier treatment. Default no stack walk; optional source capture is bounded and root-relative. No SQL body/parameter/credential collection, target URL input, database writes, trace-export endpoint or persisted history.

**Test:** Final local PostgreSQL suite: 132 passed (all 104 existing tests plus 28 runtime tests), one existing Starlette/httpx warning. All 14 existing browser checks passed against rebuilt Compose. Ruff lint/format (34 files), frontend ESLint/Prettier/TypeScript/build passed; app/database healthy. First Docker build hit a registry TLS timeout; one retry succeeded. Historical Day 1/2 screenshots regenerated by regression tests were restored unchanged. Actual output: `evidence/day-03-local-tests.txt`.

**Benchmark:** Actual read-only run stored in `evidence/day-03-benchmark.json`: PostgreSQL 17.12, Linux aarch64, 5 alternating rounds, 20 warmups per mode/round, 100 measured requests per mode/round, concurrency 1, one parameterized SELECT through a FastAPI sync route and in-process HTTP client. Baseline 500 samples: p50 0.4085415 ms, p95 0.554042 ms. Instrumented 500 samples: p50 0.428146 ms, p95 0.517709 ms. Median difference +0.0196045 ms; zero errors. Warm normalization cache, no source inspection. Lower instrumented p95 is not an improvement claim; small shared-machine experiment, no universal overhead bound or CI timing gate.

**Review:** Same-assistant local review only; no independent human/agent or GitHub review claimed. Inspected context lifecycle, closure/background handling, listener ownership/removal, fail-open error propagation, sanitized storage and capacity. Cleared completed mutable query buffers to avoid retention through copied background contexts. Tested real sync/async PostgreSQL association, failure and cleanup, malformed/literal/parameter redaction, capacity, streaming/cancellation and opt-in source location. Details/accepted limitations: `evidence/day-03-review.md`. Exact model/effort identifiers were not exposed and are not invented. No subagents used.

**Document:** Added `docs/RUNTIME.md` with contracts, integration/run commands, timing semantics, support matrix, privacy boundaries and benchmark methodology. Updated architecture, plan, testing, decisions, progress, known issues and README. SQLAlchemy official event/async documentation informed event registration; no universal ORM compatibility asserted.

**Ship:** The Day 3 request explicitly authorizes feature push and draft PR into develop, but not merge. Actual publication links and remote CI/review status will be appended only after they exist.

**Automate:** Existing CI automatically discovers the new backend tests and reruns unchanged frontend/Compose checks. The benchmark is manually reproducible and intentionally has no fragile timing threshold. Remote results are not inferred from local success.


### Day 3 publication and remote verification

Published [draft PR #3](https://github.com/panda-510/QueryFlight/pull/3) into develop under the owner's explicit authorization. Commits: `4935ebb` implementation, `1df7d88` tests/benchmark, `5ac3517` documentation and local evidence. Targeted checks of the 21 changed files found no credential-pattern matches; no environment files, databases, generated dependency/build outputs or unrelated changes were included. This is not a comprehensive secret audit.

All six checks passed at `5ac35174f936d833917c6ad569f6274ad5596dce`: [push workflow](https://github.com/panda-510/QueryFlight/actions/runs/48958519438) and [PR workflow](https://github.com/panda-510/QueryFlight/actions/runs/48958553076), each running backend, frontend and Compose/browser checks. Actual PR logs report 132 backend tests passed (one existing warning) and 14 browser checks passed. No CI failures required code changes. Snapshot: `evidence/day-03-github-ci.json`.

[Requested @codex review](https://github.com/panda-510/QueryFlight/pull/3#issuecomment-7649256558). At inspection only the owner's request comment existed; submitted reviews and inline review findings were empty. Integration availability remains unconfirmed. No GitHub Codex review or external approval is claimed; same-assistant local review is documented in `evidence/day-03-review.md`.

This documentation-only evidence follow-up is checked again after push, with final-head results recorded on the PR to avoid claiming checks before they complete. No merge is authorized and Day 4 has not started. Recommended next scope: a bounded, read-only Request Explorer over these contracts, subject to owner approval.


### Day 3 final privacy correction

A final local synthetic-input check found that SQLGlot transforms quoted JSON paths into non-Literal AST nodes, allowing initial AST-only sanitization to retain that input. Fixed by replacing literal/quoted-identifier token spans and removing comments/hints before parsing, then applying the existing fingerprint transform. Runtime namespace bumped to `qf-runtime-v2`; added JSON-path, date-unit and hint regressions. This was a same-assistant local finding, not external review.

Reran the complete backend suite: **135 passed**, one existing warning; Ruff lint/format passed. Repeated the exact bounded benchmark after this functional change: 500 samples per mode, baseline p50 **0.3982085 ms** / p95 **0.513625 ms**, instrumented p50 **0.429771 ms** / p95 **0.528375 ms**, median difference **+0.0315625 ms**, zero errors. The current `day-03-benchmark.json` contains this final run; the earlier measurements above remain an explicitly historical first run. Same warm-cache/source-disabled/shared-machine caveats apply.

No frontend code changed; the 14 local browser regressions already passed and final CI reruns them. The final fix's actual remote CI status is recorded on PR #3 after completion. No merge or Day 4 work is authorized.

## 2026-12-12 — Product vision and enterprise integration requirements

**Understand:** Read the owner's attached requirements update, AGENTS.md, START_HERE.md and current product, architecture, UI, plan, testing, Git and evidence documentation. Confirmed a clean local develop at `14d4aebaf4d261a738f5685df55da6d2ba7486f4`; its parents preserve Day 2 merge `aabbf61` and Day 3 head `e2bd7c0`. The attachment ends mid-P1 bullet at “Basic automatic project”. Requested the continuation; no missing text or priority was invented.

**Plan:** Documentation-only update on `codex/product-vision-update`. Preserve the implemented stack and Day 3 module; distinguish three independent proposed modes and enterprise/distribution requirements from existing functionality. Promote the owner-specified P0 items and use a dependency roadmap without inventing delivery dates or overriding the AGENTS.md Day 8 feature freeze.

**Document:** Updated PRODUCT, ARCHITECTURE, PLAN, TESTING, UI guidance, README, DECISIONS, KNOWN_ISSUES and PROGRESS. Included authorization/isolation boundaries, static versus estimated versus measured evidence, API-only attribution limits, offline runtime versus network-dependent integrations, and a measurable but unverified five-minute onboarding target. No code, dependencies, workflows, benchmark artifacts, screenshots or tests changed. Day 4 remains unstarted.

**Verify / review:** Reviewed the documentation diff against the complete supplied requirements. Markdown parsing with the installed Prettier parser passed for the nine requirement documents; 23 relative file links resolved with none missing; `git diff --check` passed. No application tests, builds, benchmarks, remote CI or external review were rerun for this documentation-only update. These checks establish document consistency, not implementation or enterprise readiness. Same-assistant review only; no subagents. Exact model/effort identifiers were not exposed and are not invented. Initial patch attempts did not apply; an unavailable `python` executable was replaced by `python3` without application changes.

**Preserved merge evidence:** Owner-approved [PR #3](https://github.com/panda-510/QueryFlight/pull/3) merged as `14d4aeb`, with all six checks passing at `e2bd7c0`: [push run](https://github.com/panda-510/QueryFlight/actions/runs/48989865562) and [PR run](https://github.com/panda-510/QueryFlight/actions/runs/48989869002). Those are the previously verified Day 3 results, not new checks on this documentation branch. External Codex review remained unconfirmed at merge. Historical benchmark/test artifacts and review findings are unchanged.

**Publication:** Local documentation work only; no push, PR, merge or release is authorized by this requirements update. Remaining planning inputs are the attachment continuation and the schedule/freeze decision. No future feature implementation is claimed.

## 2026-12-13 — Finalized requirements and strict 20-day roadmap

**Understand:** Read the owner's finalization attachment and inspected the clean `codex/product-vision-update` branch at `8522473`, current instructions, roadmap, product/architecture/testing guidance and starter prompts. Verified the remote is `panda-510/QueryFlight`, develop is `14d4aeb`, and no PR or remote branch exists yet for this documentation work. The owner explicitly approves the prior vision subject to these corrections and authorizes push plus conditional merge; no Day 4 work is authorized.

**Plan / document:** Replaced the provisional sequence with the exact 20-day roadmap: Days 1–3 complete, 17 days remaining, Day 15 final feature freeze and Day 20 absolute internal release/submission deadline. No extension or additional buffer; Days 16–20 are not feature-development time. Updated AGENTS.md and active entry-point documentation, completed all ten P1 and eight P2 requirements, and distinguished basic P0 budgets/HTTP benchmarking from optional cross-branch/advanced workflows. Preserved the three independent modes, offline/local-first runtime, masking, isolated experiments and unverified five-minute integration target. Marked all starter prompts as historical/superseded and preserved earlier evidence with a supersession notice.

**Review / verification:** Reviewed the documentation against the complete owner request. Compared every numbered roadmap milestone to the supplied text: all 20 matched, with exactly ten P1 and eight P2 items. Markdown parsing passed for all 22 changed documents relative to develop; all 42 relative links resolved. Documentation-only scope and `git diff --check` passed. Targeted credential patterns found no matches; this is not a comprehensive secret audit. No application source, tests, dependencies, workflows, screenshots or benchmark artifacts changed. No local application suite or build was rerun; docs/TESTING.md now states the documentation-only verification policy. GitHub's existing PR workflow still runs normally; no CI configuration is bypassed or modified. Same-assistant local review only, no external review or subagents; exact model/effort identifiers are not exposed and are not invented.

**Feasibility:** The main risks are isolated experiment correctness and completing the three-mode CLI/budget/onboarding workflow by the freeze. Defer P1 first; propose a smaller complete mandatory implementation or explicit scope reduction for owner approval if needed. Do not relax security, correctness or usability, expose incomplete features, consume the verification window for features or silently extend the deadline. Day 4 remains Request Explorer and unstarted.

**Publication:** The owner authorizes a PR into develop and a history-preserving merge only after required checks pass, no conflicts exist and normal protection/approval requirements permit it. Publication, latest-head CI and merge evidence will be recorded after those events occur; none are inferred here.

### Documentation PR publication snapshot

Published [PR #4](https://github.com/panda-510/QueryFlight/pull/4) from `codex/product-vision-update` into `develop`, preserving `8522473` and requested roadmap commit `076b0d2`. At inspection the PR was draft, conflict-free (`MERGEABLE`), with no submitted reviews. [CI run 49024713891](https://github.com/panda-510/QueryFlight/actions/runs/49024713891) was pending at `076b0d2`, not passed. Only the pull-request workflow runs for this branch because the unchanged push filter excludes `codex/`.

GitHub reported no formally required checks. The branch-protection API returned HTTP 403 requiring a plan upgrade or public repository; visibility and protection configuration were not changed. All three configured jobs (backend, frontend, Compose/browser) will nevertheless be required to succeed on the latest PR head before a normal merge. No admin override or approval bypass is authorized. External Codex review remains unconfirmed; only the documented same-assistant review is claimed. This publication snapshot is recorded before its evidence commit runs CI. Actual final-head checks and merge outcome are recorded on PR #4 and in the final task report after verification, rather than inferred here.

## 2026-12-13 — Day 4 Request Explorer

**Understand:** Verified clean local/remote develop at `9ef22e0` and prepared `feature/day-04-request-explorer`. The first starting-context message omitted its detailed requirements; requested them and inspected the existing architecture without implementing guessed scope. Read the subsequently supplied complete Day 4 attachment, updated AGENTS/product/plan/architecture/runtime/analysis/UI/testing contracts and existing collector/frontend conventions. Applied repository ui-review and performance-verification skills. No subagents; exact model/effort identifiers are not exposed and are not invented.

**Plan:** Presented the bounded API/shared-process demo → list/detail/SQL UI → independent backend and browser regressions → final verification/evidence/draft PR sequence before source edits. Reuse the Day 3 demo and collector instead of inventing cross-process memory sharing or an exporter. Relative SQL execution timestamps are unavailable, so use ordered duration comparisons, not a waterfall. Retain all mandatory Day 4 scope; no additional enterprise integrations or Day 5 work.

**Build:** Added typed `/api/traces` list/detail projections with normalized search, method/status filters, bounded configuration/pagination, deterministic ordering and retained-only metrics. Main app explicitly runs the mounted demo lifespan and shares its bounded collector; retrieval/health/assets/analysis are outside instrumentation. Added Request Explorer, fixed three-request local demo action, selection/details, SQL duration bars, copy/highlighting/source/truncation disclosure and sanitized handoff to the existing Analyzer. No source SQL execution, original-literal restoration, new dependency, persistence, polling or speculative interface. Implementation commits: `d2c21be` (backend API/shared demo/tests) and `123cb88` (Explorer UI/Analyzer handoff/browser tests).

**Test:** Full isolated PostgreSQL suite: **160 passed**, one existing warning, 7.07s. Complete Chromium desktop/mobile regression suite: **30 passed**, 12.9s. After the final accessible SQL-editor label, all **16 Explorer browser checks passed**, 5.3s, including actual captured traces/clipboard/Analyzer and no unexpected page/console errors (intentional HTTP 503 excluded). Ruff lint/format (36 files), frontend lint/format/typecheck/build passed. Compose app/database healthy. Actual summary: `evidence/day-04-local-tests.txt`. No new overhead measurement or improvement claim. The local uv cache was sandbox-restricted; used the existing project virtual environment for local checks and the isolated Compose test image for PostgreSQL, without dependency changes.

**UI review:** Captured six `day-04-{desktop,mobile}-{request,empty,sql}.png` files. Request screenshots contain actual captured runtime data; empty and long-SQL/source/truncation screenshots use explicit intercepted fixtures and are not performance measurements. Inspected representative desktop and mobile request, empty and long-SQL states. Fixed narrow mobile endpoint wrapping using a readable horizontally scrollable table; checked keyboard query expansion, focus, no document overflow, copy, analyzer handoff, failure/retry/eviction and stale-response behavior. Only Chromium viewports and existing light theme are claimed. Preserved historical Day 1/2 screenshots unchanged.

**Review:** Same-assistant feature-diff review, not independent human/agent or external GitHub Codex approval. Found and fixed compact versus canonical UUID lookup via real PostgreSQL integration; added its regression. Reworked loading state into keyed results/cancellation to satisfy frontend lint and prevent stale detail replacement. Verified existing SQL redaction/privacy behavior, safe route metadata, snapshot lock boundaries, actual failed SQL/truncated captures and bounded list/detail responses. Targeted credential patterns found no matches in 29 changed text files before evidence finalization; not a comprehensive secret audit. See `evidence/day-04-review.md` for findings and accepted limitations.

**Document:** Added `docs/REQUEST_EXPLORER.md`; updated README, architecture/product/roadmap/runtime/UI/testing/demo instructions, decisions, known issues and progress. Explicitly document single-process sharing, FIFO eviction/restart loss, independent offset snapshots, cursor versus HTTP timings, unavailable source metadata, unquoted-identifier privacy limits and unsupported sanitized-analysis errors. Actual remaining schedule risk is integration complexity in later experiments/CLI/budgets; no mandatory Day 4 reduction requested or taken. Day 15 freeze and Day 20 deadline remain unchanged.

**Ship / automate:** The owner authorizes feature push, a draft PR into develop and a Codex review request if supported, but not merge. Existing workflows discover the new tests without changes. PR/CI/review results are recorded after publication, never inferred from local success. Stop after Day 4; recommend conservative runtime N+1 candidates with evidence/false-positive tests for Day 5, without starting them.

### Day 4 publication and remote verification

Published [draft PR #5](https://github.com/panda-510/QueryFlight/pull/5) from `feature/day-04-request-explorer` into `develop`, preserving commits `d2c21be` (API/shared demo/tests), `123cb88` (UI/browser workflows) and `7a7b842` (contracts/local evidence/screenshots). Reviewed the outgoing inventory: 37 unique committed file versions, including 31 text versions scanned for targeted credential patterns with no matches. No environment secrets, generated dependency/build output, database files or unrelated changes were included; six Day 4 screenshots are intentional and prior screenshots remain unchanged.

All six checks passed at `7a7b8427f7c19046c0f653b3068402faab01e72d`: [push run 49085627468](https://github.com/panda-510/QueryFlight/actions/runs/49085627468) and [PR run 49085688867](https://github.com/panda-510/QueryFlight/actions/runs/49085688867), each with backend, frontend and Compose/browser jobs. Actual metadata is preserved in `evidence/day-04-github-ci.json`, explicitly scoped to that head. No CI failure required an implementation change.

[Requested @codex review](https://github.com/panda-510/QueryFlight/pull/5#issuecomment-7668742119). At this snapshot only the owner's request comment exists; submitted reviews and inline findings are empty. Integration availability and external review remain unconfirmed. No external approval is claimed; same-assistant review is documented in `evidence/day-04-review.md`.

This evidence-only follow-up runs CI on its own final head; final-head results are recorded on PR #5 after completion to avoid claiming checks before execution or creating an evidence-commit loop. PR remains draft and unmerged. The Compose demo remains running locally. Day 5 has not started; merge requires explicit owner approval.

## 2026-12-13 — Day 5 runtime performance intelligence

Tool: Codex desktop; exact selected model identifier/effort and token usage were not exposed, recorded as **unknown**. No subagents used. Applied repository `performance-verification` and `ui-review` skills. No external review approval is claimed.

### Understand

Read the supplied Day 5 request, AGENTS.md and relevant product/plan/architecture/UI/testing/runtime/Explorer contracts. Inspected clean branch/remote state and existing fingerprints, sanitizer, immutable events, collector, demo and UI. Verified Day 4 PR #5 merged at `caf5d7f9c1dc83f9115901d1329fec51ca47e0e9`, head `6d081f1`, target develop. Local/remote develop matched. Created `feature/day-05-runtime-intelligence` from that baseline without overwriting work.

Prompt excerpt: “QueryFlight must explain performance problems using evidence rather than speculation… generate a real N+1 scenario… equivalent optimized scenario… genuine reduction in SQL execution count.” Mandatory Day 5 scope and strict 20-day/Day 15 freeze retained; Day 6 is out of scope.

### Plan

Use selected completed-trace retrieval, existing fingerprint versions and parser, validated heuristic thresholds and bounded deterministic results. Keep capture/list retrieval unchanged. Require contextual read/lookup evidence for N+1, merge redundant group warnings, preserve missing-evidence disclosures. Extend Explorer with progressive findings/groups/event navigation and exact-ID lazy/eager/healthy comparison. Targeted tests first, full regression at checkpoint; actual evidence, no inferred CI/review.

### Build and findings

Implemented `app/runtime_analysis`, additive detail analysis, nested Settings/Compose threshold configuration, read-only current trace ID, real lazy/eager ORM demo and typed Explorer components. No dependencies, runtime AI, parameter hashes, new infrastructure, persistent traces or speculative adapters. Detailed contracts/rules/limits: docs/RUNTIME_INTELLIGENCE.md.

First targeted PostgreSQL run: **48 passed, 1 failed**. Equivalent results/counts worked, but psycopg's cast-wrapped placeholder was not recognized as a simple relationship lookup. Added restricted cast unwrapping and regression: subsequent targeted run **50 passed**. Review replaced duplicated group SQL with original-event references to retain existing response bounds; **62 targeted engine/Explorer tests passed**. A temporary missing React prop declaration was caught and fixed by lint/typecheck/build. See evidence/day-05-review.md for self-review method and all resolutions.

### Verification checkpoint

- `docker compose --profile test run --build --rm test`: **200 passed**, one existing Starlette/httpx deprecation warning. Disposable `queryflight_test` database only. Existing Day 1–4 privacy/redaction/isolation/Explorer tests remain intact.
- Backend Ruff lint/format passed (42 files). Frontend ESLint/typecheck/production build passed; existing Vite bundle warning (~808 kB minified / 261 kB gzip) remains.
- Day 5 targeted browser run: **6 passed**. Full `npm run test:e2e`: **36 passed** across desktop 1440×1100/mobile 390×844, including all previous journeys. Real comparison checks page/console errors, event-focus keyboard navigation, group SQL and static Analyzer handoff. Synthetic intercepted states are not backend measurements.
- Actual fixture: same **5 orders / 10 items**, lazy **6 SQL events**, eager **2**, healthy **1**. Query counts are asserted in real PostgreSQL and browser tests; the UI computes the displayed difference from captured traces. No latency improvement claim.
- App Compose builds encountered multiple registry TLS timeouts. A later registry-successful attempt caught the temporary UI contract compile error before the fix. To unblock UI verification without changing dependencies/Dockerfile, built a temporary image from the existing runtime base with current backend source/local production UI and started Compose via a temporary image override: app/database **healthy**. Normal Dockerfile packaging verification awaits actual remote CI at this snapshot. Temporary build contexts/logs/config were outside the repository and contain no credentials.
- Desktop/mobile real findings/group screenshots visually inspected: readable disclosure, SQL wrapping, evidence, severity/confidence, query links, no page overflow. New screenshots use `day-05-*`; historical tracked screenshots restored byte-for-byte after regression. Healthy/partial inspection and final small UI label checks are logged below after execution.

### Engine-only microbenchmark

Executed `backend/.venv/bin/python backend/scripts/benchmark_runtime_analysis.py`; raw 200 samples per case and environment in [day-05-analysis-benchmark.json](day-05-analysis-benchmark.json). Python 3.12.16, Darwin arm64, SQLGlot 30.40.0, Pydantic 2.14.4; concurrency 1, 20 warmup calls per case. Synthetic immutable zero-SQL-duration traces prepared before timing; process warm, no persistent analysis cache. Measures grouping/parsing/finding construction only, excluding SQL normalization, DB, HTTP, instrumentation, serialization and UI.

| Events | Groups / findings | p50 analysis ms | p95 analysis ms |
|---:|---:|---:|---:|
| 1 | 1 / 0 | 0.005791 | 0.005959 |
| 6 | 2 / 1 | 0.213375 | 0.251000 |
| 100 | 2 / 1 | 0.251666 | 0.296167 |

This narrow two-shape workload is not worst-case parsing coverage, application latency, universal overhead or a CI timing gate. No fabricated SQL durations or speedup claim.

### Publication status at this checkpoint

User authorized feature push, draft PR to develop and requesting Codex review. No Day 5 merge approval; do not merge. Actual commit/PR/CI/review observations are appended after publication. Remaining schedule risks are the existing isolated-plan/experiment and three-mode CLI/budget/onboarding work before Day 15. No Day 5 mandatory scope reduction; Day 6 remains unstarted.

### 2026-12-14 — Final local follow-up

Applied the owner's replacement AGENTS.md instructions; they match the current strict roadmap. Final frontend lint/typecheck/build passed after clearer category/count labels, Day 5 footer and separate busy labels while preserving shared demo exclusion. Targeted existing Explorer + Day 5 browser suite: **22 passed** (both viewports). Backend source is unchanged since the **200-pass** full run; no redundant full rerun. Inspected the updated real healthy desktop and synthetic partial mobile screenshots; clear incomplete-state wording and no visible page overflow. Earlier real findings/group screenshots were also inspected. Historical screenshots restored unchanged again.

Normal Compose build still encountered Docker Hub metadata TLS timeouts. Updated cached-base image with the final built UI; Compose app/database reached healthy state and served the final targeted tests. This is disclosed separately from normal Dockerfile CI packaging.

Prepublication review: changed-file credential-pattern scan (private keys, GitHub/AWS token forms and credential URLs) found no matches; `.env` remains ignored/untracked. Reviewed source/config/demo diff, intended documentation and screenshots. No generated dist/node_modules/virtualenv/test-results artifacts are staged. Fourteen Markdown files parsed; relative links and `git diff --check` passed. This is a focused scan/self-review, not a formal confidentiality guarantee. Backend implementation commit: `f809b13`.

Frontend implementation commit: `c9f61b2`. The browser selectors preserve prior assertions while adding explicit event targeting.

### 2026-12-14 — Draft PR and observed CI

Published [draft PR #6](https://github.com/panda-510/QueryFlight/pull/6), `feature/day-05-runtime-intelligence` → `develop`, implementation/documentation head `efaf0825fde4d8b0517249c6ffdbfe01a120559f`. Commits: `f809b13` backend/demo/tests; `c9f61b2` Explorer/browser tests; `efaf082` rules/documentation/screenshots/benchmark evidence. GitHub API publication commands encountered TLS stalls; confirmed the single existing draft PR before continuing, without creating a duplicate.

Observed **all six checks passed** at that exact head: backend, frontend and compose-browser on both [push run 49153504482](https://github.com/panda-510/QueryFlight/actions/runs/49153504482) and [PR run 49153791981](https://github.com/panda-510/QueryFlight/actions/runs/49153791981). Remote Compose jobs verify the normal Dockerfile build, startup and browser suite; the earlier local registry TLS limitation is not a packaging-code failure. Actual completed-check metadata: [day-05-github-ci.json](day-05-github-ci.json). Local exact test counts remain 200 backend / 36 full browser / 22 final targeted browser, as observed in their command outputs. An optional additional workflow-metadata fetch stalled and was cancelled; the completed PR check snapshot and successful watcher are the recorded sources.

Requested [@codex review](https://github.com/panda-510/QueryFlight/pull/6#issuecomment-7678914670). At this snapshot: zero submitted reviews and only the owner's request comment; no external Codex response or approval observed. Same-assistant self-review is documented separately, not described as independent approval. No confirmed remote finding requires a code change.

The final current local image is also tagged as the normal `queryflight-app:latest`; `docker compose up --no-build --wait --wait-timeout 180` using the default Compose file reached **healthy app/database**, without the temporary override. It contains the same tested backend/current UI and unchanged dependencies; its local packaging provenance remains the disclosed cached runtime base.

This evidence-only follow-up preserves the verified-head snapshot and PR reference. Latest-head CI is checked again on the PR after pushing this documentation commit; the PR description records that final observation without a self-referential evidence-commit loop. No merge or Day 6 implementation is authorized or performed.

## 2026-12-14 — Day 6 PostgreSQL estimated plans

Tool: Codex desktop. Applied repository `performance-verification` and `ui-review` skills. The selected model identifier and token usage were not exposed in the available tool output and are recorded as **unknown**. No subagents used. This is local implementation and verification evidence; no GitHub Codex review is claimed here.

### Understand

Read the supplied Day 6 PostgreSQL execution-plan request, current `AGENTS.md`, `docs/PRODUCT.md`, `docs/PLAN.md`, and relevant `docs/ARCHITECTURE.md`, `docs/UI.md`, `docs/TESTING.md`, `docs/GIT.md`, SQL Analyzer, runtime, demo, Compose and CI files. The approved milestone is managed synthetic PostgreSQL estimated-plan analysis only; Day 7 and additional integrations remain out of scope. Verified clean `feature/day-06-execution-plans` baseline at merged develop commit `86860c2` before changes. The strict 20-day plan remains active: 15 days remained including Day 6, Day 15 feature freeze and Day 20 deadline, without contingency.

### Plan

Keep the existing static Analyzer parser-only; expose one separate explicit plan request. Accept one positive-allowlisted bounded SELECT for fixed `public` demo tables; render only the validated AST and bind values. Use the dedicated restricted role, transaction read-only guards, explicit search path, timeouts, nonqueueing concurrency, response/tree limits and sanitized errors. Request only PostgreSQL `EXPLAIN (FORMAT JSON)` without `ANALYZE`. Parse real estimated node trees without converting costs to elapsed time. Add real fixture examples, regression tests, a responsive UI, docs and observed evidence. No fake metrics, new dependencies, mandatory scope reduction or Day 7 implementation.

### Build and review findings

Added `app/plans/` with independent input eligibility, role/engine setup, typed limits/contracts, bounded plan parsing/findings and the explicit route. Bootstrap creates the non-superuser planning role with table-level SELECT only and read-only defaults. Added 500 deterministic `plan_products` rows and primary/category indexes while preserving the `shop-v1` fixture. Added explicit estimated-plan UI/tree to SQL Analyzer; static analysis and trace retrieval do not request plans. Added the user guide, architecture/testing/UI/roadmap updates, screenshots and `test_plans.py`, `test_plans_postgres.py`, `plans.spec.ts`.

Review corrections: initial CI configuration forgot to provide the new planning password to the browser Compose job; its temporary `.env` now creates a separate random password. Parser malformed child/key structures now fail closed rather than being dropped or causing an unhandled type error. PostgreSQL connection timeouts now follow validated settings rather than fixed strings. UI now explicitly distinguishes static parsing from separate estimated planning and labels node/finding counts correctly. An initial browser assertion treated Chromium's expected console message for the deliberately rejected HTTP 422 as a JavaScript error; changed it to assert the returned status and JavaScript page errors separately. No external review finding has been received; publication and review state are recorded below when observed.

### Local verification

- `docker compose --profile test run --build --rm test uv run --frozen pytest -q`: **219 passed**, including real PostgreSQL plans and read-only/table-privilege checks, one existing Starlette/httpx deprecation warning. Disposable `queryflight_test` database only.
- Backend Ruff lint and formatting: passed (`ruff check .`; `ruff format --check .`, 50 files).
- Frontend `npm run lint`, `npm run typecheck`, `npm run build`: passed. Existing Vite chunk-size advisory remains (815.93 kB minified, 262.73 kB gzip).
- `docker compose up --build --wait --wait-timeout 180`: app and PostgreSQL both reached healthy state; `/api/health/ready` returned HTTP 200.
- `npm run test:e2e`: **38 passed** (desktop 1440×1100 and mobile 390×844), including actual index, join and aggregate plan responses and no request before explicit action. An initial sandboxed browser launch failed before tests ran because Chromium's macOS bootstrap service was denied. Rerunning with Chromium permission succeeded. Final full run passed.
- Real PostgreSQL tests observed generated sequential scan, index scan, join, sort and aggregate nodes; verified a bound sentinel value was absent in the plan response, direct writes were rejected for the planning role, and an ungranted fixture table was inaccessible. Unsupported function SQL received 422. No forced planner settings or timing measurement were used.
- Inspected the final desktop/mobile plan screenshots for readable estimates, redacted conditions, clear non-measured wording and mobile wrapping/no horizontal overflow: [desktop](screenshots/day-06-desktop-estimated-index-plan.png), [mobile](screenshots/day-06-mobile-estimated-index-plan.png).
- Changed Markdown local links: 10 files checked, no missing targets. Credential-pattern scan of changed text/source/evidence: zero matches. `git diff --check` passed. Restored 32 historical screenshots rewritten by full Playwright runs byte-for-byte from HEAD; retained only the new Day 6 screenshots. Generated build/test outputs remain ignored.

### Publication status

Pushed `feature/day-06-execution-plans` to origin at implementation/documentation head `21e2e5cf60ae1746d8e0201d1092e2887ea3ab0f`; the remote branch was absent before push. Opened [draft PR #7](https://github.com/panda-510/QueryFlight/pull/7) to `develop`. An initial `gh auth status` attempt found its saved token invalid/network DNS unavailable in the sandbox; publication succeeded through the configured macOS Keychain Git credential helper without printing or saving the credential.

Observed all six GitHub Actions job results pass at that exact head: backend, frontend and compose-browser on [push run 49370425146](https://github.com/panda-510/QueryFlight/actions/runs/49370425146) and [PR run 49370690731](https://github.com/panda-510/QueryFlight/actions/runs/49370690731). The PR run is the direct check on the PR head.

Posted the authorized [@codex review request](https://github.com/panda-510/QueryFlight/pull/7#issuecomment-7710972931). At the latest review check, the GitHub API returned **zero submitted reviews** and the only issue comment was that request. No external Codex response/review or confirmed review finding is claimed. The PR remains draft and unmerged; Day 7 has not started. Any subsequent evidence-only head update triggers another CI run; record that run's observed result separately. Do not merge without explicit owner approval.


### 2026-12-14 — Final evidence-head CI and review check

After pushing evidence commit `d635b41`, verified PR #7 still targets `develop`, remains draft, points to `d635b41662f938dbfc4a35b55d094b95e833d5ed`, and has clean mergeability. All six latest-head Actions results passed: backend, frontend, compose-browser on push run 49371704008 and pull_request run 49371718771. Both runs report conclusion `success` for the exact same head SHA. The review endpoint still returned zero submitted reviews; the issue comments included the `@codex review` request and no response. Machine-readable snapshot: [day-06-github-ci.json](day-06-github-ci.json). This evidence commit may itself trigger a new CI run; its results must be checked before reporting the final latest-head status. The PR stays draft and unmerged.
# 2026-12-18 — Day 8 isolated PostgreSQL schema sandbox

Tooling: Codex desktop repository workspace, shell, Docker Compose, project Ruff/pytest/npm, Playwright Chromium and local screenshot inspection. Applied the repository `performance-verification` and `ui-review` workflows. No subagents were used. The runtime did not expose a selected model identifier or token usage, so neither is guessed or reported.

## Understand

Resumed from the existing Day 8 implementation on `feature/day-08-isolated-sandbox`; verified the current branch, tracked/untracked changes and clean starting baseline from develop commit `10501bd354dbdb9f440eec7bca76d30239147221`. Read the current `AGENTS.md`, `docs/PRODUCT.md`, `docs/PLAN.md`, `docs/ARCHITECTURE.md`, `docs/UI.md`, `docs/TESTING.md`, `docs/GIT.md`, Day 7 database integration and Day 6 planning boundaries, Compose/CI, frontend navigation, and the complete Day 8 request. Day 8 is restricted to an isolated PostgreSQL schema sandbox. Day 9 synthetic data, Day 10 index experiments and Day 11 scale simulation remain out of scope. Thirteen project days remain including Day 8; Day 15 is the feature freeze and Days 16–20 are reserved for QA/release work only.

## Plan

Keep one fixed private PostgreSQL service and separate credentials/storage; keep source connections read-only/catalog-only and sandbox DDL behind a fixed engine and verified service identity. Recreate only a typed, bounded supported schema subset, report incompatibilities/dependencies, verify real target catalogs and zero target rows, maintain an ownership ledger, and refuse unverified deletion. Add one functional Performance Lab workflow, real PostgreSQL lifecycle coverage, browser coverage, accurate setup/limitations docs, screenshots and evidence. Preserve existing flows and avoid data generation or measurement claims.

## Build and verification

Implemented `SandboxSettings`, fixed `sandbox-db` Compose service/network/volume, init identity/ledger, schema extractor and type contract, source/sandbox-separated router and manager, lifecycle/operation bounds, generated database IDs, identity-checked schema recreation/inspection/deletion, compatibility and source-table endpoints, Performance Lab API/UI, synthetic `sandbox_subjects` table, and browser/real-PostgreSQL tests. Added `.env.example` placeholders. Local ignored `.env` received separate random sandbox and synthetic external-fixture credentials without printing their values; `.env` remains ignored and is not in the change set.

Actual final verification:

- `docker compose --profile test run --build --rm test uv run --frozen pytest -q`: **226 passed**, with one existing Starlette/httpx `TestClient` deprecation warning. This includes the real PostgreSQL sandbox lifecycle. Test asserts the disposable source database name `queryflight_test`, actual recreated catalog metadata, cyclic FK support, one quoted hostile-looking table name, unsupported generated-column and missing-dependency reports, empty sandbox application tables, unchanged source row counts/catalog relation count, and manager-owned idempotent sandbox deletion. Only the test's random temporary source schema is removed from `queryflight_test`.
- Backend `.venv/bin/ruff check .` and `.venv/bin/ruff format --check .`: passed; all **59 files** formatted.
- Frontend `npm run lint`, `npm run typecheck`, `npm run build`: passed. Vite retains its existing chunk-size advisory (>500 kB minified); no chunking change or performance claim was made.
- `docker compose config --quiet`: passed. `docker compose --profile database-demo up --build --wait --wait-timeout 180`: app, managed DB, private sandbox DB and synthetic external TLS fixture reported healthy.
- Full `npm run test:e2e`: **39 passed, one skipped** across desktop/mobile projects. The skipped test is the duplicate mobile-project execution of the shared database-profile/sandbox lifecycle; its code names the reason. The same real lifecycle passes once, is resized to 390×844, checks no horizontal overflow and captures mobile UI. It also exercises existing database/analyzer/estimated-plan and prior Day 1–6 browser flows. Desktop lab is 1440×1100. Chromium had an initial macOS sandbox bootstrap denial; retry with local process permission ran the suite successfully.
- Inspected the final lab screenshots at their actual sizes: [desktop 1440×1397](screenshots/day-08-performance-lab-desktop.png), [mobile 390×2620](screenshots/day-08-performance-lab-mobile.png), and [source desktop](screenshots/day-08-external-database-desktop.png) / [source mobile](screenshots/day-08-external-database-mobile.png). The real fixture workflow shows its generated target, supported schema/index and empty-table verification; no source record is displayed in the sandbox panel. Full regression rewrote 34 historical tracked screenshots; each was restored byte-for-byte from the clean baseline. Day 8 screenshots are new separate files.

Issues discovered and fixed:

1. Real PostgreSQL integration exposed that `psycopg.sql.Composed` is not a SQLAlchemy executable; DDL and quoted inspection statements now render through the underlying psycopg driver.
2. Generated UUID strings were bound as `varchar` when inserted/compared with PostgreSQL UUID columns; explicit UUID casts are now applied at the ledger/identity boundary.
3. Initial browser navigation to `/lab` returned JSON 404 because the SPA fallback route list omitted it; `/lab` is now served correctly.
4. Browser evidence initially queried the collapsed metadata details element; the test opens that panel before asserting its actual index.
5. Final self-review added a process-level four-operation bound in addition to one mutating lifecycle permit and verified safe handling of cyclic FK dependencies and hostile-looking quoted identifiers.
6. The browser journey explicitly previews unsupported `app.orders` and its missing `app.customers` dependency, selects the supported fixture table by keyboard, and checks that a sanitized HTTP 500 UI test leaves the real sandbox state deleted. The failure response is intercepted only for UI state handling; the successful create/delete journey uses real PostgreSQL.

The first synthetic external Compose attempt was blocked because this local ignored `.env` lacked test-fixture passwords. Independent random local values were generated and the service then reached healthy state. No employer or production database was used. Docker access was limited to this repository's authorized Compose services; no containers/volumes were broadly removed. Local startup was retried only after confirming the exact Compose error/state.

No sandbox creation time, benchmark latency, disk quota, production fidelity or performance improvement was measured/claimed. The sandbox persistent volume has no hard quota. Deployment remains one local process, unauthenticated and without multi-user/multi-process guarantees. Service admin is privileged only inside the isolated sandbox service; no Docker socket is mounted. External Codex review is not yet claimed. No mandatory scope was reduced. The schedule remains unchanged and Day 9 was not started.

## Publication status

Day 8 publication, draft PR, remote CI and review state will be recorded here only after the actual push/API results are observed. The owner authorized publishing this feature branch and opening a draft PR to `develop`; merge is not authorized. No PR link, review or CI result is fabricated in this entry.

Final prepublication check: the focused Day 8 browser workflow was rerun after the final lifecycle-button guard and passed **1 desktop test, with the intentional duplicate mobile-project database test skipped**. The final full suite result is **39 passed / 1 skipped**. `git diff --check` passed; updated Markdown link validation found no missing relative targets. A pattern scan across 31 changed/untracked paths found zero private-key blocks, GitHub/AWS token forms or credential-bearing PostgreSQL URLs. `.env` was confirmed ignored by `.gitignore`; its contents were not printed or added to the evidence pack. Reviewed all source/config/test/documentation/screenshot changes in this same-assistant local self-review. This is not an independent review or a confidentiality guarantee. The Compose service listing showed only QueryFlight app, managed DB, sandbox DB, synthetic external DB and disposable test DB; all reported healthy. No user data, unrelated container or volume was removed.

## Publication and CI checkpoint — 2026-12-19

Verified `origin/develop` at `10501bd354dbdb9f440eec7bca76d30239147221`; the Day 8 feature branch was absent before publication. Published the three reviewed commits and confirmed local/remote feature head `23c7e7af3e0fabeaacdaa4eaec6b8fb33b4e2f1e`:

- `ee269f6` — `feat(sandbox): add isolated PostgreSQL schema lifecycle`
- `d885f92` — `feat(ui): add Performance Lab schema workflow`
- `23c7e7a` — `docs(sandbox): document isolation and Day 8 evidence`

Created [draft PR #9 to develop](https://github.com/panda-510/QueryFlight/pull/9). The PR description records implementation scope, local test counts, source-preservation assertions, screenshots, architecture/safety choices and limitations. Posted the requested [@codex review request](https://github.com/panda-510/QueryFlight/pull/9#issuecomment-7851224706). GitHub returned zero submitted reviews at this checkpoint; no external Codex response, approval or finding is claimed.

On exact head `23c7e7af3e0fabeaacdaa4eaec6b8fb33b4e2f1e`, all six CI jobs passed: push run [50221517102](https://github.com/panda-510/QueryFlight/actions/runs/50221517102) reports backend, frontend and compose-browser success; pull request run [50372467413](https://github.com/panda-510/QueryFlight/actions/runs/50372467413) reports the same three jobs successful. These include backend Ruff lint/format and pytest, frontend lint/typecheck/build, and Compose sandbox plus Playwright regression. GitHub emitted non-blocking Node.js 20 deprecation annotations for the existing Actions versions.

Formatting scope clarification: an ad hoc invocation of `backend/.venv/bin/ruff format --check .` from the repository root included the unchanged `docs/RUNTIME.md` and reported that baseline Markdown file as unformatted. No baseline file was modified. Running the CI-equivalent commands from `backend/` (`ruff check .` and `ruff format --check .`) passed; 59 backend files were formatted. The exact backend Ruff checks also passed in both CI runs above.

The browser test `database-only mode explores and analyzes a real read-only PostgreSQL profile` intentionally skips its duplicate `mobile` project execution because both projects share one database profile and sandbox lifecycle. The desktop execution passes the real workflow, then resizes to 390px, checks horizontal overflow and captures mobile screenshots. This skip does not leave the required Day 8 workflow unverified.

After the evidence-only commit `66517160f506b429095d1daf95c834be1fe4e2b7`, rechecked the exact head and observed all six jobs passing: push run [50374348252](https://github.com/panda-510/QueryFlight/actions/runs/50374348252) and pull request run [50374359564](https://github.com/panda-510/QueryFlight/actions/runs/50374359564), each with successful backend, frontend and compose-browser jobs. A `gh run watch` connection reset once; one fresh `gh pr checks 9` query returned all six passes. Updated the PR description with these run links. PR #9 remains draft and unmerged; Day 9 has not started. This entry records the actual follow-up result; any later evidence-only commit requires a fresh head check before final reporting.

### Latest-head Actions exception — commit `bb63146052e99f2dcfe42aaeb720b60d18507e7f`

The next evidence-only commit triggered new push and pull-request workflows. The push run [50376645938](https://github.com/panda-510/QueryFlight/actions/runs/50376645938) initially failed backend checkout; after one failed-job retry, backend, frontend and compose-browser all passed. The pull request run [50376653803](https://github.com/panda-510/QueryFlight/actions/runs/50376653803) passed backend and frontend, but compose-browser failed at `actions/checkout` both initially and on one retry because the GitHub-hosted runner could not connect to `github.com`; Docker setup, sandbox tests and Playwright did not start. The PR has one failing check at this head. No further retry was made. Local backend and browser suites had already passed, and all six jobs had passed on the preceding head `6651716`; however, the current PR-run infrastructure failure remains an unresolved CI blocker. `@codex review` remains requested, with zero submitted reviews. PR #9 is open, draft and unmerged.

The next documentation-only evidence commit, `b0d66ce9a7516f218b0292088d72c22e7303397e`, triggered fresh workflows and all six jobs then passed on that exact head: push run [50383475721](https://github.com/panda-510/QueryFlight/actions/runs/50383475721) and pull request run [50383486878](https://github.com/panda-510/QueryFlight/actions/runs/50383486878), each with successful backend, frontend and compose-browser. This fresh workflow event cleared the prior transient checkout failure without another job retry.

The subsequent evidence commit `82011e7506ccd325c8c3fd5aaeaa1c423bc7a3bc` also passed all six jobs on its exact head: push run [50384321987](https://github.com/panda-510/QueryFlight/actions/runs/50384321987) and pull request run [50384331466](https://github.com/panda-510/QueryFlight/actions/runs/50384331466), both with backend, frontend and compose-browser successful. PR #9 targets `develop`, remains open and draft, and is unmerged. The requested [@codex review comment](https://github.com/panda-510/QueryFlight/pull/9#issuecomment-7851224706) has zero submitted review responses as of this check. Local and remote branch heads matched and the working tree was clean. This final evidence-only commit requires a fresh CI check on its resulting head before completion.

### Day 8 safety follow-up for [PR #9](https://github.com/panda-510/QueryFlight/pull/9)

Codex inspected creation, deletion, identity checks and lifecycle locking at afb04ae. A real PostgreSQL failure injected before verification reproduced a deleted database with a failed ledger state, blocking further creation. Inspection also found partial cleanup skipped target identity checks. Commit 9a7d0b0 preserves confirmed deletion and commits identity before transactional schema recreation. Cleanup now checks both ledger and target. Invalid identity retained a failed, recoverable database until the fixture restored its own marker.

Four targeted cases passed in isolated Compose. Tests reject unknown UUIDs, wrong service identity, a ledger/name mismatch and missing or altered markers. A separately created lookalike database retained its guard record and primary key table through valid deletion. Event checkpoints exercised all four create/delete conflicts and subsequent reuse. Source row and extracted structure matched, database sets returned to baseline and permits were released. Both disposable projects were torn down. The managed demo was outside these projects. Full backend including database integration passed 230 tests with one existing deprecation warning. Backend Ruff lint and formatting passed. Previous browser results were 39 passed and one shared lifecycle skip. See PR #9 checks for the new push and PR browser runs. External review remains unconfirmed. No Day 9 implementation.

## Day 9 — verified synthetic data, 2026-12-19

Codex used repository inspection, shell, Compose, pytest, Ruff, Playwright, screenshot inspection and the performance-verification and ui-review skills. Started on merged develop edd37d9. Reviewed ownership, catalog and concurrency boundaries, then chose one lifecycle permit, durable intent, atomic COPY and verified clear. No runtime AI or source record extraction.

- 0d389b1 adds generation and storage controls. fe685e1 and bdc0b1 cover PostgreSQL and planning. 0aea9d6 adds the UI and shared browser workflow.
- The first hand-built fixture failed catalog equality. Extracting actual PostgreSQL specs from temporary transactional fixture DDL preserved the original check. Review added disabled-trigger rejection, restricted COPY, composite integrity and failed-clear regression coverage.
- Dedicated qf9lab Compose, PostgreSQL 17.12, 1 CPU and 768 MiB for sandbox-db. Full backend 240 passed, one opt-in scale skip and existing Starlette warning. The scale test passed separately. Backend Ruff lint and formatting passed. Frontend lint, typecheck and production build passed with existing chunk advisory. Full Chromium 39 passed, one shared lifecycle mobile duplicate skipped. Real external fixture sandbox_subjects generated and regenerated 1,000 rows at seed 73 skewed. Inspected [desktop](screenshots/day-09-performance-lab-desktop.png) and [390px](screenshots/day-09-performance-lab-mobile.png) with overflow and page-error checks.
- Real 100 customer / 900 order fixture at seed 42 verified joins, identity sequence and two equal ordered 32-row samples across clear and regeneration. Skew changed the sample. Uniform elapsed seconds 0.01942 and 0.01845, skew 0.01773. Real composite joins matched all 90 children and invalid FK insertion failed. Source probe row 42 and extracted structure stayed unchanged, control database guard retained 73 and database sets returned to baseline.
- Event-gated cancellation rejected conflicting generation, clear and delete. Injected low space after COPY rolled back rows. Simulated interruption via a durable generating marker and fresh Jobs instance required explicit recovery. Clear metadata failure rolled back truncation. Wrong ownership and marker, missing mount, low space and forced timeout rejected. No actual host crash or disk exhaustion induced.

One opt-in run on public.probe_c872d5c90b31d7b2 (id integer PRIMARY KEY), uniform seed 42, qf-1, batches of 2,000. Single observations include generation and verification through ANALYZE before commit. The scale run preceded the later COPY role restriction and trigger check. Final code passed small fixtures. No comparison to query performance or sustained throughput. Host hardware and peak memory were not measured.

| Verified rows | Seconds | Estimated bytes including allowance | Database bytes | Free bytes before | Free bytes after |
|---:|---:|---:|---:|---:|---:|
|10000|0.026993|32137216|8459955|454973984768|454973353984|
|100000|0.157337|170377216|13743795|454973980672|454968066048|
|1000000|1.711189|1552777216|76019379|454973980672|454838681600|

No hard quota. Filesystem availability can change between observations. See [contract and recovery](../docs/SYNTHETIC_DATA.md). External review unconfirmed. Current run results belong to the [feature workflows](https://github.com/panda-510/QueryFlight/actions?query=branch%3Afeature%2Fday-09-synthetic-data) and PR checks.

Published [draft PR #10](https://github.com/panda-510/QueryFlight/pull/10) against develop. All six jobs passed on 7d126adfc2d179a711f0c58de0639467b135ad76 across [push](https://github.com/panda-510/QueryFlight/actions/runs/50499960021) and [pull request](https://github.com/panda-510/QueryFlight/actions/runs/50499988024). The [review request](https://github.com/panda-510/QueryFlight/pull/10#issuecomment-7868946336) had no submitted review at this checkpoint. Final documentation commit results are available in the [PR checks](https://github.com/panda-510/QueryFlight/pull/10/checks). The changed-text scan found no matching private keys, GitHub or AWS tokens or credential-bearing PostgreSQL URLs. Browser coverage used an invalid aggregate to verify error handling. Cancellation and interrupted recovery were exercised at the backend.

### Day 9 conditional merge verification

PR #10 baseline b10948d passed all six checks. Commit 7e309d2 closes a post-commit cancellation window and drops test capabilities to prevent reading the storage mount. The PostgreSQL volume and both read-only mounts reported device 65025. App UID 10001 and the restricted test container reported no directory read access. The COPY role is NOLOGIN and non-superuser with inherited CONNECT, so destination isolation depends on the independently authenticated sandbox engine, verified ledger, marker and schema checks.

Final implementation scale run (separate from the earlier checkpoint) on PostgreSQL 17.12, one CPU, 768 MiB, public.probe_9c18b8818f6de628 (id integer PRIMARY KEY, no identity), uniform seed 42. The first COPY observed pg_write_all_data and origin, and 500 actual 2,000-row batches ran. A separate connection verified ready metadata, 1,000,000 committed rows and 1,000,000 distinct keys. Worker through verification 1.759643 s, start through join including commit 1.776791 s. Database 83,793,587 bytes after commit. Estimated allowance 1,552,777,216 bytes. Budget and reserve each 2,147,483,648 bytes. Free bytes 454,167,846,912 before and 454,024,773,632 after. Source probe and catalog matched, control guard remained 42, dataset cleared and sandbox deleted. No performance equivalence or general relational throughput inferred.

Focused Compose sandbox suite 18 passed, one opt-in skip. Scale test separately passed once. A real deferred constraint violation at commit left zero rows and failed metadata, then clear and regeneration succeeded. Reused cancellation, storage rollback and simulated interruption tests. Commit 5ffeba2 verified mocked browser POST cancellation, cancelled state, no ready results, recovery guidance and confirmed DELETE followed by real generation. Reload required explicit source reselection in the test. Focused Chromium passed once with the duplicate mobile project skipped. Ruff lint and formatting, frontend lint, typecheck and build passed with existing bundle advisory. No full local rerun. No external approval claimed. [Final workflow checks](https://github.com/panda-510/QueryFlight/pull/10/checks).

## Day 10 — Safe index experimentation

**Understand.** Inspected the clean Day 9 develop merge 8eb0cdb, the updated owner authorization, roadmap, runtime findings, plan allowlist and verified sandbox generation paths. Used the repository performance-verification and ui-review instructions. No runtime AI or source database execution was added.

**Plan.** Reuse the sandbox lifecycle permit, identity and schema checks. Allow only bound SELECTs on verified synthetic tables. Use one rollback-only transaction with separate transient NOLOGIN roles. Compare warm medians and preserve noisy outcomes.

**Build.** Backend c3a31e8 and UI 5ca61c4 add controlled experiments and integrate Analyzer and Performance Lab. Reviewed privilege switching, identifier composition, typed inputs, target isolation, deadlines, cancellation and result exposure locally. Corrected three review findings before publication. Default validation errors could echo input, so experiment routes cap fixed-length JSON and return generic validation errors. An existing index named qf_candidate could be confused with the temporary label, so usage now compares the actual random name. Expired callbacks tolerate a replaced job. Local review is separate from GitHub review.

**Verification.** Ran the following commands with local Compose project qf10lab and the documented disposable test profile.

- .venv/bin/pytest tests/test_experiments.py -q --tb=short from backend using its virtual environment (19 passed, invoked as .venv/bin/pytest).
- docker compose -p qf10lab --profile test run --build --rm test uv run --frozen pytest -q --tb=short — 261 passed, 2 skipped (Day 9 and Day 10 operator scale cases), one Starlette TestClient deprecation warning.
- [Opt-in measurement command](../docs/INDEX_EXPERIMENTS.md) — 2 passed, 19 deselected. Real PostgreSQL 17.12 verified successful rollback, a division failure after DDL, cancellation during test-only sleeping CREATE INDEX and EXPLAIN statements observed via pg_stat_activity, a deadline, low-space refusal, lifecycle exclusion and recovery. The source probe retained its schema and record 42. The sandbox schema, existing key, record hash, count and distinct IDs matched. The disposable database inventory returned to its original state.
- [Measured JSON](day-10-index.json) records the original million-row run before review hardening. One CPU, 768 MiB, 3 GiB soft budget, 2 GiB reserve. Uniform seed 42, 999 matches. Gather over sequential scan (44.240, 9.534, 10.157 ms) became bitmap heap/index scans (0.292, 0.275, 0.248 ms). Median planning 0.015 to 0.007 ms, hits 5,406 to 988, zero shared reads on each side. Median execution fell 97.29% (36.93×), but the spread exceeded the gap. **Inconclusive**. Build 282.206 ms, 7,340,032 bytes. No production recommendation.
- Backend Ruff check and format --check passed. Frontend npm run lint, typecheck, build and Prettier checks on the new page and spec passed. Vite reported a large chunk.
- APP_PORT=8099 POSTGRES_PORT=5499 docker compose -p qf10lab --profile database-demo up --build --wait app external-db reached healthy. PLAYWRIGHT_BASE_URL=http://127.0.0.1:8099 npm --prefix frontend run test:e2e passed 41, skipped the duplicate shared-profile mobile journey. The real 1,000-row journey checked [desktop](screenshots/day-10-index-desktop.png) and [mobile](screenshots/day-10-index-mobile.png). Controlled responses cover cancellation and storage failure presentation only.
- Project-scoped Compose down --volumes left no qf10lab containers or volumes. Reviewed staged paths and diff, ran git diff --cached --check and scanned added implementation lines for credential patterns (zero matches). Previous screenshots preserved.

**Publication.** [PR #11](https://github.com/panda-510/QueryFlight/pull/11) targets develop. All six backend, frontend and Compose browser checks passed for 0109487 across [run 50503680329](https://github.com/panda-510/QueryFlight/actions/runs/50503680329) and [run 50503698480](https://github.com/panda-510/QueryFlight/actions/runs/50503698480). The [Codex review request](https://github.com/panda-510/QueryFlight/pull/11#issuecomment-7869486410) had no submitted review or inline response at the evidence checkpoint. External review remains unconfirmed. See [PR checks](https://github.com/panda-510/QueryFlight/pull/11/checks) for the final documentation revision.

## Day 11 — Multi-scale SQL simulation

**Understand.** Verified local and remote develop at d06ea37 from PR #11. Reviewed the authorized milestone exception, architecture, generation descriptor, transactional experiment path, UI and earlier inconclusive benchmark. Applied the repository performance-verification and ui-review skills. Used local code inspection, Compose PostgreSQL, Playwright, screenshot inspection and GitHub CLI. No external model participates in measurement.

**Plan.** Keep one verified workspace with explicit replacement consent. Validate every scale, storage and restricted query before clearing. Hold one lifecycle permit through synchronous child operations. Retain the existing classifier and add sample ranges, MAD and separate result checks. Stop before Day 12.

**Build and review.** c978848 integrates the sandbox, generator and restricted experiment engine. 0233ea7 adds planning and lifecycle tests. 65a5a07 implements Scale Lab and browser coverage. Reviewed identifier validation, fixed destinations, role separation, parameter binding, cancellation, export size, stale previews and cleanup. Fixed a test fixture that fell below the aggregate limit, an ambiguous browser assertion matching two rollback messages, and a shared_buffers display error. PostgreSQL reports 16,384 blocks in units of 8 kB. The evidence corrects that display without editing measurements. An active simulation now prevents the standalone dataset endpoint from mislabeling generation as interrupted.

**Measured evidence.** [Reproduction instructions](../docs/SCALABILITY_SIMULATION.md) and [bounded JSON](day-11-scales.json). DATASET_MIB=4096, QF_SCALE_LARGE=1, project qf11lab, PostgreSQL 17.12, 1 CPU, 768 MiB RAM and 2 GiB reserve. tests/test_sandbox.py -k simulation -qs --tb=short passed 2 with 21 deselected. Uniform qf_sales seed 42, customer_id = 42, one warm-up and three samples per side. In 3.449 s the 1k, 10k, 100k and 1M paired run measured 0.023 → 0.002, 0.210 → 0.006, 2.119 → 0.029 and 9.671 → 0.250 ms. Output counts were 1, 11, 100 and 999. The first difference was below 0.1 ms. Three larger scales met the unchanged improvement rule. The independent baseline-only run measured 0.022 and 0.247 ms. Recalculated medians, MAD and ratios from all samples. Warm-cache observations do not predict production behavior.

**Safety.** Each paired scale passed count and row-hash checks and independent rollback verification. Event barriers tested cancellation at generation, baseline, build, candidate and between-scale boundaries. Active operations rejected competing generation, deletion, clearing, experiments and simulations. Real database failures and deliberately unavailable cleanup verification stopped further work. Reuse passed. The source probe retained record 42 and its schema. Database inventories matched and operation slots were released. The existing independent sentinel regression also ran. Exported SQL uses bound placeholders. Added-line credential patterns had no matches.

**Final local checks.** docker compose -p qf11lab --profile test run --build --rm test uv run --frozen pytest -q --tb=short passed 271 with three operator scale skips and one TestClient deprecation warning. Backend Ruff check and format --check passed. Frontend lint, typecheck, production build and Prettier checks on new files passed. The Vite chunk advisory remains. APP_PORT=8098 POSTGRES_PORT=5498 docker compose -p qf11lab --profile database-demo up --build --wait app external-db reached healthy. PLAYWRIGHT_BASE_URL=http://127.0.0.1:8098 npm --prefix frontend run test:e2e passed 43 with one duplicate shared-profile skip. Real UI coverage includes both modes, keyboard use, confirmation, plans and a downloaded JSON file. Controlled HTTP responses cover error and cancellation presentation. Inspected [desktop](screenshots/day-11-scale-desktop.png) and [mobile](screenshots/day-11-scale-mobile.png). Project-scoped down --volumes left no qf11lab containers or volumes. Preserved earlier evidence.

**Publication and CI.** [Draft PR #12](https://github.com/panda-510/QueryFlight/pull/12) targets develop. On f5ecbfd the [push run](https://github.com/panda-510/QueryFlight/actions/runs/51103775092) passed. The [PR run](https://github.com/panda-510/QueryFlight/actions/runs/51103827240) passed backend and frontend but failed in test_safety_partial[True] teardown. One pg_stat_activity snapshot observed another client. Its identity was not captured. A transient disconnect or pg_isready probe was plausible. The revised test polls fresh snapshots for up to one second and still requires zero other clients. A regression holds a real connection and confirms detection before disposal. No production guard changed. Rechecked Ruff, Compose sandbox tests (21 passed, 3 opt-in skips) and full backend (272 passed, 3 opt-in skips). Disposable project cleanup verified again. See [final-head checks](https://github.com/panda-510/QueryFlight/pull/12/checks). [External review requested](https://github.com/panda-510/QueryFlight/pull/12#issuecomment-7957916656), no submitted review or inline comments at this checkpoint.

## Day 12 — Core CLI and API-only benchmarking

**Understand and plan.** Verified 976a2b0 on local and remote develop. Read the owner-authorized Day 12 scope, architecture, earlier result and cancellation contracts, Compose and UI conventions. Used performance-verification and ui-review with local code inspection, Docker Desktop, pytest, Playwright, real CLI subprocesses and GitHub CLI. Chose one backend engine, exact origin registration, DNS checks at preview and start, pinned transport and separate synthetic target counters. No runtime AI or instrumentation of the fixture.

**Build.** dc4a8d7 implements the bounded engine, dc49045 the CLI, c3f0f68 the browser and 4156123 the independent service and verification. Reviewed CORS, host and action headers, URL and address policy, redirects, credential boundaries, accounting, cancellation and semaphore release. The initial CLI smoke request lacked the local action header and was rejected. Added the header. Restricted origin overrides to definitions without private inputs. Fixed test assertions matching ordinary summary field names, used a deterministic fixture disconnect instead of a platform-dependent unlistened port, selected accessible combobox roles and sized chart windows by actual duration. No real tokens were used.

**Independent evidence.** The app reached the separate uninstrumented HTTP container through the Compose network. A second host process bound only to 127.0.0.1:19091 received three successful requests through host.docker.internal with its Docker Desktop address registered. [Machine-readable run](day-12-http.json) records real GET /ok results and target counters. No warm-up, Python 3.12.16, HTTPX 0.29.0 and a 0.5 CPU / 128 MiB fixture. At concurrency 1 the 100 completed requests took 4.407 measured seconds at 22.69/s, mean 44.02 ms and p50/p90/p95/p99 of 44.42/45.75/47.02/48.11 ms. At concurrency 10 the 1,000 completions took 4.496 measured seconds at 222.44/s, mean 44.57 ms and 44.34/48.38/50.25/53.76 ms. All statuses were 200. Zero timeouts and errors. Independently checked window counts, rates and target started/completed deltas of 100 and 1,000. This is a fixture observation only.

**Verification.** Ran the [CLI procedure](../docs/CLI.md) against qf12lab at 127.0.0.1:8097 with scripts/check_cli.py, including the opt-in checkpoint once. Actual wrapper checks passed help/version, status, stdin analysis, authenticated POST, validation, unavailable service, selected definitions, base override, JSON and human output, file export, cancellation, SIGINT, deadline, reuse and exit codes 0/2/3/4/130. Targeted HTTP suite passed 45 tests. The full docker compose -p qf12lab --profile test run --build --rm test uv run --frozen pytest -q --tb=short passed 317 with three existing opt-in database skips and the TestClient advisory. Backend Ruff lint and format, verification script lint, frontend lint, typecheck, new-file Prettier checks and production build passed. Existing Vite large-chunk advisory remains.

Compose database-demo and api-demo reached healthy. PLAYWRIGHT_BASE_URL=http://127.0.0.1:8097 npm --prefix frontend run test:e2e passed 44 and skipped the existing duplicate shared database lifecycle. Verified actual authenticated POST, rate cap, warm-up, status and percentile rendering, JSON download, cancellation, failure, keyboard and overflow checks. Inspected [desktop](screenshots/day-12-http-desktop.png) and [mobile dark](screenshots/day-12-http-mobile.png). The HTTP project runs after the database journeys. Service log scan found no fixture auth or private header markers. Added-line credential patterns found no matches. The fixture had no published ports and app and database ports were loopback-only. Stopped the host process and verified no qf12lab containers or volumes remained after project-scoped cleanup. See [limitations](../docs/API_BENCHMARKING.md).

**Publication.** 3e04fff records the measurements and screenshots. [Draft PR #13](https://github.com/panda-510/QueryFlight/pull/13) targets develop. The [first](https://github.com/panda-510/QueryFlight/actions/runs/51115732290) and [second](https://github.com/panda-510/QueryFlight/actions/runs/51115790921) workflows started on that revision. Use [current PR checks](https://github.com/panda-510/QueryFlight/pull/13/checks) for the latest commit. [Codex review requested](https://github.com/panda-510/QueryFlight/pull/13#issuecomment-7959690154), external approval unconfirmed.

## Day 13 — Performance budgets and regression gates

**Understand and plan.** Verified 8b3747d locally and remotely and its second parent 5a0427e. Used the performance-verification and ui-review skills, Git, local source inspection, Compose, Python, CLI subprocesses, Playwright, screenshot inspection and GitHub CLI. Kept execution separate from comparisons. Chose reviewed portable files and public workload labels because HTTP exports deliberately omit private inputs. No runtime AI.

**Build.** efaa509 introduced strict projections, local APIs and comparison tests. f60932a added offline CLI commands. 6d19fcf added the independently measured reference, example policies and verification harness. 56284f1 implemented the Baselines UI and 34f5bb7 the PR workflow. [Calculation and compatibility policy](../docs/PERFORMANCE_BUDGETS.md) includes direction-aware change, percentage points, absolute limits, tolerance, zero references and missing required measurements. The existing Day 11 baseline artifact yielded a 0.247 ms final-scale median from three measured samples without another database experiment.

**Real trials.** The [integration procedure](../docs/CI_INTEGRATION.md) ran against disposable qf13lab on loopback port 8097. The independent HTTP fixture used the same GET, 100 measured requests, two warm-ups, concurrency five and three-second timeout. Only the application behavior changed. [Healthy](day-13/healthy.json) passed at 107.05 req/s and 52.50 ms p95. [Regressed](day-13/regressed.json) failed at 108.96 req/s and 50.76 ms p95 with 100 HTTP 503s. [Corrected](day-13/corrected.json) passed at 111.96 req/s and 46.95 ms p95. All other measured responses were 200. Zero timeouts. Timing is advisory. The real FastAPI/SQLAlchemy PostgreSQL five-order responses were equal. [Eager](day-13/sql-healthy.json) used two queries, [lazy](day-13/sql-regressed.json) six with four repeats and one potential N+1 finding, and [corrected](day-13/sql-corrected.json) two. Both series returned actual CLI codes 0, 5, 0. Subprocess checks also exercised JSON and human output, file export, refusal to overwrite, explicit replacement, validation, invalid input (2), incompatible datasets and missing SQL observations (6).

**Verification.** 52 focused tests passed. Full Compose pytest passed 369 with three pre-existing opt-in skips and a TestClient deprecation warning. Ruff lint and format, frontend lint, typecheck and build passed with the existing bundle advisory. The initial Playwright assertion counted hidden details twice. Scoped it to visible measurement summaries. A mistaken test command substitution replaced the loopback address with 137.0.0.1. Stopped the run after navigation errors and used the verified loopback address. Replaced obsolete placeholder assertions with working Baselines navigation checks. Final browser run passed 46 with the existing duplicate mobile database lifecycle skipped. Inspected [desktop](screenshots/day-13-desktop.png) and [dark mobile](screenshots/day-13-mobile.png) results, keyboard controls, overflow and console checks. Preserved historical captures. Removed only the disposable qf13lab Compose project and verified zero remaining containers and volumes. No claim of external approval or production performance.

**Publication.** e64b62d published the observations in [draft PR #14](https://github.com/panda-510/QueryFlight/pull/14) against develop. The six [push](https://github.com/panda-510/QueryFlight/actions/runs/51372765065) and [PR](https://github.com/panda-510/QueryFlight/actions/runs/51372851020) checks passed on that head. [Performance gate](https://github.com/panda-510/QueryFlight/actions/runs/51372851174/job/158721998612) also passed. Inspected Actions logs for both series. HTTP error percentages were 0, 100 and 0 with p95 86.82, 43.08 and 42.79 ms. Query counts were 2, 6 and 2 with equivalent responses. Both negative controls returned 5, and all healthy and corrected controls returned 0. The independent enforcement step passed against the separately checked out fixture policy. [Latest head checks](https://github.com/panda-510/QueryFlight/pull/14/checks) track subsequent evidence revisions. [External review requested](https://github.com/panda-510/QueryFlight/pull/14#issuecomment-7998874511), approval unconfirmed. No branch protection settings changed.

**Conditional merge review.** Rechecked the seven successful checks on 9e0dc79 in [push](https://github.com/panda-510/QueryFlight/actions/runs/51376041002), [PR](https://github.com/panda-510/QueryFlight/actions/runs/51376392290) and [gate](https://github.com/panda-510/QueryFlight/actions/runs/51376392317) runs. The gate log confirmed equivalent five-order responses, both 0/5/0 control sequences and a passing independent enforcement step. Policy files come from a separate checkout. The candidate evaluator and writable runner remain trust boundaries. No protection settings changed.

Two targeted tests reproduced false passes at a 9 to 10 ms increase with an 11.11111111111111 percent limit and 100 completions in three seconds with a 33.333333333333336 req/s minimum. Compare exact ratios before display conversion and reject lossy decimal imports. Guard status comparisons across HTTP and Scale Lab inputs so incompatible sources return a decision. After correction, 59 focused tests passed, Ruff lint and formatting passed and the offline CLI returned 0/5/0 for each of the two saved control series with Markdown and JSON output. No new benchmark or scale trial was needed locally. See [PR checks](https://github.com/panda-510/QueryFlight/pull/14/checks) for the corrected revision.

## Day 14 — UI-first external integration

### Understand and plan

Verified local and remote develop at 3a5beb3 (PR #14). Reviewed the repository instructions, onboarding requirements, roadmap, UI and performance skills, database manager, sandbox ownership, HTTP transport and offline gates. Codex used local source inspection, editing, Compose, pytest, Chromium Playwright, screenshot inspection, CLI and GitHub CLI. Reused the existing engines and added bounded setup actions instead of a second runner or durable credential store.

### Build and verify

- 821a638 adds the local registry, profile generation checks, pinned destinations, import worker and synthetic documents. 18f4ed5 connects the browser workflows. 1418456 adds parser, policy, profile and real browser checks.
- Disposable Compose project qf14lab started healthy with PostgreSQL and HTTP demo services. The database test used the independent external-db fixture, entered a new connection through the UI, rejected incorrect credentials, missing CA trust and a mismatched DNS alias, then accepted the matching certificate. It edited the profile, connected, inspected app metadata, recreated the schema, generated 1,000 synthetic rows, exercised index and scale workflows, cleaned up, disconnected, reconnected, switched and removed. SHA-256 digests of app schema plus records from pg_dump matched before and after, excluding backslash control lines with per-dump nonces. The dump remained in test memory.
- The separate Python HTTP fixture had an operator alias for older tests. The independent-api origin required explicit browser registration. Inspected and authorized its address, fetched direct OpenAPI JSON, uploaded JSON, YAML and Postman, selected two operations, configured one, ran it twice and cancelled a third run. Verified unresolved variables, invalid destinations, keyboard activation, clearing private fields on URL changes, export, comparison and revocation.
- [Portable comparison](day-14-import.json) uses two 30-request POST runs, concurrency two, 35 ms fixture delay, no warm-up. Each returned 30 HTTP 201s, zero errors or timeouts. Current elapsed 1.2181 s, 24.63 requests/s, p50 83.13, p90 89.84, p95 90.20 and p99 90.37 ms. Small local samples, no improvement claim. Browser and offline CLI gate both passed the absolute 0% error budget. CLI exit 0 using the exported baseline and current snapshots with an equivalent policy-v1 budget.
- Docker Desktop host.docker.internal reached a separate host process on port 19091, imported OpenAPI 3.1.0 and recorded three HTTP 200s. Removed that grant and stopped the fixture. A separate ephemeral loopback HTTPS server checked pinned dynamic transport, SNI and Host. A test-local certificate trust bundle accepted localhost. Default trust and the wrong hostname failed, with the lifecycle permit reusable. No TLS verification bypass. No production or public systems tested.
- Security review covered origin/action checks, re-resolution, internal addresses, option injection, cleanup, stale responses, script and reference handling, resource bounds, text rendering and export privacy. Corrected stale schema display, cleared private fields on URL edits, limited expanded parser bytes and isolated the child environment. Corrected browser selectors for populated fields and cleared an obsolete base URL error. No credential-pattern matches in the staged implementation. No raw passwords or application dumps saved. Tests suppress credential-bearing Playwright traces.
- Compose pytest 410 passed, 3 opt-in storage, million-row index and four-scale checkpoints skipped. Existing large-data evidence retained. Starlette TestClient deprecation advisory. Backend Ruff lint and format checks passed. Frontend ESLint, TypeScript and production build passed with the existing chunk advisory. Final Playwright 47 passed, 1 skipped in 41.6 s. The shared PostgreSQL lifecycle runs once with both viewport sizes to avoid conflicting mutations.
- Screenshots for [database desktop](screenshots/day-14-database-desktop.png), [database mobile](screenshots/day-14-database-mobile.png), [collection desktop](screenshots/day-14-collection-desktop.png) and [collection mobile](screenshots/day-14-collection-mobile.png). Prior screenshots preserved.
- [Setup and isolation](../docs/EXTERNAL_INTEGRATION.md) and [import limits](../docs/API_IMPORT.md) describe trusted-local single-process use, one IPv4 destination, volatile registrations, manual private-input comparability, supported subsets and separate API test instances. Linux host routing, cross-project routing, remote installations and five-minute onboarding were not measured. Day 15 acceptance and freeze remain pending. No merge authorized.

### Publication

Published documentation and measurements at 7a80137 in [draft PR #15](https://github.com/panda-510/QueryFlight/pull/15) targeting develop. [Requested Codex review](https://github.com/panda-510/QueryFlight/pull/15#issuecomment-8002168942). No external approval confirmed at publication. The initial [push](https://github.com/panda-510/QueryFlight/actions/runs/51394482807), [PR](https://github.com/panda-510/QueryFlight/actions/runs/51394553983) and [budget](https://github.com/panda-510/QueryFlight/actions/runs/51394553837) checks were queued or running at inspection. Use [current PR checks](https://github.com/panda-510/QueryFlight/pull/15/checks) for the exact publication head, including this evidence update.

### Day 14 conditional merge review

Confirmed all seven checks on e93cb24 in [push CI](https://github.com/panda-510/QueryFlight/actions/runs/51394640148), [PR CI](https://github.com/panda-510/QueryFlight/actions/runs/51394653243) and the [performance gate](https://github.com/panda-510/QueryFlight/actions/runs/51394653232). The external review request remained unconfirmed. Focused local review found that a stale tab could list tables, analyze schema or request a plan against a newly active profile. The existing check during a request did not catch switches before the request.

Reproduced on the disposable PostgreSQL fixture after reconnecting from generation 1 to 3. All three old-generation requests returned 200 before correction. Bound dashboard requests to the selected generation, checked under the profile lock before use, and retained the existing in-flight checks. The same three requests returned 409 with generation 1 and 200 with generation 3 after correction. Added stale-request assertions including disconnect and a two-tab browser regression that rejects a switched profile before displaying its tables.

Compose pytest for database integration and onboarding passed 37 tests. The targeted Playwright database lifecycle passed once across both viewport sizes, including TLS, sandbox cleanup and matching source digests. Backend Ruff lint and formatting, frontend lint, type checking and production build passed. Reused original screenshots, large-data and HTTP measurements. The two POST plans match and only the 0% absolute error budget was demonstrated. No physical memory erasure guarantee. The parser uses structural limits, a subprocess deadline and a minimal environment, without an OS filesystem or network jail. See [PR checks](https://github.com/panda-510/QueryFlight/pull/15/checks) for the corrected commit.

## Day 15 — independent application acceptance and freeze

**Understand.** Verified develop and origin/develop at c3a3450 with a362ea5 as the Day 14 implementation parent and a clean tree. Reviewed repository instructions, architecture, integration and security boundaries, the performance-verification and ui-review skills and prior results. Selected fastapi/full-stack-fastapi-template 0.12.0 at 84c5a9e11a9e58262599e3d772f5386924e02ca7 (MIT). The upstream ASGI application, SQLModel models, authentication, migrations and API were unchanged.

**Plan.** Use independent local PostgreSQL and Uvicorn, a separately cloned QueryFlight, timed Chromium input, external operator checksums, an opt-in trace wrapper and offline checks on the same exported artifacts. No writes through the imported API. No application redirection. Codex used Git, GitHub CLI, shell scripting, uv, Compose, Python, Playwright, screenshot inspection and diff review.

**Build and correction.** The first checkout showed a port collision and non-root read failure with a restrictive umask. Repeated installation using normal public source permissions and private secrets. Corrected an upstream environment choice and browser locator. The external user table exposed an unsupported PostgreSQL character varying without a width. 77d66a9 accepts only the exact built-in spelling and uses the existing bounded text domain. Regression coverage exercises DDL, generation and malformed type rejection. A new remote clone of the corrected branch passed without source edits. The upstream repository remained clean.

**Verify.** [Acceptance matrix](day-15/README.md) links actual installation timings, profile and import verification, both preservation snapshots, synthetic SQL comparison, two authenticated HTTP runs, in-process tracing, CLI reports and desktop/mobile captures. Both gate policies matched browser metrics, with CLI exits 0 and 5. The external application used a derived Postman collection for bearer credentials because automatic OAuth2 is unsupported. The source and API were never connected to the sandbox.

Full corrected Compose backend 410 passed and three opt-in large-data skips. Browser 47 passed and one duplicate mobile lifecycle skip, with mobile verified inside that test. Backend lint and formatting, frontend lint, type check and build passed. The local performance workflow exercised healthy, failing and corrected HTTP and SQL controls and the required healthy CLI gate. The production bundle warning and TestClient advisory remain. Review included pinning, TLS trust, stale selection, role checks, isolation, cleanup, safe document bounds and redaction. Original evidence is preserved. No claim of guaranteed memory erasure, human onboarding speed or production suitability. Day 15 freezes the verified scope. Day 16 is not authorized.

## Day 16 — HTTP DNS compatibility investigation (2026-12-25)

- Codex traced the Day 15 checks at `4790e4a` in `app/onboarding.py:95` and `app/http_target.py:274` (under backend). Both required exactly one unique IPv4 answer. This simplified pinning but excluded safe stable sets. Reproduced HTTP 409 “Expected a single IPv4 address.” with controlled answers for api.test and with two Compose API replicas. Both fixture counters stayed at zero. No traffic went to public targets.
- Owner approved the API-only exception during investigation. No wire format, PostgreSQL single-address rule, HTTP transport or benchmark timing change. Validated all answers, retained explicit operator pins, compared unordered sets and pinned one destination. No fallback on connection failure. See [policy](../docs/API_BENCHMARKING.md).
- Used the performance-verification skill, local pytest, Docker Compose, Playwright and a temporary TLS fixture. Local backend virtual environment ran `python -m pytest -q tests/test_onboarding.py tests/test_http_benchmark.py` with 95 passes. Ruff check and format check passed for app and tests. Compose test profile ran `uv run --frozen pytest -q -rs --tb=short` with 426 passes and three opt-in skips (sandbox storage, million-row index and four-scale measurements). Existing Starlette TestClient deprecation warning remains.
- Packaged runtime on loopback port 8096, isolated Compose project qf16dns. For reproduction use the api-demo profile with one api-fixture and a second service extending api-fixture under a different service name, inheriting its independent-api alias. Keep the demo shortcut registered only for api-fixture. Inspect and register http://independent-api:9090, then preview and start GET /ok twice with 2 warm-ups, 10 measured requests and concurrency 2 per trial. Read /stats on each replica before and after. Docker returned 172.21.0.2 and 172.21.0.4. Final runtime counters for the confirmed .2 went from 133 to 145 to 157 and .4 stayed at zero. Each trial recorded ten measured HTTP 200s, two successful warm-ups and zero failures. These are routing checks, not performance claims. Revoked the grant.
- Both existing Playwright api-benchmark project tests passed on the final image (14.4 s, --no-deps, temporary artifact directory). They exercised the single demo target and dual-address independent import/benchmark workflow. Local loopback TLS probe used a temporary self-signed certificate for fixture.test and test-process trust only. Observed the original SNI, one success with matching trusted name, one failure without trust and one failure for wrong.test with trust. No public HTTPS or CDN performance testing. Removed the disposable project and verified zero remaining project containers and volumes.

## 2026-12-25 — Day 16 UI consistency review

**Understand and plan.** Owner excerpt — “Never persist passwords, bearer tokens, database credentials, authorization headers or sensitive request bodies in browser storage.” Preserved the approved DNS commit 31b917b on top of develop 4790e4a and kept the separate release draft out of this branch. Inspected the shell, ten routes, nested workflows, prompts, shared controls and local authorization checks. Applied the repository ui-review skill. Codex used Git, shell, Docker Desktop, Playwright Chromium and visual screenshot inspection. Model selection and effort were not recorded.

**Build, test and review.** Preserved backend policy. Reproduced the Vite 403, verified the Host correction, corrected duplicate landmarks and addressed the connection setup race observed during retry testing. The [route audit and actual results](day-16/README.md) include 20 screenshots, browser storage checks and controlled failure cases. No new framework or dependency. Remote CI and any external review outcome are tracked on the draft PR. No approval or merge is implied.

## 2026-12-25 — Day 16 onboarding and durable workspace

**Understand.** The owner reported difficulty choosing the first integration, finding the right laboratory and retaining approvals. Reviewed the existing setup routes, DNS safeguards, SQLite volume, in-memory browser library and regression file formats. The owner authorized a scoped extension of the Day 15 freeze.

**Plan and build.** Kept authority on the backend. Commit 6ecb14b persists explicitly inspected origins and checks policy and DNS at reuse. Commit 5de9264 adds the guided workspace, reuse of the original management editors and browser recovery. Used the repository UI review and performance verification workflows with Git, Compose, real Chromium, temporary service fixtures and controlled DNS tests. No runtime AI or third-party load.

**Verification.** [Detailed checks and 24 screenshots](day-16/README.md) record independent in-process capture, TLS PostgreSQL, imported HTTP testing, restart and revocation, immediate-reload repair and sandbox test isolation. Inspected decrypted browser records for synthetic private values. Automated evidence only. No external review or human acceptance is claimed.

- Isolated Compose backend suite passed 427 tests with three opt-in skips for storage, million-row indexing and four-scale PostgreSQL measurements.
- Packaged Chromium at localhost:8000 passed 61 tests with one skipped duplicate mobile database lifecycle. The shared database run also exercises mobile layout.
- Vite on 127.0.0.1:5196 passed 14 desktop and mobile checks. Ruff lint and format, ESLint, TypeScript and the production build passed.

[Draft PR #17](https://github.com/panda-510/QueryFlight/pull/17) remains subject to separate merge approval. CI results are attached to the corresponding GitHub commits. Day 17 has not started.

## Day 16 merge and Day 17 scalable HTTP benchmarking

- **Understand** — Inspected [PR #17](https://github.com/panda-510/QueryFlight/pull/17) at c6cd5ea, seven successful checks, conflict and review thread status. With owner approval, merged at 1e699b5 and verified the synchronized clean develop tree against the feature head. External review and human usability acceptance remain unconfirmed. The old HTTP pool already bounded concurrent tasks and reused connections. Cumulative samples and repeated sorting during polling scaled with request count.
- **Plan** — Applied the repository performance and UI review checklists. Keep a single authorized destination, the existing CLI and report version, exact small trials and the Day 16 workspace. Bound large distributions and history. Independently count actual loopback receipts and separate failures from goodput. Keep the Day 20 deadline.
- **Build** — Implemented engine and verification changes in 3bf404f and browser changes in 9b77abe. Added explicit volume confirmation, preset and custom pacing, separate outcome statistics, rate-limit feedback and live job recovery. Fixed a chart variable caught by TypeScript and scoped the revocation test to its fixture when several saved approvals existed. The browser tests exercise the new preset selector and reload.
- **Verify** — Local backend suite passed 431 with three opt-in database skips. Packaged Chromium passed 62 with one duplicate mobile database lifecycle skip covered by the desktop workflow including resize. Vite workspace checks passed 14 across desktop and mobile. Ruff lint and formatting, ESLint, TypeScript and production build passed. Vite flagged a large bundle and Starlette emitted a TestClient deprecation warning. CLI checks and the example gate passed. Intentionally regressed HTTP and SQL controls exited 5 as expected, corrected controls passed and both order routes matched. Security coverage included destination policy, approval revalidation and revocation, credential privacy and confirmation. No public service received benchmark traffic.
- **Evidence** — [Reports, resource measurements, strict receipt failures, follow-up trials and screenshots](day-17/README.md). The CLI created and validated baselines for all six reports. The single-worker control passed the strict check with 1,000,000 independently received HTTP requests, zero failures and no live connections after shutdown. Chromium imported the million-attempt report into Baselines and retained it across reload. Check the [Day 17 PR](https://github.com/panda-510/QueryFlight/pulls?q=is%3Apr+head%3Afeature%2Fday-17-scalable-http) for final-head CI. External review is unconfirmed. Await owner approval before merge.

## Day 17 mandatory HTTP completion review

- **Understand** — Audited cf99ab3 from form and CLI through import, target validation, confirmation, dispatch and reporting. Existing execution coverage did not establish database effects. Single calls needed manual setup and the body was constant.
- **Plan** — Reuse the endpoint contract, server-side pin and preview/start checks. Exercise an independent loopback receiver backed by disposable PostgreSQL. Preserve original measurements. Diagnose waits at the original concurrency and timeout.
- **Build** — Added a single-call preset, deterministic body-only ordinal and CLI-to-PostgreSQL regression. Two instrumented 100k runs reproduced 22 and 19 pre-send timeouts. The second captured client lock acquisition on all 19. Isolated each worker's reusable transport while retaining a verifying TLS context, pin, limits and zero retries.
- **Verify** — [Method matrix, raw diagnostics, rerun and screenshots](day-17/HTTP.md). The strict ten-worker rerun passed with 1,000,000 receiver-confirmed HTTP 200s and no timeouts. Backend passed 438 with three opt-in skips. Initial browser selectors failed on a select and an edited textarea. The test also needed to account for authentication resetting to none. Role-based selectors and reselecting bearer verified private-field clearing. Final packaged Playwright passed 63 with the duplicate mobile database case skipped. Vite passed 14. Ruff lint and formatting, ESLint, TypeScript, production build, CLI and regression checks passed. Degraded controls exited 5. Vite bundle and Starlette warnings persist. See [PR #18](https://github.com/panda-510/QueryFlight/pull/18) for final-head CI. External review remains unconfirmed. No merge or Day 18 work.

## Day 18 verification and usability review

- **Understand** — GitHub showed Day 17 PR #18 still open at 5239f63. Created a separate branch without merging it. Inspected all twelve routes, stored projections, service status, benchmark counters, SQL findings, synthetic index outcomes and budget reports. The old Overview emphasized demo readiness. The comparison route could select the latest server result instead of the displayed run.
- **Plan** — Reuse the existing status endpoints, trace list and saved public projections. Keep findings deterministic and preserve the backend contracts. Use separate Compose projects for backend tests, the packaged UI, a clean clone and prepared offline startup. Keep a human test protocol separate from automated evidence.
- **Build** — bf44b57 shares last-checked status, exposes recent measurements and saved outcomes, adds conditional next steps and fixes the measurement handoff. A separate fresh-context Codex static review identified a cross-client selection risk, a completion/cancel race and a missing failure breakdown. A setup label was also corrected. [Review and handoff](day-18/REVIEW.md) record what ran and what was outside scope. No GitHub reviewer approval or human acceptance is claimed.
- **Verify** — Applied the repository UI review and performance verification checklists. The first opt-in run stopped at the scale storage guard. All 441 backend tests passed with the documented 4,096 MiB test budget. Packaged Chromium passed 67 with one duplicate lifecycle skip. Vite passed 16. Both regression gates rejected degraded controls and accepted corrected ones. Ruff, ESLint, TypeScript and the production build passed. Reviewed desktop and mobile captures. The clean clone was ready before and after restart. Internal-only networks passed prepared runtime smoke checks. [Evidence and limitations](day-18/README.md) · [Five retrospective case studies](day-18/CASE_STUDIES.md) · [Human test checklist](../docs/USABILITY_ACCEPTANCE.md).
- **Repeatability** — Ten workers, a five-second request timeout, no pacing, no warm-ups and no retries. The independent local fixture counted exactly 1,000,000 HTTP 200 requests. Zero failures. Measured duration 259.209 seconds and goodput 3857.896/s. Approximate p95 2.992 ms and p99 5.866 ms. Peak client RSS 73.80 MiB and process CPU 90.84% of one logical core. Maximum sampled snapshot 40,880 bytes. All ten connections closed, zero worker tasks remained and the lifecycle permit was released. [Raw evidence](day-18/README.md#repeated-million-request-control).

## Day 18 conditional merge verification

- **Understand and plan** — Verified all seven checks on 5239f63 before merging [#18](https://github.com/panda-510/QueryFlight/pull/18). Synced develop to 32470d7 and compared identical trees. Confirmed FastAPI returned JSON on unknown HTML navigation. Reused the existing React wildcard and recovery link.
- **Build and verify** — 50e4f45 narrows document fallback without changing origin validation. Docker pytest passed 442, packaged Chromium passed 71 with one duplicate lifecycle skip, and Vite passed 20. Lint, formatting, types, build, CLI and both performance gates behaved as expected. [Route checks, screenshots and limitations](day-18/README.md#direct-navigation-correction) · [Day 18 checks](https://github.com/panda-510/QueryFlight/pull/19/checks). The owner authorized a conditional merge. Human usability acceptance and GitHub reviewer approval remain unconfirmed.

## Pre-release hardening after Day 18

- **Understand** — Started from clean develop ffb147b. Independent agents reproduced a PostgreSQL 17.12 preview rejecting three ordinary tables, incorrect index fidelity, stale plan output and a stuck schema action. The operator's original execution was separate from our disposable fixtures.
- **Plan** — Keep source access read-only. Use bounded metadata classifications, synthetic values, the existing authorization boundary and separate measurement and comparison runs. Apply the repository UI and performance checklists. Separate developer installation from implementation review.
- **Build** — ad96fe5 reconstructs owned serials as fresh identities, reports safe omissions, verifies indexes before foreign keys, correlates simple estimated predicates with catalog evidence and invalidates stale results. The CI commerce check uses only the disposable database-demo fixture.
- **Verify** — 444 backend tests, 73 packaged Chromium tests with one shared-lifecycle skip, one additional commerce workflow and 30 Vite checks passed. The independent candidate review repeated the browser workflow and source snapshot comparison. A separate native PostgreSQL 16.14 security pass reran the identified integrity failures. See [defects, measurements, review boundaries and installation](../docs/RELEASE_QA.md), [HTTP run](release-qa/http-10000.json) and [resource observations](release-qa/resources-10000.json). Six assigned QA roles and a fresh review contributed. The installation session initially hit a usage limit and later succeeded. Agent counts overlap. No human acceptance or GitHub reviewer approval is implied.

## QF-R01 live deployment investigation

- **Understand** — Independent reviewers checked the Docker listener, PostgreSQL compatibility code, fresh Chromium UI and source preservation. The pre-fix message came from the actual serving backend. The checkout was already newer. The browser and API both showed 0/3 and four default issues.
- **Build** — Replaced only the serving app with the same Compose settings. Added [deployment diagnostics](../docs/DATABASE_SANDBOX.md#troubleshooting-a-stale-compatibility-preview), removed source modification guidance and aligned the disposable regression with the four observed defaults.
- **Verify** — Real read-only catalog extraction supported 3/3. The isolated commerce regression passed on the CI loopback address after an initial browser fetch failure. Both legacy-response viewport tests passed after correcting a test label matcher. Ruff, ESLint, type checking and build passed. [Scope and pending live acceptance](../docs/RELEASE_QA.md#qf-r01-deployment-follow-up). Keep the PR in draft.

### R01 live acceptance on PR #20

- **Understand** — Confirmed the actual reconnected profile in Chromium and the active Docker process. The module checksum matched 335e361. The earlier deployment diagnosis and separate CI fixture remain historical evidence.
- **Verify** — Six live browser phases passed across creation, generation and experiment, analysis and estimated plan, scaling and budgets with cancellation, clearing and deletion. Read-only checks verified the empty sandbox, generated keys, rollback and physical removal. Repeated source digests matched from immediately before creation through final cleanup.
- **Independent review** — Separate agents inspected preservation and compatibility, cancellation behavior and budget semantics. They supplied checks for ownership, interrupted generation and distinct baseline-only exports. The lead ran live acceptance. No human sign-off is implied. See [measurements and screenshots](../docs/RELEASE_QA.md#r01-live-browser-acceptance) and [PR #20](https://github.com/panda-510/QueryFlight/pull/20). R01 closed for this deployment. Keep the PR in draft pending owner confirmation.

## Post-PR 20 release fixes

- **Understand** — The CLI reviewer reproduced exit 2 at 1,000 requests. The UI reviewer confirmed the existing PostgreSQL counts and shared 409 handler. The placeholder reviewer traced the generic error to JSON decoding and CLI error handling. Packaged captures reproduced the incomplete table list and generic errors.
- **Build** — Preserved explicit confirmation, sourced all four counts from the summary, added field-level validation and clarified strict body syntax. Independent regression review identified stale policies after invalid edits and silent decimal rounding. Clearing invalid saved policies and checking numeric round trips addressed both. A browser failure revealed that assigning both threshold errors together focused the second field. The correction records them in visual order. The measurement selector now uses its accessible combobox role.
- **Verify** — The initial archived build inherited overly restrictive file permissions. Restoring ordinary read access to the isolated checkout fixed startup without changing the runtime user. Both new dataset cases failed on the original package. All five focused cases passed after correction. See the [release record](../docs/RELEASE_QA.md#focused-corrections-after-pr-20) for full suite counts, the independent gate controls, checkpoint export and before/after screenshots. Counts overlap. Local checks do not establish GitHub Actions status.

### PR 21 merge verification

- The owner authorized [PR #21](https://github.com/panda-510/QueryFlight/pull/21) only. Approved head `dad3fe6d60cd85a632c90ed382cd5a445a12813c` passed all seven checks across [push CI](https://github.com/panda-510/QueryFlight/actions/runs/52151285932), [PR CI](https://github.com/panda-510/QueryFlight/actions/runs/52151348289) and the [performance gate](https://github.com/panda-510/QueryFlight/actions/runs/52151348263). [Codex review was requested](https://github.com/panda-510/QueryFlight/pull/21#issuecomment-8127235982). No external review response was recorded at verification.
- [Merge 8940c85](https://github.com/panda-510/QueryFlight/commit/8940c857ee9506e06535433b22b26dbabb2d5bab) preserved both parents and matched the approved tree. Local develop synchronized with origin/develop. The [develop push](https://github.com/panda-510/QueryFlight/actions/runs/52152308060) passed backend, frontend and Compose browser checks including commerce source preservation. Existing Actions reported a Node.js runtime deprecation advisory.
- Reused the [focused QA record](../docs/RELEASE_QA.md#focused-corrections-after-pr-20) and five matching R01 source checkpoints. No additional owner database access. Credential checks found no matching fixture secrets or credential patterns in the 29 changed files. Day 19 remains pending.

## Final pre-Day 19 acceptance gate

- **Understand** — The owner froze feature scope and requested external-developer acceptance on 8940c85. Dedicated projects separated onboarding, disposable PostgreSQL and HTTP workloads. Existing release evidence and SHA-bound CI were reviewed before choosing fresh checks.
- **Plan** — Exercise the packaged boundaries from a new GitHub checkout, preserve the owner's environment and reuse valid expensive controls. Stop for any P0 or P1. Separate real receipts and cleanup from simulated failures and historical trials.
- **Build and verify** — Six independent QA assignments and the lead checked the installed product without changing its code. [The matrix](acceptance/MATRIX.md) records 62 fresh and 28 reused checks. Of those, 87 passed and three are partial. The [decision record](acceptance/README.md) includes installation timing, source digests, actual screenshots, documentation drift and evidence boundaries. [Manual owner guide](acceptance/OWNER.md).
- **Decision** — GO for Day 19 when authorized. No new product blocker identified. End comprehensive testing unless new evidence warrants it. Human sign-off, licensing and release remain separate. No push, merge, new product work or publication.

## Final security hardening · separate pre-release review

Owner brief and embedded report requested independent validation of eight security and fifteen integration findings before release. This is a retrospective summary. Six Codex assignments covered inbound controls, PostgreSQL, instrumentation, imports, runtime cleanup and independent acceptance. Exact model and effort not recorded. The team used local source and Git inspection, synthetic TestClient controls, real HTTP, PostgreSQL, Docker Compose, Chromium, command-line regression checks and dependency and secret scanning. See the [matrix and failures](final-hardening/README.md), [independent reproduction](final-hardening/HOST.md) and [performance records](final-hardening/PERFORMANCE.md). Baseline 8940c85. Final local results were 485 backend passes, 81 packaged browser passes with one duplicate skipped and one separate commerce pass. Remote check results belong to the exact PR head. No merge, publication, external approval or submission claimed.

## Day 19 · PR 22 merge and adoption preparation

Owner approval covered the documented limits, a history-preserving merge of PR 22 and resumption of the interrupted documentation work. Codex used Git, GitHub CLI, local shell and Docker inspection, offline Playwright Chromium, Mermaid, Markdown tooling, local Vision OCR, ReportLab, pypdf and Poppler. Model selector and reasoning setting were not independently recorded. No additional subagent review is claimed for this documentation pass.

- Verified feature HEAD 07b5568, seven successful checks, no new review threads and a clean hardening worktree. Merge 123c242 retained both parents and the same complete tree. Local develop fast-forwarded. [All three post-merge jobs passed](https://github.com/panda-510/QueryFlight/actions/runs/52776736440). External Codex review was requested but no approval was observed.
- Preserved b2da0c8 and 6b0188f as ancestors in d98b07c. Saved the interrupted draft at 02ed341 and reconciled it with develop in ddd8ef8. [Landing page](README.md) distinguishes the earlier 90 checks from the later 485 backend passes and 81 browser passes with one duplicate skip. No comprehensive local rerun.
- Verified seven Mermaid SVG renders and local Markdown previews at 1152 and 390 px, one broken regression anchor repaired, 24 shell blocks syntax checked. Both configuration generators produced mode 0600, refused overwrite and passed Compose configuration validation. CLI 0.1.0, qualified adapter import and offline gates (0 and 5) verified. Reviewed all five PDF page renders and pinned evidence links to existing snapshots.
- Local scan of tracked text and OCR of 123 application captures found no live secret or machine-specific home paths. Matches included synthetic fixtures, placeholders and third-party credits. No duplicate PNGs by hash. This does not establish employer rights or a legal clearance. Eighteen earlier audit volumes remain untouched.
- [Owner handoff](../docs/SUBMISSION.md) covers the four form fields. [Manual capture instructions](INTERACTIONS.md) identify original exchanges. Archive publication, licensing, public visibility, human acceptance and submission remain separate decisions. Check the documentation draft PR for its final-head CI results.

## Day 20 · private release rehearsal and submission presentation

- **Owner decision** — Merge documentation PR #23 subject to verification. Prepare a presentation and source release privately. Ship remains pending. No product change was authorized.
- **Verified revision** — [PR #23](https://github.com/panda-510/QueryFlight/pull/23) merged at `e85d281`. Its tree equals `9fdfa0f`. The approved head passed seven checks and [develop passed three](https://github.com/panda-510/QueryFlight/actions/runs/52785207495). No submitted GitHub review was observed. The source archive matched all 470 files. Fresh extraction, three-service startup, five HTTP checks, CLI readiness, static analysis, expected offline exits 0 and 5 and restart passed on macOS arm64 with local caches.
- **Capture** — A separate five-service Docker project supplied real Playwright recordings. [Film notes and timed scripts](flight-recorder/README.md) distinguish the current small trials from [PR #22 hardening](final-hardening/README.md) and the [earlier audit](acceptance/README.md). The sandbox was deleted through the UI. Two [source checkpoints](flight-recorder/source.txt) matched. Only disposable project resources were cleaned up.
- **Codex contribution** — Coordinated separate capture, PDF, static site and independent presentation review assignments. Retrieved [original thread excerpts](TRANSCRIPTS.txt) through the Codex thread reader. Desktop Codex window capture was unavailable. No mock chat screenshots, model settings or historical review claims were added. Playwright captured the app. Pillow and FFmpeg produced the silent films. ReportLab created the [14-page PDF](flight-recorder/QueryFlight.pdf).
- **Correction and verification** — The independent reviewer flagged a caption implying trace reuse. The corrected 4:09 demonstration explains that the budget uses fresh requests. It demonstrates the local gate. Actual CI is linked separately. Both films decoded and played in Chrome, including seeking. The eight stages passed keyboard, local image, anchor and overflow checks at 320, 390, 768 and 1440 pixels. On-device OCR and pattern checks found no confirmed credentials in the reviewed material. No human usability certification is claimed.
- **Distribution** — The 0:59 trailer, technical demo and standalone Flight Recorder remain private review assets outside Git. Ownership, license, version alignment, main promotion, visibility, publication and signed-out link verification remain open. No tag or submission is implied.

## Final private candidate · version 1.0.0

- Matched the QueryFlight parent thread to [recorded settings](CODEX_SETTINGS.md). A separate Codex check agreed on six intervals across 85 parent turns. Direct child metadata was checked separately. No private transcripts or session identifiers were added.
- Corrected the trailer and demo captions to separate the small paced fixture from the unpaced million-request control. The trailer now shows the same required budget failing at six calls and passing at two. Reused actual captures and prior measurements. No million-scale rerun or change to workload code.
- Aligned CLI, OpenAPI, dashboard and package versions. Earlier evidence remains tied to its recorded version. Ruff lint and formatting, frozen lock check, ESLint, type checking and the production build passed. The local focused run passed 14 tests and skipped 17 opt-in PostgreSQL cases. CI sets `RUN_POSTGRES_TESTS=1`.
- Checked the private static edition in Chrome at 320, 390, 768 and 1440 pixels. The edited 59-second trailer and 249-second demo decoded and played. The two revised PDF pages retain the original 14-page structure. No public shipping verification is claimed.
- The owner confirmed redistribution rights and approved Apache 2.0 for Aditya Panda’s original material. The project retains upstream notices. Public visibility, tagging and submission require separate decisions.

## Day 20 · Ship and Automate · public v1.0.0

The owner approved public visibility, release, Apache 2.0 and Git attribution disclosure. Competition submission remains manual. Codex used Git, GitHub CLI, independent review, Playwright and Docker Compose. No historical model setting was inferred for this turn.

The README-only initial main lacked a policy. [PR #25](https://github.com/panda-510/QueryFlight/pull/25) pinned the original identical fixture tree for that exact base and preserved the assertions. [PR #26](https://github.com/panda-510/QueryFlight/pull/26) promoted develop after seven checks. GitHub Codex review was requested without observed approval. [Main CI](https://github.com/panda-510/QueryFlight/actions/runs/53165936386) passed on `2fb045d399c707d0fa00a8241d37d26bd3529b22`. Backend 468 passed and 17 skipped. Compose sandbox 23 passed and three skipped. Chromium 81 passed and one skipped. Separate commerce acceptance passed. Suites overlap.

[Public download and installation results](../docs/SUBMISSION.md) cover the exact tagged archive. The [Flight Recorder](https://panda-510.github.io/QueryFlight/) preserves all eight stages. Historical benchmark measurements retain their original revisions. No million-scale rerun or human acceptance claim.

The initial Pages attempt did not serve the site. The [successful deployment](https://github.com/panda-510/QueryFlight/actions/runs/53166905001) served the reviewed files. Of 56 distinct Flight Recorder link destinations checked from signed-out Chromium, six GitHub pages initially returned 429. All six returned HTTP 200 in paced rechecks. Independent review reproduced the archive digest and identified stale publication wording in the films, roadmap and interaction checklist. The corrections preserve original quotations and the tagged snapshot.
