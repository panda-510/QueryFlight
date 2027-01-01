"""Sequential synthetic scale trials under one sandbox lifecycle permit."""

import hashlib
import json
import threading
import time
from copy import deepcopy
from statistics import median
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from psycopg import sql
from pydantic import BaseModel, ConfigDict, Field, StrictInt
from sqlglot import exp

from app import experiments as ex
from app import generation as g
from app.analysis.parser import parse_sql
from app.index_candidates import Name, Run, Selection, analyze
from app.sandbox import SandboxError

router = APIRouter(prefix="/api/simulations", tags=["Scale Lab"], route_class=ex.ExperimentRoute)
LIMITS = dict(
    scales=[1000, 10000, 100000, 1000000],
    max_rows=1111000,
    max_executions=64,
    seconds=900,
    bytes=524288,
    active=1,
    results=1,
    per_scale=g.MAX,
)
WARNINGS = [
    "Sequential warm-cache SQL measurements only. Index construction can warm buffers.",
    "Reproducible independent datasets. Selectivity can vary. No production prediction.",
    "Soft storage allowance. Only the last dataset remains. Export before the next run.",
    "Literal values remain private. Re-enter the original parameters to reproduce.",
]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Key(Input):
    table: Name
    columns: list[Name] = Field(min_length=1, max_length=3)


class Config(Input):
    sandbox_id: UUID
    sql: str = Field(min_length=1, max_length=8000)
    primary: Name
    scales: list[dict[Name, StrictInt]] = Field(min_length=2, max_length=4)
    seed: StrictInt = Field(ge=0, le=2147483647)
    distribution: Literal["uniform", "skewed"]
    candidate: Key | None = None
    warmups: StrictInt = Field(default=1, ge=1, le=2)
    repetitions: StrictInt = Field(default=3, ge=3, le=7)

    def selection(self, dataset):
        fields = dict(sandbox_id=self.sandbox_id, dataset_id=dataset, sql=self.sql)
        return (
            Run(**fields, **self.candidate.model_dump()) if self.candidate else Selection(**fields)
        )

    def generation(self, counts):
        return g.Config(counts=counts, seed=self.seed, distribution=self.distribution)


class Confirmation(Input):
    replace: UUID | None = None


def require(ok, message):
    if not ok:
        raise SandboxError("simulation_invalid", message, 409)


def budget(cfg):
    require(cfg.repetitions in (3, 5, 7), "Use 3, 5 or 7 measured samples.")
    targets = [counts.get(cfg.primary, 0) for counts in cfg.scales]
    require(
        targets == sorted(set(targets)) and all(n in LIMITS["scales"] for n in targets),
        "Use distinct ascending primary presets.",
    )
    require(
        all(0 < sum(c.values()) <= g.MAX and all(v > 0 for v in c.values()) for c in cfg.scales),
        "Each scale requires positive counts and at most one million aggregate rows.",
    )
    rows = sum(sum(c.values()) for c in cfg.scales)
    executions = (
        len(targets)
        * (cfg.warmups + cfg.repetitions + int(bool(cfg.candidate)))
        * (2 if cfg.candidate else 1)
    )
    require(
        rows <= LIMITS["max_rows"] and executions <= LIMITS["max_executions"],
        "Reduce counts or repetitions to fit the total simulation budget.",
    )
    return rows, executions


def environment(c):
    settings = c.exec_driver_sql(
        "SELECT name,setting,unit FROM pg_settings WHERE name IN "
        "('server_version','work_mem','shared_buffers','max_parallel_workers_per_gather',"
        "'statement_timeout','lock_timeout','temp_file_limit','random_page_cost','jit')"
    ).all()
    return {
        key: value + (" × " if unit and unit[0].isdigit() else "") + (unit or "")
        for key, value, unit in settings
    }


