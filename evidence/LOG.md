# Evidence log
For each session record: date; lifecycle stage; model/effort (or unknown); capability used; prompt or sanitized excerpt; actual output; tests and results; commit/PR/CI link; human decision; limitations.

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
