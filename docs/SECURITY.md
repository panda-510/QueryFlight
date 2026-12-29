# Local workspace security and recovery

Use a trusted, single-user loopback installation. Anyone controlling the local service or browser profile may act with its grants. Host and Origin checks, fetch metadata and the management header do not authenticate local programs. Never expose the dashboard to an untrusted network. Use only authorized test targets. HTTP writes and external side effects survive cancellation.

## Saved origins

In API Collections inspect the exact origin and check the proposed IP against the intended service. Confirm only if all routes and supported methods are appropriate. The browser explicitly asks to save across restarts. The existing SQLite metadata-data volume holds up to eight registrations in origin_grants_v1 with exact origin, normalized IPv4 answers, numeric minimum pin, destination policy revision and UTC approval time. This additive table starts empty for older installations. Existing ephemeral grants are never promoted automatically. Keep the same volume and Compose project. Protect volume backups as local infrastructure metadata.

A saved entry records an earlier approval. Each document retrieval, preview and start repeats registration, policy and DNS checks before traffic. Every answer must be eligible. Order and duplicates have no effect. A changed answer set, changed pin or policy requires revocation, new inspection and confirmation. An observed mismatch invalidates the saved row even if DNS reverts. Policy maintainers must bump the revision when changing destination rules. Connections use one IP, original Host and verified TLS hostname, with no redirect, failover or proxy inheritance. PostgreSQL still requires one IPv4 address. Writes and workloads totaling at least 1,000 requests including warm-ups require explicit confirmation at start.

Stop active work and choose Revoke in API Collections to remove the local grant and pending preview. Operator registrations remain separately managed. Invalid rows are blocked and can be removed with confirmation. If SQLite itself cannot open, stop the application and recover the metadata volume from a trusted backup. Review restored approvals before use. Restoring old backups can restore previously revoked entries. Never erase volumes as a routine repair.

## Browser data

The [UI storage table](UI.md) lists lifetimes. Valid legacy session preferences migrate on read. Version 1 IndexedDB records use AES-GCM with fresh random IVs and the record name as associated data. The non-extractable key lives alongside the records. This detects damaged ciphertext and avoids plaintext artifacts. Same-origin scripts can still request decryption. Protect the browser profile and use a single editing tab. Save only reviewed public labels, templates and synthetic SQL. Never embed secrets in metadata. Raw imports, runtime credentials, request overrides, authentication headers, database usernames, passwords and custom CA material are excluded. Connect again after server restart.

Browser data is scoped to the exact site and browser profile. localhost, 127.0.0.1 and a Vite port have separate stores. Browser eviction, unavailable storage and closing a tab before asynchronous writes finish can lose changes. Export important reports. Damaged records are skipped with a warning. Close other tabs, export readable results and use Settings → Clear browser workspace to reset this site's QueryFlight data. Remove individual profiles, templates, SQL or completed results in their respective editors. Clearing browser data does not revoke server approvals, delete databases or remove exported files.

## Day 17 workload limits

Explicit confirmation covers writes at every size and any workload of at least 1,000 attempts counting warm-ups. One million combined attempts, 50 workers, four hours overall and 30 seconds per request are hard bounds. A rate cap is optional. No preset is safe for every endpoint. Use controlled local fixtures for large verification. Authorization, full-set DNS validation and TLS checks still apply before each trial. A live trial never resolves a replacement destination. The workspace retains job references and public results only. Raw Retry-After values, response content and sensitive target inputs stay out of exports.

### Day 17 HTTP configuration review

Single-request validation goes through the same preview, pin revalidation, explicit write confirmation and limits as larger trials. Workers share the verified TLS context and each owns a reusable one-connection transport. Retries, redirects and destination failover remain disabled. The only generated value is a decimal request ordinal substituted for `{{qf:sequence}}` in the bounded body. The token is longer than the largest replacement. It cannot interpolate environment variables or change the destination, headers or credentials. Never use predictable ordinals as secrets. A write can take effect even if the client times out or cancels. Verify effects independently before any repeat. See [local CRUD and privacy checks](../evidence/day-17/HTTP.md).

## Inbound management contract

Use a single worker, no public reverse proxy, and a loopback browser address. The ASGI policy covers mounted routes, HTML, assets, documentation and API calls. Host must be localhost, 127.0.0.1 or [::1] with an optional valid port. An Origin, when sent, must exactly match the request scheme and authority. Fetch Metadata must be absent, same-origin or none. Mutations including bodyless cancellation and DELETE require `X-QueryFlight: 1`. Use application/json for request bodies. Existing size and profile generation checks still apply. Do not add cross-origin permissions. Requests from native local processes can set these headers, so retain the single-operator boundary.

API and error responses use no-store. Frame denial, nosniff, no-referrer and a same-origin CSP apply to the packaged app. The editor receives a fresh style nonce per page. The locally bundled Swagger bootstrap uses a script hash. Vite is development tooling and does not reproduce packaged HTML headers.

The app runs as UID 10001 with capabilities dropped, privilege escalation disabled, a read-only root and a 64 MiB temporary filesystem. Metadata persists on /data. Limit the app to two CPUs, 1 GiB and 256 processes by default. The private PostgreSQL sandbox has separate limits. Keep metadata and browser profiles private. Local workspace encryption does not protect against scripts executing with your origin's authority.

On partial browser cleanup stop other tabs, clear site data in browser settings and reload. Saved server approvals require separate revocation. Managed CA files are removed on profile disposal and graceful shutdown. Abrupt native process termination can leave temporary directories. Inspect ownership before removing any abandoned application file. Never sweep shared temporary storage.
