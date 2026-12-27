# Connect a development application

Start with [local setup](../README.md#setup). Use one trusted operator and one server process on loopback. Keep Docker networks private. Anyone with access to the management service can use its active permissions. Browser origin checks cannot authenticate local processes or protect an exposed server. Never point the lab at production.

## Choose a starting point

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
