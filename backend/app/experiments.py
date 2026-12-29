"""One rollback-only sandbox experiment at a time."""

import math
import threading
import time
from statistics import median
from typing import Literal
from uuid import UUID, uuid4

import psycopg
from fastapi import APIRouter, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from psycopg import sql
from pydantic import BaseModel

from app import generation as g
from app.index_candidates import Candidate, Run, Selection, analyze, ddl
from app.sandbox import SandboxError


class ExperimentRoute(APIRoute):
    """Bound JSON before parsing and never echo submitted values in validation errors."""

    def get_route_handler(self):
        handler = super().get_route_handler()

        async def handle(request: Request):
            if request.method == "POST":
                length = request.headers.get("content-length", "")
                if (
                    not length.isdecimal()
                    or len(length) > 5
                    or int(length) > 32768
                    or "transfer-encoding" in request.headers
                ):
                    return JSONResponse(
                        {"code": "input_limit", "message": "Use a fixed body up to 32 KiB."},
                        status_code=413,
                    )
                if (
                    int(length)
                    and request.headers.get("content-type", "").split(";")[0].strip().lower()
                    != "application/json"
                ):
                    return JSONResponse(
                        {"code": "invalid_body", "message": "Use JSON."}, status_code=415
                    )
            try:
                return await handler(request)
            except RequestValidationError:
                return JSONResponse(
                    {
                        "code": "invalid_input",
                        "message": "Check identifiers, keys and query length.",
                    },
                    status_code=422,
                )

        return handle


router = APIRouter(
    route_class=ExperimentRoute, prefix="/api/experiments", tags=["Synthetic index experiments"]
)
SECONDS = 30


class Node(BaseModel):
    kind: str
    relation: str | None
    candidate: bool
    index: str | None
    estimated: int
    actual: float
    loops: int
    depth: int


class Profile(BaseModel):
    samples: list[float]
    execution: float
    planning: float
    hits: int
    reads: int
    nodes: list[Node]


class Comparison(BaseModel):
    baseline: Profile
    experimental: Profile
    outcome: Literal["improved", "regressed", "no meaningful improvement", "inconclusive"]
    saved_ms: float
    improvement: float | None
    speedup: float | None
    planning_delta: float
    hits_delta: int
    reads_delta: int
    build_ms: float
    size_bytes: int
    used: bool


class Status(BaseModel):
    id: str
    dataset_id: str
    state: Literal["running", "cancelling", "failed", "cancelled", "completed"] = "running"
    phase: str = "validating"
    candidate: Candidate | None = None
    cleanup: bool = False
    code: str | None = None
    message: str | None = None
    result: Comparison | Profile | None = None


def classify(a, b):
    if not a or not b or any(v is None or not math.isfinite(v) or v <= 0 for v in a + b):
        return "inconclusive", None, None
    x, y = median(a), median(b)
    pct = 100 * (x - y) / x
    result = "no meaningful improvement"
    if min(len(a), len(b)) < 3 or max(max(a) - min(a), max(b) - min(b)) > max(abs(x - y), 0.25 * x):
        result = "inconclusive"
    elif abs(pct) >= 10 and abs(x - y) >= 0.1:
        result = "improved" if x > y else "regressed"
    return result, pct, x / y


def nodes(root, name, depth=0):
    index = root.get("Index Name")
    yield Node(
        kind=root["Node Type"],
        relation=root.get("Relation Name"),
        candidate=index == name,
        index="qf_candidate" if index == name else index,
        estimated=root["Plan Rows"],
        actual=root["Actual Rows"],
        loops=root["Actual Loops"],
        depth=depth,
    )
    for child in root.get("Plans", []):
        yield from nodes(child, name, depth + 1)


