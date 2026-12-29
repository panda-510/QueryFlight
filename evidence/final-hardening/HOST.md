# Independent host and HTTP acceptance

Independent QA agent, local hardening checkout based on 8940c85. Results below are working-tree observations. No remote database, deployed server, owner workspace or third-party service participated.

## Inbound policy

FastAPI TestClient on the actual factory without lifespan, synthetic settings, no configured external profile and no planning engine. These 17 checks concern HTTP dispatch only.

| Probe | Before | After |
| --- | --- | --- |
| GET database status, profiles, traces and OpenAPI | 200, missing caching and security headers | 200 with no-store, CSP, frame, MIME and referrer headers |
| GET traces with foreign Host, Origin or Fetch Metadata separately | 200 each | 403 each |
| Managed plan for SELECT id FROM orders | 503 planning_unconfigured even without action header, cross-site or text/plain | Local authorized JSON 503 as expected, missing header and cross-site 403, text/plain 415 |
| Bodyless verify, nonexistent experiment and simulation UUID cancellations | Same 503/404/404 with or without action header | Authorized 503/404/404, header absent 403 for each |

No unauthorized plan actually ran. The baseline demonstrated missing early rejection. The corrected cross-site plan check included a valid action header to isolate the browser policy.

## Independent developer application

The host owned an independent Python app package. Its FastAPI process imported the checkout-qualified instrumentation and runtime analyzer. A separate process used QueryFlight's benchmark router through TestClient with actual outbound loopback HTTP to Uvicorn. The parser consumed the host's generated OpenAPI document (11 operations) and a one-request Postman v2.1 collection. Imported method and path were used with an explicitly authorized origin and manually supplied runtime bearer and custom header. This exercise bypasses the import UI and CLI. It does not establish cross-process trace ingestion.

PostgreSQL 16.14 ran socket-only with a private directory, three-second statement timeout, two SQLAlchemy connections maximum and four related synthetic pairs. An unauthenticated request returned 401. The lazy and joined routes returned the same ordered four IDs. Lazy recorded five SQL calls with QFR001 versus one with no finding for joined. Four repeated lookups triggered QFR002. One controlled 115 ms delay triggered QFR003 at 119.03 ms request duration. No bearer value was observed in the trace representations, preview responses or polled job responses.

The authenticated receiver logged ten GETs and one each of HEAD, OPTIONS, POST, PUT, PATCH and DELETE, all HTTP 200. Unconfirmed POST, PUT, PATCH and DELETE starts returned 409. The probe exercises method dispatch and authentication without mutating data. GET measured 949.64 responses/s at concurrency one, no warm-up, zero errors, p50/p90/p95/p99 of 0.864/0.987/2.595/2.595 ms. Ten local observations have no production capacity significance. The listener exited, instrumentation detached, the pool had zero checked-out connections and the private server stopped. Private temporary files were retained locally outside Git.

## Reproduction

Use a POSIX shell, PostgreSQL 16 tools, a synced backend virtual environment and a trusted checkout. Run from the repository root. The blocks below reproduce the final exercise, with startup reduced to fresh creation only. Use a new empty directory and stop on any error. Keep the generated credentials private. No incoming TCP database connections are enabled.

