# Request Explorer

Request Explorer is a read-only view of actual completed HTTP traces and their recorded SQL cursor events. It reuses Day 3 instrumentation and the Day 2 Analyzer. Detail views include [runtime findings](RUNTIME_INTELLIGENCE.md) for possible N+1, repeated fingerprints and slow SQL. Choose Compare lazy and eager loading for a measured comparison. Trace retrieval executes no workload SQL.

## Guided local demonstration

Start the environment using the existing README setup (`docker compose up --build --wait --wait-timeout 180`). Open the dashboard, choose **Explore demo**, then **Generate demo traffic**. The browser performs exactly three sequential predefined local GET requests: healthy, multiple queries and intentional failure. The action disables itself while running, has a 15-second timeout per request, stops on an unexpected response and reports partial failures. It accepts no user-supplied URL or SQL. It is a bounded demonstration, not a workload runner or rate-limit system.

Select a request to inspect HTTP duration, recorded query count, cumulative SQL duration, completion and ordered SQL events. Expand a query to inspect/copy its sanitized representation, fingerprint and available source location. **Open in SQL Analyzer** transfers only sanitized SQL in browser navigation state; analysis remains user-triggered and parser-only. Unsupported sanitized placeholders may produce a clear parser error; original values are never reconstructed. No extra terminal interaction is needed after startup.

The deliberate `/failure` endpoint returns HTTP 503 and captures a failed SQL cursor operation. This is expected demonstration behavior. The overview's original synthetic shop request is unchanged; only the separate runtime-demo target is instrumented for this slice.

## Architecture and process boundary

`app.main.create_app` creates one `MemoryCollector` and passes it into the existing Day 3 demo factory. The demo is mounted at `/api/runtime-demo` in the same ASGI process. The main lifespan explicitly enters/exits the mounted app's lifespan because mounting alone does not start it. The demo owns its PostgreSQL engine and removable listeners. The Explorer router reads the same collector; the main dashboard, trace retrieval, health, static analysis and assets remain outside tracing, preventing recursive pollution.

Flow: browser → fixed `/api/runtime-demo/{healthy,multiple,failure}` → Day 3 middleware → PostgreSQL/SQLAlchemy cursor events → immutable completed trace → shared bounded collector → `/api/traces` → React Request Explorer. Demo route templates are reported relative to the mounted app, for example `/multiple`.

The standalone Day 3 app on another port/process still works, but its in-memory collector is separate and **does not feed this dashboard**. Multiple Uvicorn workers also have independent stores. Run the provided single-process Compose configuration for the supported journey. There is no ingestion/export transport, cross-process collector, persistence, distributed tracing or new SDK abstraction. Future SDK/CLI integration can reuse the existing immutable contracts and collector protocol when an actual transport is implemented.

## Read-only API

| Endpoint | Result |
|---|---|
| `GET /api/traces` | Bounded summaries, filtered match count, retained global statistics and configured limits |
| `GET /api/traces/{trace_id}` | One retained summary plus ordered SQL events; accepts compact or hyphenated UUIDs |

List query parameters:

- `limit`: optional integer 1–100, additionally capped by `TRACE_PAGE_LIMIT`; defaults to the smaller of 25 and the configured cap.
- `offset`: integer 0–1000, default 0. Beyond the matching set returns an empty page.
- `endpoint`: case-insensitive substring of normalized route, at most 256 characters; never searches raw paths/query strings.
- `method`: exact GET, POST, PUT, PATCH, DELETE, HEAD, OPTIONS, CONNECT, TRACE or OTHER.
- `status`: exact HTTP code 100–599 or `unknown` for an unobserved status.

Invalid parameters return 422. Missing/evicted/restarted trace IDs return 404 with a safe explanation. An invalid UUID returns 422. No write/clear/export endpoint exists.

Each request copies an immutable tuple of trace references while holding the collector lock briefly. Filtering, sorting, sums and serialization occur after releasing the lock. Results sort by start time descending, then trace ID descending to resolve ties. Ordering is deterministic for a given snapshot; offset pages are independent snapshots and can shift when new requests arrive or old ones are evicted. Manual refresh resets the page offset. This is not a persistent paging session.

