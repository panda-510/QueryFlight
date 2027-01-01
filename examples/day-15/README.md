# Inventory acceptance recipe

This example uses the existing [Full Stack FastAPI Template](https://github.com/fastapi/full-stack-fastapi-template/tree/84c5a9e11a9e58262599e3d772f5386924e02ca7) backend, release 0.12.0, [MIT](https://github.com/fastapi/full-stack-fastapi-template/blob/84c5a9e11a9e58262599e3d772f5386924e02ca7/LICENSE). Only the test data, deployment settings, derived collection and instrumentation wrapper belong to this exercise. The upstream repository stayed clean. Its frontend was not built.

## Isolated setup

Follow [QueryFlight setup](../../README.md#setup). The corrected run used project qf15release, APP_PORT=8094 and POSTGRES_PORT=5494. Create a separate private directory outside both repositories for the source service. Copy [compose.yaml](compose.yaml) there. The commands below use that directory unless specified. Use a new project and free ports. Keep the trusted test network isolated.

```sh
git clone --branch 0.12.0 --depth=1 https://github.com/fastapi/full-stack-fastapi-template.git upstream
git -C upstream rev-parse HEAD
(cd upstream && uv sync --frozen --package app --no-dev)
```

Verify `84c5a9e11a9e58262599e3d772f5386924e02ca7`. The test used Python 3.14.2. Generate six independent random values locally. Keep the file in this private directory and never commit it.

```sh
umask 077
python3 - <<'PY'
import secrets
with open('.env','x') as f:
    for key in ['OWNER_PASSWORD','READER_PASSWORD','APP_PASSWORD','FIRST_SUPERUSER_PASSWORD','SECRET_KEY','TEST_PASSWORD']:
        print(key + '=' + secrets.token_hex(32), file=f)
PY
docker compose -p qf15source up --wait
docker exec qf15source-inventory-1 cat /tls/cert > ca.pem
docker network connect qf15source_default qf15release-app-1
```

The database listens on port 5544 inside that network and on host loopback port 15544. The certificate lasts two days and is generated at startup. Re-export the public certificate and reauthorize the profile after recreation. The sandbox service never joins this network.

## Initialize the upstream backend

Use only this disposable database. The operator steps below occur **before** the source preservation baseline.

1. As the disposable PostgreSQL owner, create standalone LOGIN roles inventory_app and inventory_reader with APP_PASSWORD and READER_PASSWORD respectively. Use private password prompts or bound administrative tooling. Assign ownership of database inventory to inventory_app. Set `ALTER ROLE inventory_reader SET default_transaction_read_only=on`.
2. In the upstream backend process, set PROJECT_NAME to Inventory, FASTAPI_ENV to development, FIRST_SUPERUSER to admin@example.org and use the generated FIRST_SUPERUSER_PASSWORD and SECRET_KEY. Configure DATABASE_URL privately with the inventory_app login, its password, host 127.0.0.1, port 15544 and database inventory. Use the PostgreSQL psycopg driver. Keep Sentry, email and external integrations disabled. The upstream development API includes private test routes. Bind only to loopback.
3. From upstream/backend with that environment, run `../.venv/bin/python -m alembic upgrade head` and `../.venv/bin/python -m app.initial_data`. Run the following once in the same Python environment with TEST_PASSWORD available. These are the upstream ORM and CRUD functions.

```python
import os
from sqlmodel import Session
from app.core.db import engine
from app.models import Item, UserCreate
from app.crud import create_user

with Session(engine) as session:
    users = [
        create_user(session=session, user_create=UserCreate(
            email=f"reader{n}@example.org", password=os.environ["TEST_PASSWORD"]
        )) for n in range(10)
    ]
    ids = [user.id for user in users]
    session.add_all([
        Item(title=f"Stock {n:05}", description="Local synthetic inventory",
             owner_id=ids[n % 10]) for n in range(1000)
    ])
    session.commit()
```

4. As the source owner grant USAGE on schema public and SELECT on every table in public to inventory_reader. Run `ANALYZE public.item` during initialization. Do not grant ownership or membership to the reader.
5. Start the backend from upstream/backend with `../.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 19095 --no-access-log`. Check GET /api/v1/utils/health-check/. Use the normal upstream login form at POST /api/v1/login/access-token with username reader0@example.org and TEST_PASSWORD. Keep its short-lived test bearer value private. Do not use an administrator token.

## Browser workflow

- In QueryFlight enter Inventory, inventory, 5544, inventory, inventory_reader, its password, public, verified TLS and the public ca.pem contents. Allow restricted estimated planning. Inspect, confirm, test, connect, inspect item, then edit the profile and re-enter credentials. No QueryFlight environment registration is needed.
- Use `SELECT * FROM item ORDER BY created_at DESC LIMIT 20` for the projection finding. Estimate `SELECT id, title FROM item ORDER BY created_at DESC LIMIT 20`. This is a narrowed version of the [upstream administrator list query](https://github.com/fastapi/full-stack-fastapi-template/blob/84c5a9e11a9e58262599e3d772f5386924e02ca7/backend/app/api/routes/items.py). The authenticated reader benchmark separately uses the owner-filtered route.
- Recreate item and user together in Performance Lab. Generate 50,000 items and 1,000 users, uniform distribution, seed 73. Review the narrowed query in Experiments, choose item and created_at, run, verify rollback and delete the sandbox.
- Authorize `http://host.docker.internal:19095` on Docker Desktop. HTTP was used only with disposable credentials in this controlled environment. Import `http://host.docker.internal:19095/api/v1/openapi.json` and select Health Check. The upstream OAuth2 flow is unsupported. [items.postman.json](items.postman.json) is a derived collection using manually supplied bearer auth. Import all three operations, set the same base URL and supply runtime values.
- For List inventory use ID items-list-v1, query `{"skip":"0","limit":"20"}`, headers `{"X-Case":"acceptance"}`, 50 requests, concurrency 2, 3 warm-ups, expected 200. Run twice. Export a baseline and current snapshot with matching labels. Import [pass.json](pass.json) and [fail.json](fail.json) separately. Compare with the [offline CLI](../../README.md#catch-a-regression).
- For Item detail supply one owned UUID as the path parameter. For Create item enter a controlled JSON title and description and **stop at preview**. Verify that starting requires confirmation. Do not send writes during the preservation check.
- Revoke the origin, disconnect and remove the profile. Compare the [source digests](../../evidence/day-15/source.json) using the procedure in the [acceptance matrix](../../evidence/day-15/README.md). Stop the upstream process. Disconnect the QueryFlight app from the source network before tearing down qf15source. Delete volumes only for a confirmed disposable project.

## Optional correlation verification

In a separate upstream process install the matching sqlglot 30.40.0 dependency. Both projects use the top-level Python package app. The acceptance wrapper imported the upstream app package first, appended the absolute QueryFlight backend/app directory to its package path, then imported the three instrumentation classes from [the runtime guide](../../docs/RUNTIME.md). It attached the listener to app.core.db.engine, registered TraceMiddleware on app.main.app and used an HTTPX ASGITransport client for one authenticated GET /api/v1/items/?skip=0&limit=20 against real PostgreSQL. It asserted one completed trace, three successful statements and matching request IDs, then detached the listener and disposed the engine. [Recorded correlation](../../evidence/day-15/trace.json) contains fingerprints and timings only. This wrapper requires code in the application process. It does not transfer traces to another process.