```sh
(
set -e
export host="$(mktemp -d)"
export py="$PWD/backend/.venv/bin/python"
mkdir "$host/app"
touch "$host/app/__init__.py"
initdb -D "$host/pg" -U localqa -E UTF8 --locale=C --auth-local=trust --auth-host=reject
pg_ctl -D "$host/pg" -l "$host/pg.log" -o "-k $host -p 55231 -c listen_addresses='' -c statement_timeout=3000" -w start
trap 'pg_ctl -D "$host/pg" -m fast -w stop' EXIT
cat >"$host/app/main.py" <<'PY'
import secrets, os
from fastapi import FastAPI, Depends, Header, HTTPException, Request
from sqlalchemy import create_engine, text
from backend.app.instrumentation import (
    Instrumentation,
    MemoryCollector,
    TraceMiddleware,
)

token = secrets.token_hex(24)
db = create_engine(
    "postgresql+psycopg://localqa@/postgres",
    connect_args={"host": os.environ["host"], "port": 55231},
    pool_size=2,
    max_overflow=0,
)
with db.begin() as c:
    for sql in (
        "create table titles(id int primary key)",
        "create table chapters(id int primary key,title_id int references titles(id))",
        "insert into titles select generate_series(1,4)",
        "insert into chapters select i,i from generate_series(1,4) as i",
    ):
        c.execute(text(sql))
from fastapi.security import HTTPBearer


def auth(authorization=Depends(HTTPBearer(auto_error=False)), x_case: str = Header("")):
    if not authorization or authorization.credentials != token or x_case != "host":
        raise HTTPException(401)


api = FastAPI(dependencies=[Depends(auth)])
mem = MemoryCollector(capacity=100)
adapter = Instrumentation(mem)
api.add_middleware(TraceMiddleware, instrumentation=adapter)
adapter.attach(db)


@api.get("/lazy")
def lazy():
    with db.connect() as c:
        ids = c.execute(text("select id from titles order by id")).scalars().all()
        return [
            c.execute(
                text("select id from chapters where title_id=:v"), {"v": v}
            ).scalar_one()
            for v in ids
        ]


@api.get("/joined")
def joined():
    with db.connect() as c:
        return (
            c.execute(
                text(
                    "select chapters.id from chapters join titles on chapters.title_id=titles.id order by titles.id"
                )
            )
            .scalars()
            .all()
        )


@api.get("/repeat")
def repeat():
    with db.connect() as c:
        return [
            c.execute(text("select id from titles where id=:v"), {"v": v}).scalar_one()
            for v in range(1, 5)
        ]


@api.get("/slow")
def slow():
    with db.connect() as c:
        c.execute(text("select pg_sleep(0.115)"))
    return True


seen = []


def probe(request: Request):
    seen.append(request.method)
    return True


for m in ("GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"):
    api.add_api_route("/probe", probe, methods=[m])
PY
cat >"$host/runner.py" <<'PY'
import json, threading, os, time, sys, httpx
from fastapi.testclient import TestClient
from fastapi import FastAPI
from types import SimpleNamespace
from app.import_document import parse
from app.benchmarks import Benchmarks, router

url = sys.argv[1]
token = os.environ["QF_INPUT_CREDENTIAL"]
spec = httpx.get(url + "/openapi.json", trust_env=False).content
ops = parse(spec)["items"]
print("openapi", len(ops), flush=True)
collection = dict(
    info=dict(
        name="Check",
        schema="https://schema.getpostman.com/json/collection/v2.1.0/collection.json",
    ),
    item=[dict(name="Post", request=dict(url=url + "/probe", method="POST"))],
)
post = parse(json.dumps(collection).encode())["items"][0]
app = FastAPI()
app.include_router(router)
app.state.benchmarks = Benchmarks(
    SimpleNamespace(lifecycle=threading.BoundedSemaphore(1))
)
with TestClient(
    app, base_url="http://localhost/api/benchmarks/", headers={"X-QueryFlight": "1"}
) as c:
    for m in ["GET", "HEAD", "OPTIONS", "POST", "PUT", "PATCH", "DELETE"]:
        op = (
            post
            if m == "POST"
            else next(o for o in ops if o["method"] == m and o["path"] == "/probe")
        )
        assert op["method"] == m and op["path"] == "/probe"
        ep = dict(
            id="check",
            name="Check",
            method=op["method"],
            url=url + op["path"],
            headers={"X-Case": "host"},
            auth=dict(kind="bearer", value=token),
        )
        n = 10 if m == "GET" else 1
        r = c.post("preview", json=dict(endpoint=ep, requests=n, concurrency=1))
        assert token not in r.text and r.status_code == 200, r.status_code
        k = r.json()["id"]
        if m in ("POST", "PUT", "PATCH", "DELETE"):
            assert c.post(k + "/start", json={}).status_code == 409
        assert c.post(k + "/start", json={"confirm": True}).status_code == 202
        for i in range(300):
            r = c.get(k)
            assert token not in r.text
            if r.json()["state"] == "completed":
                break
            time.sleep(0.01)
        v = r.json()["measured"]
        assert v["statuses"] == {"200": n}
        print(m, n, v["latency_ms"] if n > 1 else "", v.get("rps"), flush=True)
PY
cat >"$host/check.py" <<'PY'
from app.main import *
from backend.app.runtime_analysis import analyze
import httpx, socket, threading, time, uvicorn, subprocess, sys

with socket.socket() as s:
    s.bind(("127.0.0.1", 0))
    url = "http://127.0.0.1:" + str(s.getsockname()[1])
    server = uvicorn.Server(
        uvicorn.Config(api, access_log=False, log_config=None, ws="none")
    )
    t = threading.Thread(target=server.run, kwargs={"sockets": [s]}, daemon=True)
    t.start()
    try:
        for i in range(100):
            if server.started:
                break
            time.sleep(0.01)
        with httpx.Client(base_url=url, trust_env=False) as c:
            assert c.get("/lazy").status_code == 401
            c.headers.update({"Authorization": "Bearer " + token, "X-Case": "host"})
            assert (
                c.get("/lazy").json()
                == c.get("/joined").json()
                == c.get("/repeat").json()
                == [1, 2, 3, 4]
            )
            assert c.get("/slow").json() is True
            time.sleep(0.03)
            for tr in mem.snapshot():
                print(
                    len(tr.queries),
                    [f.rule_id for f in analyze(tr).findings],
                    round(tr.duration_ms, 2),
                    flush=True,
                )
            if os.path.exists(os.environ["host"] + "/runner.py"):
                subprocess.run(
                    [sys.executable, "-BP", os.environ["host"] + "/runner.py", url],
                    check=True,
                    env={
                        **os.environ,
                        "PYTHONPATH": os.getcwd() + "/backend",
                        "QF_INPUT_CREDENTIAL": token,
                        "QF_API_TARGETS": url + "=127.0.0.1",
                    },
                    timeout=40,
                )
                print("received", seen)
            assert token not in str(mem.snapshot())
    finally:
        server.should_exit = True
        t.join(4)
        assert not t.is_alive()
        adapter.detach(db)
        assert db.pool.checkedout() == 0
        db.dispose()
PY
cat >"$host/bound.py" <<'PY'
from app.main import create_app
from app.config import Settings
from fastapi.testclient import TestClient

app = create_app(Settings(_env_file=None, postgres_password="synthetic"))
app.state.plan_engine = None
c = TestClient(app, base_url="http://localhost:8000")
a = {
    "X-QueryFlight": "1",
    "Origin": "http://localhost:8000",
    "Sec-Fetch-Site": "same-origin",
}
for p in (
    "/api/database/status",
    "/api/database/profiles",
    "/api/traces",
    "/openapi.json",
):
    r = c.get(p)
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
    assert all(
        k in r.headers
        for k in [
            "content-security-policy",
            "x-frame-options",
            "x-content-type-options",
            "referrer-policy",
        ]
    )
for hdr in (
    {"Host": "untrusted.invalid"},
    {"Origin": "https://untrusted.invalid"},
    {"Sec-Fetch-Site": "cross-site"},
):
    assert c.get("/api/traces", headers=hdr).status_code == 403
for hdr, s in (
    (a, 503),
    ({}, 403),
    ({**a, "Origin": "https://untrusted.invalid", "Sec-Fetch-Site": "cross-site"}, 403),
    ({**a, "Content-Type": "text/plain"}, 415),
):
    assert (
        c.post(
            "/api/plans/explain", headers=hdr, json={"sql": "SELECT id FROM orders"}
        ).status_code
        == s
    )
for hdr in (a, {}):
    assert c.post("/api/database/connection/verify", headers=hdr).status_code == (
        503 if hdr else 403
    )
    for p in ("experiments", "simulations"):
        assert c.post(
            "/api/" + p + "/00000000-0000-0000-0000-000000000000/cancel", headers=hdr
        ).status_code == (404 if hdr else 403)
app.state.setup.close()
print("17 HTTP checks passed")
PY
PYTHONPATH="$PWD/backend" "$py" -BP "$host/bound.py"
PYTHONPATH="$PWD" "$py" -B "$host/check.py"
)
```
