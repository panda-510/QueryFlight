# A · Fresh installation and developer onboarding

**PASS for the documented local setup on this host.** The audited revision was `8940c857ee9506e06535433b22b26dbabb2d5bab`. The README setup, CLI and troubleshooting sections were sufficient. The packaged app needed no edits. This was an automated developer rehearsal with existing tooling, warm caches and no human timing claim.

## Environment and procedure

- macOS 27.0.1 ARM64, Git 2.54.0, Docker client and server 29.5.3, Compose 5.1.4, Python 3.14.2 for configuration and uv 0.13.13. The wrapper used CPython 3.12.16, inside the backend's supported 3.12 through 3.14 range.
- Verified free loopback ports and no pre-existing containers or volumes named for either new project. Used a separate directory and Compose project with `APP_PORT=8074`, `POSTGRES_PORT=5574` and `QF_SERVICE=http://127.0.0.1:8074`. This followed the documented port-conflict guidance to leave the existing installation untouched.
- Used the README's 022 umask and GitHub develop single-branch clone with a dedicated destination. Verified the exact revision. Ran the README's four-value generator verbatim against the template with umask 077. The resulting private file had mode 0600. No preconfigured credentials or manual edits were needed.

| Fresh operation | Elapsed | Observation |
|---|---:|---|
| GitHub clone | 4.134 s | Correct revision, clean checkout |
| Generate configuration | 0.029 s | New private file |
| `docker compose up --build --wait --wait-timeout 180` | 10.936 s | App, PostgreSQL and private sandbox all healthy. BuildKit reported 11 cached layers including npm and uv. |
| `(cd backend && uv sync --frozen)` | 0.149 s | Created a new environment and installed 30 packages. CLI 0.1.0 ran. |
| `docker compose down` | 1.269 s | No project containers remained. Same four named volumes retained. |
| `docker compose up --wait` | 9.661 s | CLI readiness passed again and shop summary matched byte for byte. |
| Separate prepared offline startup | 16.613 s | Existing images with pull and build disabled, both networks verified internal. |

Primary provisioning commands totaled 15.248 s. This excludes prerequisite installation, verification, manual input and pauses. It does not establish cold-start duration or the five-minute first-profile target.

The root page returned the QueryFlight HTML title. Readiness and CLI status reported PostgreSQL and SQLite healthy. The shop-v1 summary contained 12 products, 8 customers, 16 orders and 32 order items. Piping the README SELECT into `./queryflight --json analyze` produced parseable JSON with fingerprint, structure and findings fields.

## Prepared offline and removal

Following docs/TESTING.md, a second disposable project used the prepared app image and internal default and sandbox networks with `docker compose up --pull never --no-build --wait`. From inside the app, the shell, readiness, demo orders, instrumented eager orders and trace list each returned HTTP 200. The trace list contained the returned trace ID. After removing this project’s containers and networks, both README offline gate commands evaluated the recorded 5.16667 ms p95. The passing policy exited 0 and the intentionally failing 1 ms policy exited 5.

The README correctly distinguishes ordinary shutdown from destructive volume removal. Verified volume-preserving removal and restart. Reviewed the destructive uninstall instructions without executing them. The owner installation was untouched. No cold offline installation, Windows, native Linux host or human usability acceptance was tested. No new material defect observed.