def preview(manager, cfg):
    rows, executions = budget(cfg)
    sid = str(cfg.sandbox_id)
    with g.target(manager, sid) as (c, tables, info):
        require(
            info["state"] in ("empty", "ready"), "Resolve the dataset in Performance Lab first."
        )
        old = info.get("id")
        selection = cfg.selection(old or uuid4())
        query, choices = ex.validate(selection, tables, info) if old else analyze(selection, tables)
        require(
            cfg.primary in {ref.name for ref in parse_sql(cfg.sql).find_all(exp.Table)},
            "The query must reference the primary table.",
        )
        cur = c.connection.driver_connection.cursor()
        actual = g.counts(cur, tables)
        require(
            actual == info["actual"] if old else not any(actual.values()), "Unexpected records."
        )
        scales = []
        for counts in cfg.scales:
            p = g.plan(tables, cfg.generation(counts), manager.settings)
            extra = (4 * p["heap"] + 16 * g.MIB if cfg.candidate else 0) + 64 * g.MIB
            require(p["estimate"] + extra <= p["budget"], "Scale exceeds combined storage budget.")
            scales.append(
                dict(
                    requested=counts[cfg.primary],
                    counts=counts,
                    total=p["total"],
                    estimate=p["estimate"] + extra,
                )
            )
        peak = max(s["estimate"] for s in scales)
        available = g.space()
        require(available >= p["reserve"] + peak, "Insufficient free space above reserve.")
        env = environment(c)
        reader = sql.Identifier("qfp_" + uuid4().hex)
        cur.execute("SET LOCAL search_path=pg_catalog")
        cur.execute("SET LOCAL log_min_error_statement='panic'")
        cur.execute("SET LOCAL log_min_messages='panic'")
        ex.prepare_roles(cur, tables, tables[0], reader, None)
        cur.execute(sql.SQL("SET LOCAL ROLE {}").format(reader))
        # Type resolution before clearing. No ANALYZE or query execution here.
        cur.execute("EXPLAIN " + query.statement, query.parameters, prepare=False)
        c.rollback()
    return dict(
        sandbox_id=sid,
        replace=old,
        previous_counts=actual,
        primary=cfg.primary,
        schema_hash=g.digest(tables),
        generator=g.VERSION,
        seed=cfg.seed,
        distribution=cfg.distribution,
        query=query.statement,
        query_fingerprint=hashlib.sha256(query.statement.encode()).hexdigest(),
        parameters={key: type(v).__name__ for key, v in query.parameters.items()},
        candidate=choices[0].model_dump() if cfg.candidate else None,
        suggestions=[item.model_dump() for item in choices],
        scales=scales,
        total=rows,
        warmups=cfg.warmups,
        repetitions=cfg.repetitions,
        executions=executions,
        peak=peak,
        cumulative_estimate=sum(item["estimate"] for item in scales),
        generation_seconds=p["seconds"],
        trial_seconds=ex.SECONDS,
        available=available,
        reserve=p["reserve"],
        budget=p["budget"],
        environment=env,
        limits=LIMITS,
        warnings=WARNINGS,
    )


def statistics(profile):
    samples = profile.samples
    return dict(
        **profile.model_dump(),
        minimum=min(samples),
        maximum=max(samples),
        count=len(samples),
        mad=median(abs(v - profile.execution) for v in samples),
        rows=profile.nodes[0].actual,
    )


class Trial(ex.Experiments):
    """Day 10 runner with bounded repetitions and a separate result-set check."""

    def __init__(self, manager, cfg, dataset):
        super().__init__(manager)
        self.cfg = cfg
        self.current = ex.Status(id=str(uuid4()), dataset_id=dataset)
        self.signature = None
        self.iteration = 0

    def profile(self, cur, query, name):
        self.iteration = 0

        def tick():
            self.checkpoint()
            self.iteration += 1

        profile = ex.measure(cur, query, name, tick, self.cfg.warmups, self.cfg.repetitions)
        if self.cfg.candidate:
            self.checkpoint("verifying")
            signature = cur.execute(
                "SELECT count(*),sum(hashtextextended(row_to_json(q)::text,0)::numeric) "
                "FROM (" + query.statement + ") AS q",
                query.parameters,
                prepare=False,
            ).fetchone()
            require(
                signature[0] == profile.nodes[0].actual
                and (self.signature is None or self.signature == signature),
                "Result checks differ. Use deterministic ordering and projections.",
            )
            self.signature = signature
        return profile


def measurement(job):
    result = job.result
    if isinstance(result, ex.Profile):
        return dict(baseline=statistics(result), outcome="baseline only", equivalent=None)
    return dict(
        **result.model_dump(exclude={"baseline", "experimental"}),
        baseline=statistics(result.baseline),
        experimental=statistics(result.experimental),
        equivalent=True,
    )


