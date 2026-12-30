# Connect a development application

For a complete rehearsal without external accounts use the [private Compose fixture](TESTING.md#prepare-the-demo-stack) and [walkthrough](../evidence/acceptance/OWNER.md). For your own non-production application follow the steps below.

Use one management process. Direct API clients must follow [the inbound policy](SECURITY.md#inbound-management-contract). Keep credentials out of shell history. The browser and CLI send the required local action header.

## Inspect your PostgreSQL database

1. Prepare a [dedicated reader](DATABASE_INTEGRATION.md#restricted-login-example) with schema usage and table SELECT privileges. From Overview choose **Connect database**, then enter the connection name, host, port, database, credentials, schemas and timeout.
2. Use verified TLS with a matching hostname. Supply the public CA certificate if needed. Inspect and confirm the resolved IP, choose **Test and save**, then **Connect**. Re-enter credentials on replacement or restart. Disconnect closes the pool. Remove the profile to release its saved credentials.
3. Select the external context in SQL Analyzer. Review [schema findings](DATABASE_INTEGRATION.md) and optionally authorize [estimated plans](EXECUTION_PLANS.md). Estimated costs are planner units. They do not measure elapsed time.
4. In [Performance Lab](DATABASE_SANDBOX.md), select supported tables and their parents. Review omitted defaults in the compatibility preview and create an empty sandbox. Owned serials use fresh local identities. [Generate synthetic data](SYNTHETIC_DATA.md) using explicit row counts and a seed.
5. Compare the same SELECT before and after a temporary [index](INDEX_EXPERIMENTS.md). Check execution samples, plans, build cost and rollback. [Scale Lab](SCALABILITY_SIMULATION.md) compares dataset sizes. Delete the sandbox when finished.

## Benchmark an API

1. Run a dedicated test instance with isolated data, payments, mail and webhooks. Open **Import APIs**, enter its exact HTTP(S) origin, inspect the address and confirm. The grant covers all supported routes and methods on that origin. Revoke it when finished.
2. Preview a direct Swagger/OpenAPI document or upload JSON, YAML or a Postman collection. Review unsupported operations, select endpoints, set a base URL and assign a public workload ID. [Supported subsets and examples](API_IMPORT.md) cover Swagger 2.0, OpenAPI 3.0/3.1 and Postman v2 collections.
3. Alternatively, choose **Benchmark endpoint** and enter the method and URL manually. Supply runtime variables, headers, expected statuses and any body. Choose no auth, Basic, bearer or an API key. Prefer verified HTTPS and header-based keys. Obtain tokens separately.
4. Choose a preset or set requests, concurrency, rate, warm-ups and timeouts. Validate the preview. Confirm writes and any workload totaling at least 1,000 calls explicitly. Start one endpoint at a time and export the result. Cancellation cannot undo completed writes.
5. Read p95 and p99 alongside failures and sample count. With 50 requests, nearest-rank p99 is the slowest observation. A small local run cannot establish production reliability.

The [HTTP benchmark](API_BENCHMARKING.md#choosing-a-workload) accepts up to **1,000,000 total requests including warm-ups** with up to 50 workers. Use **Single request** for a first live call. Only increase the workload on a service approved for that volume. Check goodput alongside total throughput. HTTP 429 responses count as failures even when they arrive quickly. Large trials use approximate percentiles. A single worker completed 1,000,000 loopback calls in 378.355 seconds with all receipts independently counted. Two early concurrent trials included timeouts. After isolating worker connections, ten workers completed all 1,000,000 calls in 269.048 measured seconds at the original five-second timeout. These results apply only to the local two-byte fixture. See the [controlled loopback measurements and resource limits](../evidence/day-17/README.md).

GET, HEAD, OPTIONS, POST, PUT, PATCH and DELETE work through the dashboard and CLI workload files. For a disposable write target, try a JSON body such as `{"label":"fixture-{{qf:sequence}}"}`. Each attempt receives its own number. The [request guide](API_BENCHMARKING.md#validate-one-request) covers body formats, parameters and credentials. See [independent PostgreSQL CRUD verification](../evidence/day-17/HTTP.md).

![Authenticated inventory list benchmark](../evidence/day-15/benchmark-1440.png)

### Rehearse without your own endpoint

Start [the disposable profiles](TESTING.md#prepare-the-demo-stack). Import [OpenAPI YAML](../examples/integration/openapi.yaml) or [Postman JSON](../examples/integration/postman.json). Use the operator-registered `http://api-fixture:9090` base in place of the sample server. Run GET `/ok` for 10 calls, concurrency 1, no warm-ups and expected status 200. Compare `/limited` under the same expectation. Inspect HTTP 429 counts and successful throughput. Check the response mix before diagnosing a bottleneck. Export the sanitized report and stop the disposable profiles after use.

## Measure inside your application

Follow the [in-process example](RUNTIME.md#independent-host). Only this mode associates requests with individual SQL calls. Browser imports and database grants cannot turn it on.

## Protect the result

In **Baselines**, create a candidate from a completed result. Label the workload, dataset, environment and revision. Review and export it. Repeat under comparable conditions, load the baseline, choose the current result and evaluate a budget. Change the public workload ID whenever private inputs or endpoint semantics change. Review baselines before accepting them into CI.

After [CLI setup](../README.md#cli), run these commands separately from the repository root to replay an offline HTTP comparison.

```sh
./queryflight gate evidence/day-15/baseline.json evidence/day-15/current.json examples/day-15/pass.json
./queryflight gate evidence/day-15/baseline.json evidence/day-15/current.json examples/day-15/fail.json
```

The first command exits 0. The second deliberately exits 5 because the same p95 exceeds 1 ms. See [budget semantics](PERFORMANCE_BUDGETS.md), [GitHub Actions integration](CI_INTEGRATION.md) and the [working workflow](../.github/workflows/performance.yml).

[Exit codes](CLI.md) distinguish success (0), input or access errors (2), unavailable service (3), execution failure (4), policy failure (5), incompatible or insufficient evidence (6) and interruption (130). A completed HTTP run can include errors. Require the gate in branch rules and protect the evaluator, workflow, reference, policy and measured inputs. A contributor who can replace the evaluator or invent a result can defeat an ordinary check. See the [CI trust model](CI_INTEGRATION.md).

Start with [local setup](../README.md#setup). Use one trusted operator and one server process on loopback. Keep Docker networks private. Anyone with access to the management service can use its active permissions. Browser origin checks cannot authenticate local processes or protect an exposed server. Never point the lab at production.

## Network and workspace boundaries

- **Connect database** opens Database Explorer. Inspect PostgreSQL catalogs and recreate a supported structure in an isolated sandbox. No application changes are needed.
- **Import APIs** opens API Collections. **Benchmark endpoint** opens the same editor without an import. API-only requests go to the real application. They have no automatic SQL attribution or sandbox isolation.
- **Explore demo** opens Request Explorer. [FastAPI and SQLAlchemy instrumentation](RUNTIME.md) supplies correlated traces independently of either connection.

After initial installation, neither browser workflow needs a service restart or environment edit.

## Connect PostgreSQL

1. Prepare a [restricted reader](DATABASE_INTEGRATION.md#restricted-login-example). Enter a unique connection name, lower-case host, port, database, username, masked password, one to eight permitted schemas and a 2–10 second connection timeout. Use simple identifiers. Keep estimated planning off unless needed.
2. Choose verified TLS. Supply a trusted **public** PEM CA chain if the server certificate is privately issued. The server uses libpq system trust otherwise. The original hostname must match the certificate even though the address is pinned. Explicit plaintext is limited to local 127.0.0.1 or localhost resolving there. Never upload a key.
3. Inspect the address, check it against your infrastructure and authorize it. **Test and save** verifies access and selects the profile disconnected. It does not read application records. **Connect** verifies again and opens the restricted pool. Inspect tables, refresh metadata or use SQL Analyzer. Catalog estimates can be stale.
4. In [Performance Lab](DATABASE_SANDBOX.md), choose the external source and permitted schema. Preview the supported tables and dependencies, then create the sandbox. [Generate synthetic rows](SYNTHETIC_DATA.md), try a [reversible index](INDEX_EXPERIMENTS.md) or [simulate scales](SCALABILITY_SIMULATION.md). Review ownership and cleanup before replacing a sandbox. Switching profiles never transfers ownership or deletes a sandbox.
5. Disconnect to close the pool. Select another profile, edit with fresh credentials and CA, or remove the entry. Wait for active jobs to finish first. Refresh stale tabs after switching. A failed verification leaves the earlier selection intact.

Up to five browser profiles plus the optional operator profile share one active slot. Browser passwords remain in server memory through disconnect until replacement, removal or shutdown. Closing the tab does not remove them. Public CA files use server-generated temporary paths and are removed on replacement, removal or normal shutdown. After restart choose Reconnect, review the restored details and re-enter the username, password and any custom CA. Inspect the IP and test again. The Connections page distinguishes a previous verification from a live pool. Environment profiles retain their original operator-managed lifecycle.

[Desktop evidence](../evidence/screenshots/day-14-database-desktop.png) · [Mobile evidence](../evidence/screenshots/day-14-database-mobile.png)

## Network checklist

- With a native server, localhost reaches its machine. With Docker it reaches the QueryFlight container. Docker Desktop host access was verified with an independent HTTP service using host.docker.internal. PostgreSQL still needs a matching TLS name.
- For Docker services, use a dedicated shared network and unique DNS aliases. Across Compose projects attach only the application service and the authorized target to a common private network. Keep database administration services private.
- For Linux Docker Engine, use service DNS on a shared bridge, or configure a host.docker.internal mapping to host-gateway on the application container and allow only that bridge through the firewall. A service bound solely to host loopback may be unreachable. Day 15 verified cross-project networking on Docker Desktop for macOS. Native Linux host-gateway remains unverified.
- Remote test systems need an approved route, firewall, server permissions and trusted certificates. The controlled fixtures verified container DNS and TLS. No public or production site was tested. Use one stable IPv4 address for PostgreSQL. HTTP can use a [stable set of IPv4 addresses](API_BENCHMARKING.md). Revoke and reinspect browser targets after DNS or container changes. Management, database control, metadata and common administrative ports are restricted. Prefer a dedicated unprivileged test port.
- A timeout can mean DNS, routing or a firewall. Check from the server network. For a certificate failure, fix trust and hostname. For privilege failures, narrow the schema list or correct the grants. Never send connection strings or private logs in issues.

## Isolate HTTP side effects

Follow [API import](API_IMPORT.md). To exercise synthetic data, deploy a separate application instance against a disposable test database you manage. Isolate mail, payment, queues, webhooks and other integrations. Authorize only that test instance. QueryFlight provides no direct application login to its private sandbox and never redirects a running app. Even a cancelled benchmark can leave writes behind.

For a disposable write in API Benchmark, use `{"item":"fixture-{{qf:sequence}}"}` with JSON or `item={{qf:sequence}}` with a URL-encoded form. The body must parse before substitution. An unquoted JSON placeholder such as `{"item":{{qf:sequence}}}` fails validation. The first request uses 1, including warm-ups. The counter restarts for each run. [CLI syntax](CLI.md#sequence-syntax-in-workload-files).
