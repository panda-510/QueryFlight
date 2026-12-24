"""Deterministic sandbox fixtures. No source engine is accepted here."""

import hashlib
import json
import os
import re
import threading
import time
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path
from typing import Literal
from uuid import UUID, uuid4

from psycopg import sql
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text

from app.sandbox import SandboxError, _token_hash, extract_schema, verify_sandbox_service

VERSION = "qf-1"
BATCH = 2000
MAX = 1_000_000
MIB = 1024**2


class Config(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    counts: dict[str, int] = Field(min_length=1, max_length=20)
    seed: int = Field(ge=0, le=2147483647)
    distribution: Literal["uniform", "skewed"]


def check(ok, message):
    if not ok:
        raise SandboxError("dataset_invalid", message, 409)


def digest(tables):
    return hashlib.sha256(
        json.dumps([t.model_dump() for t in tables], sort_keys=True).encode()
    ).hexdigest()


def domain(col):
    t = col.data_type
    nums = list(map(int, re.findall(r"\d+", t)))
    if t.startswith("numeric"):
        return 10 ** nums[0] - 1
    if t.startswith("character") and nums:
        return 36 ** min(nums[0], 6)
    return {"smallint": 32767, "boolean": 2, "date": 3650}.get(t, MAX)


def plan(tables, cfg, settings):
    by = {t.name: t for t in tables}
    check(all(t.columns for t in tables), "Empty tables without columns are unsupported.")
    counts = cfg.counts
    check(
        set(counts) == set(by)
        and all(0 < n <= MAX for n in counts.values())
        and sum(counts.values()) <= MAX,
        "Set positive counts for every table within one million total rows.",
    )
    order = []
    keys = {}
    links = {}
    heap = index = 0
    for t in tables:
        name = t.name
        check(
            len(t.columns) <= 64 and t.schema_name not in ("qf_internal", "qf_control"),
            "Unsupported schema or column count.",
        )
        unique = [c.columns for c in t.constraints if c.kind in ("p", "u")] + [
            i.columns for i in t.indexes if i.unique
        ]
        keys[name] = {k for group in unique for k in group}
        links[name] = {}
        for c in t.constraints:
            if c.kind != "f":
                continue
            check(
                c.ref_table in by and c.ref_schema == t.schema_name,
                "Include every parent in the same schema.",
            )
            parent = {x.name: x for x in by[c.ref_table].columns}
            for k, r in zip(c.columns, c.ref_columns, strict=True):
                col = next(x for x in t.columns if x.name == k)
                check(
                    k not in links[name]
                    and not col.identity
                    and col.data_type == parent[r].data_type,
                    "Use non-overlapping foreign keys with matching types and no child identity.",
                )
                links[name][k] = (c.ref_table, r, any(x in keys[name] for x in c.columns))
                if links[name][k][2]:
                    check(
                        counts[name] <= counts[c.ref_table],
                        "Unique foreign keys need at least as many parents.",
                    )
        for col in t.columns:
            if col.name in keys[name] or col.identity:
                check(
                    counts[name] <= domain(col),
                    "Unique or identity column has too few distinct values. Reduce rows.",
                )
        width = 96 + sum(
            80 if x.data_type.startswith(("text", "character")) else 64 for x in t.columns
        )
        heap += counts[name] * width
        index += counts[name] * (width + 64) * (len(t.indexes) + len(unique))
    while len(order) < len(by):
        available = sorted(
            n for n in by if n not in order and all(p in order for p, _, _ in links[n].values())
        )
        check(available, "Cyclic dependencies cannot be generated. Recreate an acyclic sandbox.")
        order.extend(available)
    for mapping in links.values():
        for p, r, _ in mapping.values():
            check(r not in links[p], "Chained foreign keys on referenced columns are unsupported.")
    estimate = 4 * (heap + index) + 16 * MIB
    budget = settings.dataset_mib * MIB
    check(
        estimate <= budget,
        "Estimated tables, indexes and WAL allowance exceed budget. Reduce rows.",
    )
    result = dict(
        version=VERSION,
        schema_hash=digest(tables),
        **cfg.model_dump(),
        total=sum(counts.values()),
        order=order,
        columns={n: {x.name: x.data_type for x in by[n].columns} for n in order},
        foreign=links,
        unique={n: sorted(keys[n]) for n in order},
        heap=heap,
        index=index,
        estimate=estimate,
        budget=budget,
        reserve=settings.reserve_mib * MIB,
        batch=BATCH,
        seconds=settings.generation_seconds,
        warnings=[
            "Synthetic assumptions only. Unique components use distinct "
            "values. Storage limits are soft."
        ],
    )
    check(len(json.dumps(result).encode()) <= 131072, "Plan exceeds 128 KiB.")
    return json.loads(json.dumps(result))


def stream(table, col, seed, unique, skew):
    t = col.data_type
    name = col.name.lower()
    limit = domain(col)
    offset = int.from_bytes(
        hashlib.sha256(f"{seed}:{table}:{col.name}".encode()).digest()[:8], "big"
    )
    nums = list(map(int, re.findall(r"\d+", t)))

    def value(i):
        if col.identity:
            return i + 1
        r = (offset + i * 2654435761) & 0xFFFFFFFF
        j = (
            (i + offset) % limit
            if unique
            else (0 if skew and r % 10 < 8 else (r >> 4) % min(limit, 1000))
        )
        if t == "boolean":
            return bool(j)
        if t == "uuid":
            return UUID(int=(offset << 64) + i)
        if t == "bytea":
            return j.to_bytes(4, "big")
        if t.startswith("numeric"):
            return f"{j + 1}e-{nums[1]}"
        if t == "date" or t.startswith("timestamp"):
            d = datetime(2020, 1, 1) + timedelta(seconds=j if unique and t != "date" else j * 86400)
            return d.date() if t == "date" else d
        if t.startswith(("text", "character")):
            size = nums[0] if nums else 64
            v = j
            out = ""
            while True:
                v, m = divmod(v, 36)
                out = "0123456789abcdefghijklmnopqrstuvwxyz"[m] + out
                if not v:
                    break
            if "email" in name:
                label = f"user{out}@example.test"
            elif "status" in name and not unique:
                label = ("new", "paid", "sent")[j % 3]
            elif "name" in name:
                label = f"Sample {out}"
            else:
                label = f"Item {out}"
            return label if len(label) <= size else out
        return j + 1

    return value


def generators(tables, p):
    result = {}
    for n in p["order"]:
        result[n] = {}
        for col in tables[n].columns:
            key = col.name
            link = p["foreign"][n].get(key)
            if link:
                parent, ref, distinct = link
                result[n][key] = reference(result[parent][ref], p["counts"][parent], distinct, p)
            else:
                result[n][key] = stream(
                    n, col, p["seed"], key in p["unique"][n], p["distribution"] == "skewed"
                )
    return result


def reference(fn, count, distinct, p):
    def get(i):
        if distinct:
            return fn(i)
        v = (i + p["seed"]) % count
        return fn(0 if p["distribution"] == "skewed" and (i + p["seed"]) % 10 < 8 else v)

    return get


def space():
    try:
        if " /sandbox-space ro," in Path("/proc/self/mountinfo").read_text():
            st = os.statvfs("/sandbox-space")
            return st.f_bavail * st.f_frsize
    except OSError:
        pass
    raise SandboxError(
        "space_unknown", "Cannot measure sandbox volume. Check the read-only Compose mount.", 503
    )


def storage(c, p, base):
    size = c.exec_driver_sql("SELECT pg_database_size(current_database())").scalar_one()
    free = space()
    check(
        free >= p["reserve"] + p["estimate"] and (not base or size - base <= p["budget"]),
        "Storage threshold reached. Free space or reduce rows.",
    )
    return dict(database_bytes=size, available=free)


@contextmanager
def target(manager, sid):
    manager._acquire_operation()
    try:
        control = manager._engine()
        try:
            with control.connect() as c:
                verify_sandbox_service(c, manager.settings)
                row = c.execute(
                    text(
                        "SELECT database_name,schema_name,report,token_hash FROM "
                        "qf_control.sandboxes WHERE sandbox_id=CAST(:id AS uuid) AND "
                        "state='ready'"
                    ),
                    dict(id=sid),
                ).one_or_none()
                check(
                    row
                    and row[3] == _token_hash(manager.settings)
                    and re.fullmatch("qf_sbx_[0-9a-f]{32}", row[0]),
                    "Ready owned sandbox required.",
                )
        finally:
            control.dispose()
        engine = manager._engine(row[0])
        try:
            with engine.connect() as c:
                marker = c.exec_driver_sql(
                    "SELECT sandbox_id,token,current_database(),current_user FROM "
                    "qf_internal.identity WHERE singleton"
                ).one()
                check(
                    str(marker[0]) == sid
                    and marker[1] == manager.settings.instance_token.get_secret_value()
                    and marker[2:] == (row[0], manager.settings.admin_username),
                    "Target identity mismatch.",
                )
                c.exec_driver_sql("SET TIME ZONE 'UTC'")
                fp, info = c.exec_driver_sql(
                    "SELECT fingerprint,info FROM qf_internal.dataset"
                ).one()
                tables = extract_schema(
                    c, row[1], row[2]["supported_tables"], "sandbox", manager.settings
                )
                check(
                    tables.report.can_create and digest(tables.tables) == fp,
                    "Schema changed. Recreate sandbox.",
                )
                disabled = c.execute(
                    text(
                        "SELECT EXISTS(SELECT FROM pg_trigger tr JOIN pg_class cl ON "
                        "cl.oid=tr.tgrelid JOIN pg_namespace ns ON ns.oid=cl.relnamespace "
                        "WHERE ns.nspname=:schema AND tr.tgenabled NOT IN ('O','A'))"
                    ),
                    {"schema": row[1]},
                ).scalar_one()
                check(not disabled, "Disabled triggers detected. Recreate sandbox.")
                yield c, tables.tables, info
        finally:
            engine.dispose()
    finally:
        manager.operations.release()


def save(c, info):
    c.execute(
        text("UPDATE qf_internal.dataset SET info=CAST(:info AS jsonb)"), {"info": json.dumps(info)}
    )


def relation(t):
    return sql.Identifier(t.schema_name, t.name)


def counts(cur, tables):
    return {
        t.name: cur.execute(sql.SQL("SELECT count(*) FROM ONLY {}").format(relation(t))).fetchone()[
            0
        ]
        for t in tables
    }


class Jobs:
    def __init__(self, manager):
        self.manager = manager
        self.lock = threading.Lock()
        self.progress = None
        self.stop = threading.Event()
        self.worker = None

    def status(self, sid):
        with self.lock:
            if self.progress and self.progress["sandbox_id"] == sid:
                return self.progress.copy()
            with target(self.manager, sid) as (_, tables, info):
                if info["state"] == "generating":
                    info["state"] = "recovery_required"
                return dict(
                    **info,
                    limits=dict(
                        max_rows=MAX,
                        batch=BATCH,
                        budget_mib=self.manager.settings.dataset_mib,
                        reserve_mib=self.manager.settings.reserve_mib,
                        seconds=self.manager.settings.generation_seconds,
                    ),
                    tables=[t.name for t in tables],
                )

    def cancel(self, sid, job):
        with self.lock:
            check(
                self.progress and self.progress["sandbox_id"] == sid and self.progress["id"] == job,
                "No matching active generation.",
            )
            self.stop.set()
            self.progress["state"] = "cancelling"
            return self.progress.copy()

    def action(self, sid, cfg=None, start=False, clear=None):
        m = self.manager
        check(m.lifecycle.acquire(False), "Sandbox lifecycle busy.")
        handed = False
        try:
            job = self.prepare_locked(sid, cfg, start, clear)
            if clear or not start:
                return job
            with self.lock:
                self.stop.clear()
                self.progress = job.copy()
                self.worker = threading.Thread(target=self.run, args=(job,), daemon=True)
                self.worker.start()
                handed = True
            return job
        finally:
            if not handed:
                m.lifecycle.release()

    def prepare_locked(self, sid, cfg=None, start=False, clear=None):
        """Caller holds the manager lifecycle permit through generation."""
        m = self.manager
        with target(m, sid) as (c, tables, info):
            cur = c.connection.driver_connection.cursor()
            actual = counts(cur, tables)
            if clear:
                check(
                    info.get("id") == clear
                    and info["state"] in ("ready", "generating", "cancelled", "failed"),
                    "Dataset changed. Refresh before clearing.",
                )
                check(
                    actual == info["actual"]
                    if info["state"] == "ready"
                    else not any(actual.values()),
                    "Unexpected rows. Inspect sandbox manually.",
                )
                cur.execute(
                    sql.SQL("TRUNCATE {} RESTART IDENTITY RESTRICT").format(
                        sql.SQL(",").join(sql.SQL("ONLY {}").format(relation(t)) for t in tables)
                    )
                )
                check(not any(counts(cur, tables).values()), "Clear verification failed.")
                save(c, {"state": "empty"})
                c.commit()
                return {"state": "empty"}
            check(
                info["state"] == "empty" and not any(actual.values()),
                "Clear the previous dataset first.",
            )
            p = plan(tables, cfg, m.settings)
            p.update(storage(c, p, 0))
            if not start:
                return p
            job = dict(
                id=str(uuid4()), sandbox_id=sid, state="generating", completed=0, elapsed=0, **p
            )
            save(c, job)
            c.commit()
        return job

    def run(self, p):
        try:
            self.populate_locked(p)
        finally:
            self.manager.lifecycle.release()

    def populate_locked(self, p):
        sid = p["sandbox_id"]
        started = time.monotonic()
        try:
            with target(self.manager, sid) as (c, tables, info):
                check(info == p and digest(tables) == p["schema_hash"], "Dataset changed.")
                cur = c.connection.driver_connection.cursor()
                cur.execute("SET LOCAL search_path=pg_catalog")
                check(
                    cur.execute("SHOW session_replication_role").fetchone()[0] == "origin",
                    "Constraint enforcement required.",
                )
                cur.execute("SET LOCAL transaction_timeout = '910s'")
                cur.execute(
                    sql.SQL("LOCK TABLE {} IN ACCESS EXCLUSIVE MODE").format(
                        sql.SQL(",").join(relation(t) for t in tables)
                    )
                )
                check(not any(counts(cur, tables).values()), "Unexpected records.")
                by = {t.name: t for t in tables}
                streams = generators(by, p)
                done = 0

                def checkpoint():
                    check(not self.stop.is_set(), "Cancelled.")
                    check(time.monotonic() - started < p["seconds"], "Generation timed out.")

                observations = storage(c, p, p["database_bytes"])
                for n in p["order"]:
                    t = by[n]
                    functions = list(streams[n].values())
                    for first in range(0, p["counts"][n], BATCH):
                        checkpoint()
                        end = min(first + BATCH, p["counts"][n])
                        cur.execute("SET LOCAL ROLE pg_write_all_data")
                        with cur.copy(sql.SQL("COPY {} FROM STDIN").format(relation(t))) as copy:
                            for i in range(first, end):
                                copy.write_row(tuple(fn(i) for fn in functions))
                        cur.execute("RESET ROLE")
                        done += end - first
                        if done % 10000 < BATCH or end == p["counts"][n]:
                            observations = storage(c, p, p["database_bytes"])
                        with self.lock:
                            self.progress.update(
                                current=n,
                                completed=done,
                                table_rows=end,
                                elapsed=time.monotonic() - started,
                                **observations,
                            )
                    for col in t.columns:
                        if col.identity:
                            cur.execute(
                                "SELECT setval(pg_get_serial_sequence(%s,%s),%s,true)",
                                (relation(t).as_string(cur), col.name, p["counts"][n]),
                            )
                            check(cur.fetchone()[0] == p["counts"][n], "Sequence reset failed.")
                checkpoint()
                with self.lock:
                    self.progress["state"] = "verifying"
                cur.execute("SET CONSTRAINTS ALL IMMEDIATE")
                actual = counts(cur, tables)
                check(actual == p["counts"], "Row verification failed.")
                for t in tables:
                    checkpoint()
                    cur.execute(sql.SQL("ANALYZE {}").format(relation(t)))
                result = dict(
                    p,
                    state="ready",
                    verified=True,
                    actual=actual,
                    completed=done,
                    postgres=cur.connection.info.server_version,
                    elapsed=time.monotonic() - started,
                )
                result.update(storage(c, p, p["database_bytes"]))
                with self.lock:
                    checkpoint()
                    save(c, result)
                    c.commit()
                    # Publish the durable result before allowing another cancellation.
                    self.progress = None
        except Exception as exc:
            try:
                with target(self.manager, sid) as (c, _, info):
                    if info["id"] == p["id"] and info["state"] == "generating":
                        save(
                            c,
                            dict(
                                p,
                                state="cancelled" if self.stop.is_set() else "failed",
                                error=str(exc)
                                if isinstance(exc, SandboxError)
                                else "Check constraints and storage, then clear.",
                            ),
                        )
                        c.commit()
            except Exception:
                # The durable marker signals recovery when the database returns.
                pass
        finally:
            with self.lock:
                self.progress = None