class Simulations:
    def __init__(self, manager):
        self.manager = manager
        self.lock = threading.Lock()
        self.pending = None
        self.report = None
        self.worker = None
        self.child = None
        self.reason = None

    def acquire(self):
        require(self.manager.lifecycle.acquire(False), "Sandbox lifecycle busy.")

    def plan(self, cfg):
        self.acquire()
        try:
            value = dict(id=str(uuid4()), **preview(self.manager, cfg))
            with self.lock:
                self.pending = (cfg, value)
            return value
        finally:
            self.manager.lifecycle.release()

    def start(self, key, confirmation):
        self.acquire()
        try:
            with self.lock:
                require(
                    self.pending and self.pending[1]["id"] == key,
                    "Preview the current configuration.",
                )
                cfg, plan = self.pending
                require(
                    (str(confirmation.replace) if confirmation.replace else None)
                    == plan["replace"],
                    "Confirm the exact dataset to replace.",
                )
                self.pending = None
                self.reason = None
                self.started = time.monotonic()
                self.report = dict(
                    version="qf-scale-1",
                    plan=plan,
                    state="validating",
                    results=[],
                    elapsed=0,
                    current=None,
                    cleanup=None,
                    error=None,
                )
                self.worker = threading.Thread(target=self.run, args=(cfg, plan), daemon=True)
                try:
                    self.worker.start()
                except Exception:
                    self.worker = None
                    self.report = None
                    raise
                return deepcopy(self.report)
        except Exception:
            self.manager.lifecycle.release()
            raise

    def active_id(self, sid):
        with self.lock:
            if self.worker and self.report["plan"]["sandbox_id"] == sid:
                return self.report["plan"]["id"]
            return None

    def status(self, key, cancel=None):
        with self.lock:
            r = self.report
            if not r or r["plan"]["id"] != key:
                raise SandboxError("missing", "Result unavailable.", 404)
            if self.worker:
                if cancel and not self.reason:
                    self.reason = cancel
                    if isinstance(self.child, g.Jobs):
                        self.child.stop.set()
                    elif isinstance(self.child, Trial):
                        self.child.status(self.child.current.id, cancel)
                r["elapsed"] = time.monotonic() - self.started
            value = deepcopy(r)
            if isinstance(self.child, g.Jobs):
                with self.child.lock:
                    value["generated"] = (self.child.progress or {}).get("completed", 0)
            elif isinstance(self.child, Trial):
                value.update(
                    state=self.child.status(self.child.current.id).phase,
                    iteration=self.child.iteration,
                )
            if self.reason and self.worker:
                value["state"] = "cancelling"
            return value

    def shutdown(self):
        with self.lock:
            worker = self.worker
            key = self.report["plan"]["id"] if worker else None
        if worker:
            self.status(key, "cancelled")
            worker.join(timeout=10)

    def stage(self, state, child=None, **fields):
        with self.lock:
            require(not self.reason, "Simulation stopped.")
            self.report.update(state=state, **fields)
            self.child = child

    def scale(self, cfg, plan, scale, previous):
        sid = plan["sandbox_id"]
        self.stage("validating", current=scale["requested"], cleanup=None)
        with g.target(self.manager, sid) as (c, tables, info):
            require(
                g.digest(tables) == plan["schema_hash"]
                and environment(c) == plan["environment"]
                and info.get("id") == previous
                and info["state"] == ("ready" if previous else "empty"),
                "Workspace changed. Preview again.",
            )
            require(g.space() >= scale["estimate"] + plan["reserve"], "Storage threshold reached.")
        generator = g.Jobs(self.manager)
        if previous:
            self.stage("clearing")
            generator.prepare_locked(sid, clear=previous)
        self.stage("generating", generator)
        job = generator.prepare_locked(sid, cfg.generation(scale["counts"]), start=True)
        with generator.lock:
            generator.progress = job.copy()
        generator.populate_locked(job)
        self.stage("verifying")
        info = generator.status(sid)
        require(
            info["state"] == "ready"
            and info["id"] == job["id"]
            and info["verified"]
            and info["actual"] == scale["counts"]
            and info["schema_hash"] == plan["schema_hash"],
            "Generation incomplete. Inspect the dataset in Performance Lab.",
        )
        trial = Trial(self.manager, cfg, info["id"])
        self.stage("baseline", trial)
        trial.run_locked(cfg.selection(info["id"]))
        outcome = trial.current
        with self.lock:
            self.child = None
            self.report["cleanup"] = outcome.cleanup
        if outcome.code == "cleanup":
            raise SandboxError("cleanup", "Rollback unverified. Inspect the sandbox before reuse.")
        require(
            outcome.state == "completed" and outcome.cleanup, outcome.message or "Benchmark failed."
        )
        entry = dict(
            requested=scale["requested"],
            dataset={
                k: info[k]
                for k in (
                    "id",
                    "actual",
                    "total",
                    "postgres",
                    "elapsed",
                    "database_bytes",
                    "schema_hash",
                    "verified",
                )
            },
            cleanup=True,
            **measurement(outcome),
        )
        with self.lock:
            results = self.report["results"]
            if results:
                last = results[-1]["baseline"]
                entry["change_ms"] = entry["baseline"]["execution"] - last["execution"]
                entry["plan_changed"] = [n["kind"] for n in last["nodes"]] != [
                    n["kind"] for n in entry["baseline"]["nodes"]
                ]
            require(
                len(json.dumps(self.report)) + len(json.dumps(entry)) + 2048 < LIMITS["bytes"],
                "Result size limit reached.",
            )
            results.append(entry)
        return info["id"]

    def expire(self, key):
        try:
            self.status(key, "timeout")
        except SandboxError:
            pass

    def run(self, cfg, plan):
        timer = threading.Timer(LIMITS["seconds"], self.expire, args=(plan["id"],))
        state, error = "completed", None
        try:
            timer.start()
            current = preview(self.manager, cfg)
            require(
                all(plan[k] == v for k, v in current.items() if k != "available"),
                "Plan changed. Preview again.",
            )
            previous = plan["replace"]
            for scale in plan["scales"]:
                previous = self.scale(cfg, plan, scale, previous)
        except SandboxError as exc:
            state = "recovery required" if exc.code == "cleanup" else "failed"
            error = exc.message
        except Exception:
            state, error = (
                "recovery required",
                "Inspect sandbox identity and dataset in Performance Lab.",
            )
        finally:
            timer.cancel()
            with self.lock:
                if self.reason and state != "recovery required":
                    state = "cancelled" if self.reason == "cancelled" else "failed"
                    error = (
                        "Stopped. Inspect the last dataset before reuse."
                        if state == "cancelled"
                        else "Simulation timeout."
                    )
                self.report.update(
                    state=state, error=error, elapsed=time.monotonic() - self.started
                )
                self.child = self.worker = None
                self.manager.lifecycle.release()