Summaries contain no SQL bodies. `total` counts matching retained traces; `retained_count`, `successful_count` and `failed_count` describe the entire retained snapshot, not the filtered page or application lifetime. Successful means completed HTTP 2xx/3xx. All others count as failed in this summary, including completed 4xx responses. The underlying Day 3 `outcome` remains unchanged: a completed 4xx may still have `outcome=completed`; missing status remains null.

Detail includes sanitized statement/fingerprint/version, cursor duration, success and optional root-relative source per event. Source inspection remains disabled in the provided demo, so unavailable source is stated explicitly. Unknown SQL stays absent; raw SQL is never a fallback.

## Bounds and timing semantics

Configure in `.env`; Compose passes these server-only settings through. Restart to apply:

| Setting | Default | Valid range |
|---|---|---|
| `TRACE_CAPACITY` | 100 retained completed requests | 1–1000 |
| `TRACE_PAGE_LIMIT` | 25 summaries per response | 1–100 |
| `TRACE_QUERY_LIMIT` | 100 events per captured request | 1–100 |

The existing runtime allows at most 100 active traces here, SQL representations at most 4096 characters, bounded route/source metadata and a 128-entry normalization cache. Detail cannot exceed one captured trace (at most 100 SQL events); listing never includes query bodies. Memory grows with capacity × query limit × statement size; increasing all limits is costly even though bounded. Retention is FIFO by completion; listing is ordered by request start. Data disappears on restart and oldest completions are evicted at capacity. The API does not expose mutable collector state.

HTTP duration includes middleware entry through the final response body and tracing overhead. SQL duration is cursor execution only, excluding connection acquisition, result fetching and ORM processing. Cumulative SQL duration is a sum of recorded events; concurrent operations can overlap, so it is not exclusive database wall-clock time and may exceed HTTP duration. Dropped-event counts identify partial capture; query counts/sums describe only recorded events. The visualization compares ordered query durations, **not a waterfall**: relative execution timestamps are unavailable. No execution offsets or performance improvements are invented.

## Privacy and UI behavior

Day 3 redaction remains unchanged: no parameters, headers, cookies, response bodies, raw dynamic paths, URL query values, exception text or absolute source paths are collected. Normalized routes and `[unmatched]` are used. Unquoted SQL identifiers and route templates can still reveal application metadata; this is not universal anonymization. Use synthetic local targets. Host/database logging is outside collector redaction.

React text rendering and the read-only CodeMirror viewer treat SQL/metadata as untrusted text. SQL is displayed without another rewriting/formatting pass. Long statements scroll/wrap inside expandable inspection; only opened queries mount syntax editors. Copy reports success or clipboard failure. Analyzer handoff never restores literals, automatically runs SQL or equates static findings with measured performance.

List/detail loads use timeouts and cancellation; obsolete responses cannot overwrite a new selection. Search/filter submission, pagination and manual refresh avoid polling. Loading, empty, no matches, API failure and evicted detail states are explicit. Both themes share tokens and keyboard focus styling.

## Key files and verification

- `backend/app/explorer.py`: typed projections, retrieval, filtering, statistics and bounds.
- `backend/app/main.py`, `instrumentation/demo.py`: shared collector and mounted demo lifecycle.
- `frontend/src/pages/explorer.tsx`, `lib/traces-api.ts`: typed client, request list/details, fixed demo action and query inspector.
- `frontend/src/pages/analyzer.tsx`: sanitized handoff to the existing static analysis flow.
- `backend/tests/test_explorer.py`, `test_instrumentation_postgres.py`: retrieval, privacy, bounds, concurrency, actual PostgreSQL failure/truncation and nonrecursive integration.
- `frontend/tests/explorer.spec.ts`: real captured journey plus explicitly intercepted UI-state fixtures; `foundation.spec.ts` now expects the implemented Explorer instead of the old placeholder.

Actual verification results, screenshots and review findings are recorded in `evidence/LOG.md`. This local application has no authentication or public-hosting controls. No automatic refresh, persistence, advanced integration or Day 5 implementation is included.

## Day 5 extension

Selected detail responses now include bounded `analysis`; list summaries remain unchanged. Runtime Findings and Query groups link to the original ordered events and existing Analyzer action. The additional guided comparison uses real lazy/eager relationship loading and a healthy control, exact trace IDs and actual query counts. See [runtime intelligence](RUNTIME_INTELLIGENCE.md) for contracts, thresholds and limitations. Earlier Day 4 descriptions are the historical baseline.