def measure(cur, query, name, checkpoint, warmups=1, repetitions=3):
    plans = []
    for i in range(warmups + repetitions):
        checkpoint()
        plan = cur.execute(
            "EXPLAIN (ANALYZE, BUFFERS, TIMING OFF, FORMAT JSON) " + query.statement,
            query.parameters,
            prepare=False,
        ).fetchone()[0][0]
        if i >= warmups:
            plans.append(plan)
    samples = [p["Execution Time"] for p in plans]
    root = sorted(plans, key=lambda p: p["Execution Time"])[len(plans) // 2]["Plan"]
    return Profile(
        samples=samples,
        execution=median(samples),
        planning=median(p["Planning Time"] for p in plans),
        hits=root["Shared Hit Blocks"],
        reads=root["Shared Read Blocks"],
        nodes=list(nodes(root, name)),
    )


def validate(body, tables, info):
    if (
        info.get("state") != "ready"
        or not info.get("verified")
        or info.get("id") != str(body.dataset_id)
        or info.get("sandbox_id") != str(body.sandbox_id)
    ):
        raise SandboxError("not_ready", "Select the current verified dataset.", 409)
    if info.get("schema_hash") != g.digest(tables) or info.get("version") != g.VERSION:
        raise SandboxError("schema_mismatch", "Recreate the dataset after schema changes.", 409)
    return analyze(body, tables)


def prepare_roles(cur, tables, table, reader, owner):
    schema = sql.Identifier(table.schema_name)
    for role in (reader, owner) if owner else (reader,):
        cur.execute(sql.SQL("CREATE ROLE {} NOLOGIN NOSUPERUSER").format(role))
        cur.execute(sql.SQL("GRANT USAGE ON SCHEMA {} TO {}").format(schema, role))
    if owner:
        cur.execute(sql.SQL("GRANT CREATE ON SCHEMA {} TO {}").format(schema, owner))
        cur.execute(sql.SQL("ALTER TABLE {} OWNER TO {}").format(g.relation(table), owner))
    for t in tables:
        cur.execute(sql.SQL("GRANT SELECT ON {} TO {}").format(g.relation(t), reader))


def build(cur, statement):
    start = time.monotonic()
    cur.execute(statement)
    return (time.monotonic() - start) * 1000


class Experiments:
    def __init__(self, manager):
        self.manager = manager
        self.lock = threading.Lock()
        self.current = None
        self.driver = None
        self.worker = None
        self.reason = None

    def acquire(self):
        if not self.manager.lifecycle.acquire(False):
            raise SandboxError("busy", "Sandbox operation already active.", 409)

    def suggest(self, body):
        self.acquire()
        try:
            with g.target(self.manager, str(body.sandbox_id)) as (_, tables, info):
                return validate(body, tables, info)[1]
        finally:
            self.manager.lifecycle.release()

    def start(self, body):
        self.acquire()
        try:
            with self.lock:
                self.current = Status(id=str(uuid4()), dataset_id=str(body.dataset_id))
                self.reason = None
                self.worker = threading.Thread(target=self.run, args=(body,), daemon=True)
                self.worker.start()
                return self.current.model_copy()
        except Exception:
            self.manager.lifecycle.release()
            raise

    def status(self, key, cancel=None):
        with self.lock:
            job = self.current
            if not job or job.id != key:
                raise SandboxError("unknown_job", "Experiment unavailable.", 404)
            if cancel and job.state == "running":
                self.reason = cancel
                job.state = "cancelling"
                if self.driver:
                    try:
                        self.driver.cancel_safe(timeout=2)
                    except psycopg.Error:
                        pass  # Statement and transaction deadlines still apply.
            return job.model_copy()

    def shutdown(self):
        if self.worker:
            self.status(self.current.id, "cancelled")
            self.worker.join(timeout=7)

    def checkpoint(self, phase=None):
        with self.lock:
            if self.reason:
                raise SandboxError(self.reason, "Experiment interrupted.")
            if phase:
                self.current.phase = phase

    def profile(self, cur, query, name):
        return measure(cur, query, name, self.checkpoint)

    def execute(self, c, tables, body, query, name):
        cur = c.connection.driver_connection.cursor()
        settings = self.manager.settings
        cur.execute("SET LOCAL search_path=pg_catalog")
        cur.execute("SET LOCAL transaction_timeout='30s'")
        cur.execute("SET LOCAL maintenance_work_mem='32MB'")
        cur.execute("SET LOCAL log_min_error_statement='panic'")
        cur.execute("SET LOCAL log_min_messages='panic'")
        if not isinstance(body, Run):
            reader = sql.Identifier(name + "_r")
            prepare_roles(cur, tables, tables[0], reader, None)
            cur.execute(sql.SQL("SET LOCAL ROLE {}").format(reader))
            self.checkpoint("baseline")
            return self.profile(cur, query, name)
        table = next(t for t in tables if t.name == body.table)
        size = cur.execute(
            "SELECT pg_total_relation_size(%s::regclass)", (g.relation(table).as_string(),)
        ).fetchone()[0]
        allowance = 4 * size + 16 * g.MIB
        if (
            allowance > settings.dataset_mib * g.MIB
            or g.space() < settings.reserve_mib * g.MIB + allowance
        ):
            raise SandboxError("storage", "Insufficient storage for a temporary index.")
        reader, owner = (sql.Identifier(name + s) for s in ("_r", "_o"))
        prepare_roles(cur, tables, table, reader, owner)

        def role(r):
            cur.execute("RESET ROLE")
            cur.execute(sql.SQL("SET LOCAL ROLE {}").format(r))

        role(reader)
        self.checkpoint("baseline")
        a = self.profile(cur, query, name)
        role(owner)
        self.checkpoint("index build")
        elapsed = build(cur, ddl(table, body.columns, name))
        size = cur.execute(
            "SELECT pg_relation_size(%s::regclass)",
            (sql.Identifier(table.schema_name, name).as_string(),),
        ).fetchone()[0]
        role(reader)
        self.checkpoint("experimental")
        b = self.profile(cur, query, name)
        outcome, pct, ratio = classify(a.samples, b.samples)
        return Comparison(
            baseline=a,
            experimental=b,
            outcome=outcome,
            saved_ms=a.execution - b.execution,
            improvement=pct,
            speedup=ratio,
            planning_delta=b.planning - a.planning,
            hits_delta=b.hits - a.hits,
            reads_delta=b.reads - a.reads,
            build_ms=elapsed,
            size_bytes=size,
            used=any(n.candidate for n in b.nodes),
        )

    def expire(self, key):
        try:
            self.status(key, "timeout")
        except SandboxError:
            # A successor may already have replaced a completed job.
            pass

    def run(self, body):
        try:
            self.run_locked(body)
        finally:
            self.manager.lifecycle.release()

    def run_locked(self, body):
        """Run synchronously under the caller's lifecycle permit."""
        job = self.current
        timer = threading.Timer(SECONDS, self.expire, args=(job.id,))
        sid = str(body.sandbox_id)
        name = "qfx_" + uuid4().hex
        attempted = False
        result = None
        failure = None
        timer.start()
        try:
            with g.target(self.manager, sid) as (c, tables, info):
                query, choices = validate(body, tables, info)
                with self.lock:
                    job.candidate = choices[0] if isinstance(body, Run) else None
                    self.driver = c.connection.driver_connection
                try:
                    self.checkpoint()
                    if (
                        g.counts(self.driver.cursor(), tables) != info["actual"]
                        or info["counts"] != info["actual"]
                    ):
                        raise SandboxError("dataset_changed", "Unexpected dataset counts.")
                    attempted = True
                    result = self.execute(c, tables, body, query, name)
                finally:
                    with self.lock:
                        self.driver = None
                        job.phase = "rollback"
                    c.rollback()
        except SandboxError as exc:
            failure = (exc.code, exc.message)
            if exc.code == "dataset_invalid":
                failure = (
                    "schema_mismatch" if "Schema changed" in exc.message else "not_ready",
                    exc.message,
                )
        except (psycopg.errors.QueryCanceled, psycopg.errors.LockNotAvailable):
            failure = ("timeout", "Statement or lock deadline reached.")
        except Exception:
            failure = (
                "failed",
                "Could not complete experiment. Check query types and sandbox status.",
            )
        finally:
            clean = False
            if attempted:
                try:
                    with g.target(self.manager, sid) as (fresh, after, stored):
                        cur = fresh.connection.driver_connection.cursor()
                        clean = (
                            stored == info
                            and tables == after
                            and g.counts(cur, after) == info["actual"]
                            and not cur.execute(
                                "SELECT 1 FROM pg_class WHERE relname=%s UNION ALL "
                                "SELECT 1 FROM pg_roles WHERE rolname IN (%s,%s)",
                                (name, name + "_r", name + "_o"),
                            ).fetchone()
                        )
                except Exception:
                    clean = False
            timer.cancel()
            with self.lock:
                job.cleanup = clean
                job.phase = "finished"
                if attempted and not clean:
                    failure = ("cleanup", "Cleanup unverified. Inspect the sandbox before reuse.")
                elif self.reason:
                    failure = (
                        self.reason,
                        "Cancelled by operator."
                        if self.reason == "cancelled"
                        else "Experiment deadline reached.",
                    )
                if failure:
                    job.code, job.message = failure
                    job.state = "cancelled" if job.code == "cancelled" else "failed"
                else:
                    job.state = "completed"
                    job.result = result


def call(fn, *args):
    try:
        return fn(*args)
    except SandboxError as exc:
        return JSONResponse({"code": exc.code, "message": exc.message}, status_code=exc.status)
    except Exception:
        return JSONResponse(
            {"code": "failed", "message": "Experiment unavailable."}, status_code=503
        )


@router.post("/candidates", response_model=list[Candidate])
def suggest(request: Request, body: Selection):
    return call(request.app.state.experiments.suggest, body)


@router.post("", response_model=Status, status_code=202)
def start(request: Request, body: Run):
    return call(request.app.state.experiments.start, body)


@router.get("/{key}", response_model=Status)
def status(request: Request, key: UUID):
    return call(request.app.state.experiments.status, str(key))


@router.post("/{key}/cancel", response_model=Status)
def cancel(request: Request, key: UUID):
    return call(request.app.state.experiments.status, str(key), "cancelled")