@router.get("/capabilities")
def capabilities():
    return LIMITS


@router.post("/preview")
def plan(request: Request, body: Config):
    try:
        return request.app.state.simulations.plan(body)
    except SandboxError as exc:
        return JSONResponse({"code": exc.code, "message": exc.message}, status_code=exc.status)
    except Exception:
        return JSONResponse(
            {
                "code": "preview_failed",
                "message": "Check SELECT types and sandbox availability. No replacement started.",
            },
            status_code=422,
        )


@router.post("/{key}/start", status_code=202)
def start(request: Request, key: UUID, body: Confirmation):
    return ex.call(request.app.state.simulations.start, str(key), body)


@router.get("/{key}")
def status(request: Request, key: UUID):
    data = ex.call(request.app.state.simulations.status, str(key))
    if isinstance(data, JSONResponse):
        return data
    return JSONResponse(data, headers={"Cache-Control": "no-store"})


@router.post("/{key}/cancel")
def cancel(request: Request, key: UUID):
    return ex.call(request.app.state.simulations.status, str(key), "cancelled")


@router.get("/{key}/export")
def export(request: Request, key: UUID):
    data = ex.call(request.app.state.simulations.status, str(key))
    if isinstance(data, JSONResponse):
        return data
    return JSONResponse(
        data,
        headers={
            "Content-Disposition": f'attachment; filename="scale-{key}.json"',
            "Cache-Control": "no-store",
        },
    )
