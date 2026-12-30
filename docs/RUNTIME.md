# Runtime instrumentation foundation

Historical Day 3 foundation: an opt-in, local SQLAlchemy/PostgreSQL instrumentation module. Existing Day 1/2 application routes and frontend remain unchanged. At that milestone there was no Request Explorer or trace retrieval API. Day 4 now mounts this demo in the dashboard process and reads a shared collector; see [REQUEST_EXPLORER.md](REQUEST_EXPLORER.md). Later milestones added [N+1 observations](RUNTIME_INTELLIGENCE.md) and separately authorized [estimated plans](EXECUTION_PLANS.md). Trace storage remains in memory.

## Independent host

Use a disposable, authorized development FastAPI process with a synchronous SQLAlchemy 2 PostgreSQL engine. Sync the [locked environment](../README.md#cli). In a separate test harness place the following in `trace_demo.py` at the checkout root and replace the host import with your application module. Run `PYTHONPATH="$PWD" backend/.venv/bin/python trace_demo.py` from the root. For a fully runnable host including an independent `app` package, follow [the verified reproduction](../evidence/final-hardening/HOST.md#reproduction). Keep database configuration in the host's verified private configuration. Use one worker and known side-effect-free test routes only.

```python
from fastapi.testclient import TestClient
from backend.app.instrumentation import Instrumentation, MemoryCollector, TraceMiddleware
from backend.app.runtime_analysis import analyze
from my_service import api, engine  # host FastAPI object and its existing engine

collector = MemoryCollector(capacity=100)
adapter = Instrumentation(collector, max_active=100, max_queries=100)
api.add_middleware(TraceMiddleware, instrumentation=adapter)
adapter.attach(engine)
try:
    with TestClient(api) as client:
        # Substitute two equivalent routes over a fixed synthetic dataset.
        lazy = client.get("/orders/lazy")
        eager = client.get("/orders/eager")
        lazy.raise_for_status()
        eager.raise_for_status()
        assert lazy.json() == eager.json()
        for trace in collector.snapshot():
            assert not trace.dropped_queries
            print(len(trace.queries), [f.rule_id for f in analyze(trace).findings])
finally:
    adapter.detach(engine)
```

Attach once before the first request. If the host creates or disposes the engine in lifespan, use the lifespan pattern below instead. Inspect each trace's ordered `queries` locally. Compare list-plus-child lookups with eager loading over the same records. QFR001 indicates a possible N+1 pattern. Check the calling code and result equality. The [independent run](../evidence/acceptance/c.md) used a shared collector with a trusted reader. A separately running dashboard cannot ingest these traces. Use [the built-in comparison](REQUEST_EXPLORER.md) for a ready-made UI example.

## Integration

For a standalone host whose package is named `app`, put the QueryFlight checkout **root** on PYTHONPATH in your development shell. Keep the host package first. Run in a compatible Python environment with the backend dependencies installed. This example verifies imports from the checkout after the CLI environment setup.

```sh
PYTHONPATH="$PWD" backend/.venv/bin/python -c 'from backend.app.instrumentation import Instrumentation, MemoryCollector, TraceMiddleware; from backend.app.runtime_analysis import analyze'
```

Use one import namespace consistently throughout the host. Do not mix `app.instrumentation` with `backend.app.instrumentation`. Use the following pattern with your existing synchronous PostgreSQL engine in a trusted FastAPI process. Integrate attachment and detachment into your existing lifespan, then exercise known test routes. Inspect `[(len(t.queries), [f.rule_id for f in analyze(t).findings]) for t in collector.snapshot()]` in the same process after importing `analyze` as above. Inspect dropped counts before comparing totals. A separate dashboard cannot ingest these traces. Each worker has independent memory and limits. Use one worker for complete local comparisons.

```python
from contextlib import asynccontextmanager
from fastapi import FastAPI
from backend.app.instrumentation import Instrumentation, MemoryCollector, TraceMiddleware

collector = MemoryCollector(capacity=100)
tracing = Instrumentation(collector, max_active=100, max_queries=100)

@asynccontextmanager
async def lifespan(app):
    # engine is your existing local PostgreSQL SQLAlchemy engine.
    tracing.attach(engine)
    try:
        yield
    finally:
        tracing.detach(engine)  # after active requests drain, before engine disposal

app = FastAPI(lifespan=lifespan)
app.add_middleware(TraceMiddleware, instrumentation=tracing)
# Read collector.snapshot() only from trusted local application/debugging code.
```

This is an in-repository module, not a separately published SDK package. Attach at startup before connections are checked out. Repeated attachment by the same instance is a no-op. A different owner for the same engine is rejected explicitly. Attachment rolls back partially installed listeners on failure. Removal is idempotent and must happen after requests drain, never from inside an event callback. `tracing.enabled = False` disables new request/SQL capture; detach removes the engine listeners. Use only one tracing middleware per application; avoid registering instrumentation on both an engine and execution-options proxies sharing its dispatcher.

## HTTP lifecycle and context

Pure ASGI middleware creates a UUID trace ID, UTC start time and monotonic start clock. It records only the method, registered route template, observed response status and duration. Unknown routes use `[unmatched]`, not the raw URL. Query strings, bodies, cookies, headers, exception text and response data are not collected. Unsupported method names are reduced to `OTHER`; route templates are capped at 256 characters.

A ContextVar carries a shared, lock-protected request state. FastAPI/AnyIO sync worker threads copy the context; asyncio child tasks inherit it. Independent requests get separate states, including when the collector is full (a skipped request clears inherited context). The token is reset in `finally`, including cancellation and send failures.

A trace closes after the final response body is successfully sent, or on an exception/incomplete response. Closing marks the shared state inactive, freezes a snapshot and clears mutable query references. Starlette background tasks and inherited child tasks cannot append SQL to the completed request. SQL still in flight at closure is counted as dropped; its later completion is ignored. Work intentionally spawned before response completion may be attributed while the request is active. Raw threads/processes and custom executors without context propagation are not automatically associated. Out-of-request SQL is deliberately ignored, with no orphan buffer.

Duration covers request entry through final response body, including normalization and collector overhead. Background work, response trailers and post-response exceptions are outside that duration. A post-response background exception still propagates to the host but does not rewrite the completed HTTP trace. `outcome=failed` means an interrupted/incomplete response or observed status ≥500; a completed 4xx response is `completed`. Unhandled exceptions caught by an outer FastAPI ServerErrorMiddleware may have `status_code=null`: the inner instrumentation did not observe the generated 500 response. No status is fabricated.

## SQL lifecycle and sanitization

Engine-scoped `before_cursor_execute`, `after_cursor_execute` and `handle_error` listeners reserve a per-request execution order, record monotonic cursor timing, and emit a success/failure event. Error handling returns normally so SQLAlchemy preserves its original database exception. Timing covers cursor execution through the corresponding event, not result fetching, ORM hydration, connection acquisition, transaction commit/rollback or server-only execution time. Executemany is one cursor event, not one event per row. Pool pre-ping and direct DBAPI calls outside these events are not captured. Compilation and connection failures without a cursor execution context may produce a failed HTTP trace without a SQL event.

No parameter object, raw statement, exception message, cursor, connection, result or stack frame is retained by the collector. SQL up to 4,096 characters is tokenized and literal/quoted-identifier spans are replaced before the existing bounded PostgreSQL parser runs. Comments/hints are discarded from token gaps. This prevents parser transformations such as JSON paths or date units from preserving source literal values in non-Literal AST nodes. Existing Day 2 fingerprinting replaces ordinary literal values; the runtime sanitizer additionally removes parameter names, quoted identifiers and specialized string literals. Comments are removed by SQL generation. Unsupported utilities such as SHOW, parsing/normalization failures or oversize output omit statement/fingerprint fields instead of falling back to raw SQL. A bounded 128-entry LRU stores SHA-256 input keys and sanitized outputs only; no raw SQL cache. Do not treat hashes as cryptographic anonymization of low-entropy inputs.

For statements containing quoted identifiers, `qf-runtime-v3-local/` uses a keyed per-process digest over the sanitized fingerprint and ordered quoted names. Displayed names stay redacted. Never compare those fingerprints across restarts. Unquoted runtime fingerprint namespace: `qf-runtime-v2/` followed by the Day 2 version. The existing fingerprint function supplies the digest and canonical representation after runtime sanitization. Runtime and static fingerprints must not be compared indiscriminately: runtime parameter/quoted-identifier handling is intentionally stricter. Unquoted schema/table/function identifiers remain visible. Route templates and code filenames are also application metadata; they must not embed secrets. This is conservative literal/parameter handling, not a guarantee of anonymizing arbitrary confidential SQL. SQLAlchemy/host logs are outside this collector; configure `echo=False`, consider `hide_parameters=True`, and avoid logging database exceptions with sensitive statement text.

Optional `Instrumentation(..., source_root=Path('/path/to/your/app'))` inspects at most 32 frames for a caller below that root. Symlinks resolve before root containment checks. Common virtual environment and installed package directories are skipped. Choose a narrow source root excluding vendored dependencies. Captured source is a bounded relative filename, function and line number. It is off by default to avoid stack inspection on the request path. Frames/locals/absolute paths are never retained. Async driver/greenlet stacks or deeper calls may have no reliable application frame, yielding `source=null` rather than an invented location.

## Contracts and bounds

- `RequestStart`: trace ID, method, UTC start time.
- `SQLTrace`: trace ID, execution order, duration in milliseconds, success, optional sanitized statement/fingerprint/version and source location.
- `RequestTrace`: start fields plus route, observed status, duration, outcome, immutable SQL event tuple and dropped query count.
- `Collector` protocol: `request_started`, `sql_executed`, `request_completed`. Callbacks receive frozen Pydantic models. The built-in collector retains only completed traces in a locked FIFO deque; snapshots are immutable tuples.

Defaults: at most 100 active traces, 100 SQL events per request and 100 retained completed traces. Each limit is configurable from 1 to 1,000; tune them together because retained memory grows with capacity × query count × statement size. Active overflow skips instrumentation without blocking the request; SQL overflow is counted in `dropped_queries`; oldest completed traces are evicted. No queue, exporter, database history or extra service is introduced. These bounds do not constrain host application requests, DB query duration or custom collector memory.

Collector and normalization exceptions fail open without logging sensitive error data. Collector-triggered SQL is excluded using a notification guard to prevent recursive tracing. Custom callbacks must be fast/nonblocking and manage their own storage bounds; a blocking callback cannot be made harmless by exception handling. Process termination, memory exhaustion and deliberately raised BaseException subclasses are not recoverable guarantees. Explicit invalid startup configuration remains an error rather than silently reporting instrumentation as enabled.

## Supported configurations and local demo

Verified: SQLAlchemy 2 with PostgreSQL 17 and psycopg, sync Engine operations in FastAPI sync routes, and AsyncEngine operations through its `sync_engine` event target in concurrent async routes. SQLAlchemy ORM sessions use the same instrumented engine, but no universal ORM/driver compatibility is claimed. No SQLite target instrumentation, raw DBAPI adapter, gevent, cross-process context propagation or other async driver certification is included. These events follow the [SQLAlchemy event API](https://docs.sqlalchemy.org/en/20/core/events.html) and [async event registration guidance](https://docs.sqlalchemy.org/en/20/orm/extensions/asyncio.html#using-events-with-the-asyncio-extension).

With the existing local synthetic database running, from `backend/`:

```sh
uv run --frozen uvicorn app.instrumentation.demo:create_app --factory --host 127.0.0.1 --port 8002
```

The separate demo reads only fixed SQL: `/healthy` executes one parameterized SELECT, `/multiple` executes three, `/failure` executes controlled `SELECT 1 / 0` and returns sanitized HTTP 503. It never modifies data or accepts caller SQL/database URLs. No trace-export endpoint is exposed. Tests inspect `app.state.collector.snapshot()` to prove association and failure handling. Existing Compose ports remain loopback-only; this command must also remain on loopback. Do not connect to production or expose this demo publicly.

## Tests and overhead experiment

```sh
docker compose --profile test run --build --rm test
# Read-only experiment; requires the exact disposable queryflight_test database:
docker compose --profile test run --rm test uv run --frozen python -m scripts.benchmark_instrumentation
```

The experiment uses five alternating baseline/instrumented rounds, 20 warmup requests per mode per round, 100 measured requests per mode per round, concurrency one and one parameterized SELECT per request. Baseline has neither tracing middleware nor attached listeners. Both modes use the same engine/pool and in-process HTTP client with real PostgreSQL. Results include p50/p95, sample counts, per-round values and errors. Warm normalization cache and disabled source inspection are explicit limitations; no CI timing threshold or universal overhead promise is established. Actual measurements and test output are in `evidence/day-03-*`.
