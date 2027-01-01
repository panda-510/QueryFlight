# Day 17 HTTP completion review

[PR #18](https://github.com/panda-510/QueryFlight/pull/18) · [Original scale evidence](README.md) · [Reproduction](../../docs/TESTING.md#http-method-and-configuration-verification)

## Audit and independent execution

At cf99ab3 the engine, importer, CLI and form already supported the seven methods, three write formats, authentication, parameters, explicit confirmation and private input handling. Existing HTTP fixture tests exercised the methods but did not establish PostgreSQL effects. One real call required manual configuration. Per-attempt generation was absent. This follow-up adds a single-request preset and deterministic body sequence. No new endpoint version or method selector was needed.

The [CRUD test](../../backend/tests/test_crud_http.py) uses a standalone HTTP receiver, a loopback QueryFlight management server and real CLI subprocesses. The receiver owns a connection-local temporary table in the disposable queryflight_test PostgreSQL database. SQL assertions inspect the resulting records. Closing the connection removes the table. No public API, production database or persistent application table participates.

| Verified method | Actual result and independent check |
|---|---|
| POST | OpenAPI 3 operation with runtime JSON strings and bearer auth. One warm-up and four measured 201 responses. PostgreSQL held five distinct IDs and matching labels numbered 1 through 5. |
| GET | Incorrect bearer returned 401 and counted as a failure. Correct bearer retrieved row 1 with 200 and the serialized row's byte count. |
| HEAD | Receiver looked up the same record and sent metadata without a body. HTTP 200 and zero bytes observed. |
| OPTIONS | Receiver advertised the supported methods in Allow. HTTP 204 and zero bytes observed. QueryFlight does not retain the response header. |
| PUT | Basic auth and text/plain returned 200. PostgreSQL confirmed both label and tag replaced. |
| PATCH | Postman v2.1 operation with a header API key and URL-encoded form returned 200. The tag changed to a decoded value and the replacement label remained intact. |
| DELETE | Query API key returned 204. Only IDs 2 through 5 remained. |

Every accepted call required the expected custom header and decoded query parameter. Item routes used the path parameter. The importer parsed the source documents and supplied method, base, path, content type and body template. The harness provided reviewed runtime values and expected statuses. The packaged UI also exercises Postman import and handoff.

Each CLI write without confirmation exited 2 and added zero receiver calls. [Backend tests](../../backend/tests/test_http_benchmark.py) also reject unconfirmed API starts, invalid placeholders and sequence use in headers and query parameters. Generated credentials are passed by environment reference. Tests check CLI output, reports and logs for private markers. [Workspace checks](../../frontend/tests/workspace.spec.ts) inspect browser storage including decrypted local records. The [live single-request check](../../frontend/tests/api-benchmark.spec.ts) confirms one measured success, zero warm-ups, keyboard preview, blocked start before approval, sanitized export and blank secret and body after reload.

## Concurrent timeout investigation

Original reports remain unchanged. Two further 100,000-attempt runs used the same local receiver, ten workers, no pacing, no retries and five-second request timeout with the original shared transport. Temporary HTTPX trace callbacks recorded only stage names and then cancellation function names. No request values were captured.

- [First diagnostic](diagnostic/events/http-100000.json) recorded 22 timeouts before the first [HTTP transport event](diagnostic/events/stages.json). [Receiver and resources](diagnostic/events/resources-100000.json).
- [Second diagnostic](diagnostic/locks/http-100000.json) recorded 19 timeouts. All 19 [cancellation stacks](diagnostic/locks/stages.json) showed lock acquisition before transport events. The [receiver](diagnostic/locks/resources-100000.json) counted 99,981 calls.

The reproduced issue materially affected concurrent measurements. Workers could spend the entire request timeout contending for a connection inside the shared HTTP/1.1 transport. The evidence locates these diagnostic failures on the client. No trace exists to assign a cause to each original timeout. Counting timeouts as failures was correct.

The correction reserves one reusable transport with a one-connection limit per worker, sharing a verifying TLS context. The same worker transports span both phases and close on exit. The total connection bound, pin, global pacing, timeout, confirmation and no-retry policy remain intact. A regression test checks per-worker ownership, TLS hostname verification, reuse across phases, dispatch totals and closure.

### Corrected ten-worker control

[Raw report](worker-local/http-1000000.json) · [Independent receipt and resource record](worker-local/resources-1000000.json) · [Desktop](single-1440.png) · [Mobile](single-390.png)

Repeated the original million-attempt workload with ten workers, a five-second request timeout, no warm-up, no pacing, no retries and a 3,600-second deadline. The verifier passed its strict receipt assertion. All 1,000,000 calls received HTTP 200 in 269.048 measured seconds. Throughput and goodput were both 3,716.808/s. Zero failures. Approximate p50, p90, p95 and p99 were 2.454, 2.933, 3.794 and 6.738 ms. CLI baseline creation and validation passed.

Peak client RSS was 80.02 MiB, process CPU 89.34% of one logical core, maximum sampled snapshot 40,838 bytes and maximum poll time 9.121 ms. The receiver opened ten connections with peak ten and zero live after shutdown. Zero workers remained and the lifecycle permit was released. These are loopback observations with a two-byte response. Shared development activity and transport changes prevent treating the timing difference as a production speedup. Day 18 should check repeatability across platforms and slower services.

The corrected packaged service also passed [200 delayed calls at peak 50](worker-local/control-200.json), [20 rejections with Retry-After and zero goodput](worker-local/control-429.json), [ten 503 responses](worker-local/control-503.json) and [ten deliberate timeouts](worker-local/control-timeout.json).
