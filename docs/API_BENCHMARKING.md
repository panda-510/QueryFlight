# API-only benchmarking

Use QueryFlight on a trusted local machine with one service process. An HTTP target can run any framework. No SQL attribution or application code change is involved. The target chooses its own database. For isolation, run a separate test instance against its own disposable database. QueryFlight never changes that application's configuration or supplies sandbox credentials. Database-only experiments still use the verified PostgreSQL sandbox. Full instrumentation is a separate integration.

Use [API Collections](API_IMPORT.md) to authorize your test server and import endpoints without editing the environment.

## Try the independent fixture

Complete the [local setup](../README.md) with private local environment values. From the repository root run the following on an unused Compose project and local ports.

```sh
export COMPOSE_PROJECT_NAME=qf-api-demo
export QF_API_TARGETS=http://api-fixture:9090=fixture
docker compose --profile api-demo up --build --wait
```

Open [API Benchmark](http://127.0.0.1:8000/benchmarks). Choose GET and enter `http://api-fixture:9090/ok`. Enter a non-secret stable endpoint ID and a display name. Use JSON objects of strings for path, query and custom header fields. For a delayed response try `{"ms":"50"}` in the query editor. Validate and preview, then start. Observe live counts, latency, rates and intervals. Export JSON before another job starts. The form clears private inputs on start. Keep this page open to follow a job. A separate [CLI](CLI.md) can retrieve results or cancel by ID.

The synthetic Python HTTP/1.1 service runs in its own unprivileged container with no published port, database or QueryFlight imports. It has 0.5 CPU and 128 MiB. GET /bad returns 400, /error returns 503 and /ok accepts a delay of up to 2,000 ms. /stats reports cumulative handler counts and peak concurrency, excluding health probes. /items/7 checks authentication, headers, parameters and body. Use the tests as synthetic examples only.

## Register your application

QF_API_TARGETS is an operator-only comma-separated list of exact origin=IPv4 pairs. With an empty list, only individually authorized browser registrations are eligible. Use the same explicit port spelling in the registration and URL. Restart or recreate the app after editing the environment. No wildcard registrations. Register a **dedicated test origin** only. Registration authorizes all its routes and supported methods. Avoid privileged services, gateways with administrative routes, production and endpoints that proxy other requests.

- For a native QueryFlight process and native test server, use `http://127.0.0.1:9000=127.0.0.1`.
- Inside Compose, localhost is the QueryFlight container. On Docker Desktop resolve host.docker.internal from that container and register the actual IPv4 address for the desired port. For example, use `docker compose exec app python -c "import socket; print(socket.gethostbyname('host.docker.internal'))"`. Check that the application is reachable without publishing it to an untrusted network.
- For another Docker service on an authorized shared network, register its exact service name, port and verified container IPv4. Recheck after recreation. The special fixture registration above only works for that exact demo origin and a private address. Use it only on the trusted demo network.
- For an authorized development or test server use HTTPS and pin the expected address. For example, `https://dev.example.test=10.20.30.40` requires that DNS result and a trusted certificate for dev.example.test. HTTPS verification remains enabled. Never send real credentials over cleartext HTTP.

Use canonical lowercase HTTP(S) hosts. QueryFlight accepts 1–64 distinct IPv4 answers. It rejects the whole set if any address fails policy. Multi-address targets must also pass browser setup restrictions, including protected ports, loopback and internal Compose services. An explicit operator pin must be in the set. The special demo fixture shortcut still requires one private address.

Browser inspection proposes the numerically lowest address. Confirm it only if it belongs to your authorized test service. The server compares the unordered set at registration and again for imports and benchmark validation. If it changes, revoke and inspect again. All trials require matching preview and start sets, including operator registrations. DNS ordering and duplicates do not affect the choice. Connections during warm-up and measurement use the same IP with no DNS failover. For comparisons across trials, record the confirmed pin and deployment privately. One IP can still front multiple backends.

The backend checks registration before DNS, validates the resolved address at preview and start, rejects changed destinations and sends traffic directly to the pinned IP with the original Host and TLS server name. Link-local, multicast, reserved, metadata and unsupported address ranges are blocked. No proxy environment, redirects, cookie jar or automatic retries. URL credentials, embedded queries, fragments and routing/framing headers are rejected. TLS trust uses the HTTP client defaults. HTTPS interoperability with a separately provisioned server was not part of the local HTTP checkpoint.

The management API accepts loopback Host names, checks Origin and browser fetch metadata, and requires X-QueryFlight set to 1 on POST. No cross-origin access is enabled. These controls do not authenticate other local processes. Keep the loopback port private. Use trusted configurations and review every request. Even GET can have side effects. POST, PUT, PATCH and DELETE always require confirmation. A workload totaling 1,000 or more requests including warm-ups also requires confirmation for every method. Pass --confirm in the CLI. A [saved origin](SECURITY.md) never supplies this confirmation. Stopping a benchmark cannot undo committed effects.

## Request and result contracts

GET /api/benchmarks/capabilities exposes limits and methods. POST /api/benchmarks/preview validates an endpoint and workload without issuing an HTTP probe. Only one preview is held, for up to 120 seconds. POST /api/benchmarks/{id}/start with a JSON object containing confirm consumes it. GET /api/benchmarks/{id} reports progress and results. POST /api/benchmarks/{id}/cancel stops workers. GET /api/benchmarks/{id}/export downloads the current snapshot. Only the latest job is retained in memory. There is no resume after restart.

The qf-endpoint-1 shape accepts GET, HEAD, OPTIONS, POST, PUT, PATCH and DELETE. Supply id, name, method, URL, path placeholders, query, headers, auth, optional UTF-8 body string, content_type, timeout and expected statuses. POST, PUT, PATCH and DELETE accept JSON, plain text or URL-encoded form bodies. Use bearer, basic, header or query authentication. Supply credentials at runtime. Query keys may be logged at the target. Header authentication is preferable. Do not put sensitive data in public IDs, registered origins or screenshots. Private inputs are held transiently in process memory. The service does not persist request or response bodies or include private request data in benchmark exports.

The qf-http-1 result includes the public endpoint ID, method, environment label, load settings, success criteria, runtime versions, warm-up and measured counters, errors, status distribution, intervals and terminal state. Re-enter the URL and private inputs separately. Use a new ID when changing workload semantics. IDs alone cannot establish comparability. The regression engine checks compatible settings and environments before comparing results and rejects incomplete runs. [API Collections](API_IMPORT.md) maps operations into separate qf-endpoint-1 objects and resolve secrets only on explicit selection. No script execution or automatic endpoint execution.

## Limits and measurement

| Control | Policy |
|---|---|
| Work | Default 100 requests, concurrency 5, no warm-up. Maximum 10,000 measured plus 100 warm-ups and 50 workers |
| Time | Per request 0.05–30 s, default 5. Overall 0.1–300 s, default 60. Optional global cap 0.1–500 starts/s |
| Input | Management JSON 64 KiB, body 16 KiB, URL 2,048 characters, encoded target 8 KiB, up to 32 entries per map and a 7,900-byte header allowance before transport framing |
| Response | Accept up to 8 KiB headers and 1 MiB raw body. Stream without decompression, reject unsupported encodings and oversized or incomplete responses. Observed bytes can include the final chunk crossing the limit |
| Isolation | One job shares the mutation permit with sandbox generation, simulation, deletion and index trials. No queue or distributed workers |

A fixed asynchronous worker pool issues closed-loop requests. Each worker waits for completion before taking another request. Concurrency is a ceiling on outstanding operations, not simulated user count. A shared monotonic rate gate spaces starts. Warm-ups and measured requests use the same pool and separate counters. No host cache flush or forced connection reset.

Latency starts after rate admission and includes pool wait, connection and TLS establishment when needed, transfer and bounded consumption. All finished attempts including timeouts, network failures and unexpected statuses contribute. Cancelled and never-started work is excluded. Nearest rank takes sorted sample number ceil(p × n / 100), counting from one. Empty samples give null. Fewer than 100 samples warrant particular caution for p95 and p99. Raw times stay in bounded memory. The export contains summaries only.

Completed equals successful plus failed. Started equals completed plus cancelled plus in flight. Scheduled equals started plus never started. A received HTTP status is counted even if later body handling fails. Error rate is failures divided by completions. Measured throughput is completions divided by actual measured seconds, including pacing. One-second windows record completions, successes and failures per actual window duration, peak in flight and latency by completion time. The last window may be partial. An empty interval has no latency. Overall elapsed includes pool setup, warm-up and cleanup. Operator cancellation stops admissions, interrupts workers and closes the pool. A deadline marks the job failed. Completed HTTP failures remain measurements, not a performance gate.

## Measured checkpoint

[Recorded JSON](../evidence/day-12-http.json) contains the target counters and actual interval data. GET /ok returned two bytes without artificial delay. Python 3.12.16, HTTPX 0.29.0, no warm-up or rate cap. Both trials received only HTTP 200 with zero errors and timeouts.

| Requests / observed peak | Measured seconds | Requests/s | Mean ms | p50 ms | p90 ms | p95 ms | p99 ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| 100 / 1 | 4.407 | 22.69 | 44.02 | 44.42 | 45.75 | 47.02 | 48.11 |
| 1,000 / 10 | 4.496 | 222.44 | 44.57 | 44.34 | 48.38 | 50.25 | 53.76 |

The independent fixture's started and completed counts each increased by exactly 100 then 1,000. Target peak is cumulative. These observations include the fixture's HTTP stack and Docker networking and do not establish production capacity.
