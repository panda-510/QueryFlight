"""Process-local closed-loop HTTP benchmarking. No SQL instrumentation."""

import asyncio
import math
import platform
import re
import time
from collections import Counter
from contextlib import AsyncExitStack
from statistics import fmean
from uuid import UUID, uuid4

import httpx
from fastapi import APIRouter, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute

from app import grants
from app.http_target import (
    LIMITS,
    METHODS,
    SEQUENCE,
    WRITES,
    Input,
    Invalid,
    Workload,
    authorize,
    check,
)
from app.regression import HTTP_METHOD, LARGE_METHOD

SEQUENCE_BYTES = SEQUENCE.encode("ascii")


def latency(samples):
    if not samples:
        return None
    ordered = sorted(samples)
    return {
        "min": ordered[0],
        "max": ordered[-1],
        "mean": fmean(ordered),
        **{f"p{n}": ordered[math.ceil(len(ordered) * n / 100) - 1] for n in (50, 90, 95, 99)},
    }


class Distribution:
    """Exact small trials, fixed-range logarithmic histogram for large trials."""

    def __init__(self, approximate):
        self.exact = None if approximate else []
        self.bins = Counter()
        self.count = 0
        self.minimum = math.inf
        self.maximum = self.total = 0.0

    def record(self, ms):
        self.count += 1
        if self.exact is not None:
            self.exact.append(ms)
            return
        self.total += ms
        self.minimum = min(self.minimum, ms)
        self.maximum = max(self.maximum, ms)
        # 1 ns through > 4 hours. Keep even exceptional scheduler stalls bounded.
        index = min(1600, math.ceil(math.log(max(1, ms * 1e6), 1.02)))
        self.bins[index] += 1

    def snapshot(self):
        if self.exact is not None:
            return latency(self.exact)
        if not self.count:
            return None
        result = dict(min=self.minimum, max=self.maximum, mean=self.total / self.count)
        ranks = [99, 95, 90, 50]
        seen = 0
        for index, count in sorted(self.bins.items()):
            seen += count
            while ranks and seen * 100 >= self.count * ranks[-1]:
                result[f"p{ranks.pop()}"] = min(self.maximum, 1.02**index / 1e6)
            if not ranks:
                break
        return result


class Counts:
    def __init__(self, total):
        self.total = total
        self.started = self.cancelled = self.peak = self.live = self.size = 0
        self.approximate = total > 10000
        self.samples = Distribution(self.approximate)
        self.success = Distribution(self.approximate)
        self.failure = Distribution(self.approximate)
        self.retry_after = 0
        self.errors = Counter()
        self.statuses = Counter()
        self.windows = {}
        self.begin = self.end = None

    def window(self, now):
        second = int(now - self.begin)
        # In-flight count is constant between start/finish events.
        if second in self.windows:
            return self.windows[second]
        first = max(0, second - 119)
        while self.windows and next(iter(self.windows)) < first:
            del self.windows[next(iter(self.windows))]
        for index in range(max(first, next(reversed(self.windows), -1) + 1), second + 1):
            self.windows[index] = dict(
                second=index,
                peak=self.live,
                success=0,
                failed=0,
                samples=Distribution(self.approximate),
            )
        return self.windows[second]

    def start(self, now):
        w = self.window(now)
        self.started += 1
        self.live += 1
        self.peak = max(self.peak, self.live)
        w["peak"] = max(w["peak"], self.live)

    def finish(self, start, error, status, size):
        now = time.monotonic()
        w = self.window(now)
        self.live -= 1
        self.size += size
        if status:
            self.statuses[str(status)] += 1
        if error == "cancelled":
            self.cancelled += 1
            return
        if error:
            self.errors[error] += 1
        ms = (now - start) * 1000
        self.samples.record(ms)
        (self.failure if error else self.success).record(ms)
        w["samples"].record(ms)
        w["failed" if error else "success"] += 1

    def snapshot(self):
        elapsed = (self.end or time.monotonic()) - self.begin if self.begin is not None else 0
        if self.begin is not None:
            self.window(self.begin + elapsed)
        done = self.samples.count
        failures = sum(self.errors.values())
        series = []
        for second, w in self.windows.items():
            duration = min(1.0, elapsed - second)
            if duration <= 0:
                continue
            n = w["success"] + w["failed"]
            series.append(
                dict(
                    second=second,
                    duration=duration,
                    rps=n / duration,
                    success_rps=w["success"] / duration,
                    failed_rps=w["failed"] / duration,
                    peak=w["peak"],
                    count=n,
                    latency_ms=w["samples"].snapshot(),
                )
            )
        return dict(
            scheduled=self.total,
            started=self.started,
            completed=done,
            never_started=self.total - self.started,
            successful=done - failures,
            failed=failures,
            cancelled=self.cancelled,
            in_flight=self.live,
            peak=self.peak,
            bytes_received=self.size,
            statuses=dict(self.statuses),
            errors=dict(self.errors),
            timeouts=self.errors["timeout"],
            network_errors=self.errors["network"],
            elapsed=elapsed,
            latency_ms=self.samples.snapshot(),
            successful_latency_ms=self.success.snapshot(),
            failed_latency_ms=self.failure.snapshot(),
            approximate_percentiles=self.approximate,
            rate_limited=self.statuses["429"],
            retry_after_responses=self.retry_after,
            goodput=(done - failures) / elapsed if elapsed else None,
            failed_rps=failures / elapsed if elapsed else None,
            rps=done / elapsed if elapsed else None,
            error_rate=failures / done if done else None,
            series=series,
            small_sample=done < 100,
        )


def requires_confirmation(body):
    return body.endpoint.method in WRITES or body.requests + body.warmup >= 1000


def public_plan(body):
    e = body.endpoint
    return dict(
        **body.model_dump(exclude={"endpoint"}),
        endpoint_id=e.id,
        method=e.method,
        expected=e.expected,
        timeout=e.timeout,
        content_type=e.content_type,
        auth=e.auth.kind,
        endpoint_version=e.version,
        confirmation_required=requires_confirmation(body),
        private_inputs="Re-enter URL, parameters, headers, body and credentials privately.",
    )


class Job:
    def __init__(self, key, body):
        self.plan = public_plan(body)
        self.id = key
        self.state = "validating"
        self.reason = None
        self.workers = []
        self.task = None
        self.start = time.monotonic()
        self.end = None
        self.measured = Counts(body.requests)
        self.warmup = Counts(body.warmup)

    def snapshot(self):
        return dict(
            version="qf-http-1",
            id=self.id,
            state=self.state,
            reason=self.reason,
            plan=self.plan,
            elapsed=(self.end or time.monotonic()) - self.start,
            measured=self.measured.snapshot(),
            warmup=self.warmup.snapshot(),
            runtime=dict(python=platform.python_version(), httpx=httpx.__version__),
            methodology=LARGE_METHOD if self.measured.approximate else HTTP_METHOD,
            limitations="Small samples make tail percentiles unstable. No SQL attribution or "
            "database isolation. Cancellation cannot undo requests.",
        )

    def cancel(self):
        if self.end is None and not self.reason:
            self.reason = "operator"
            self.state = "cancelling"
            for task in self.workers:
                task.cancel()

    async def send(self, pool, target, e, counts):
        started = time.monotonic()
        counts.start(started)
        status = error = None
        size = 0
        try:
            async with asyncio.timeout(e.timeout):
                # Both counters are updated synchronously before the first await.
                content = target.content
                if content and SEQUENCE_BYTES in content:
                    ordinal = self.warmup.started + self.measured.started
                    content = content.replace(SEQUENCE_BYTES, str(ordinal).encode("ascii"))
                request = httpx.Request(
                    e.method,
                    target.url,
                    headers=target.headers,
                    content=content,
                    extensions={
                        "sni_hostname": target.host,
                        "timeout": dict.fromkeys(("connect", "read", "write", "pool"), e.timeout),
                    },
                )
                response = await pool.handle_async_request(request)
                try:
                    status = response.status_code
                    if status == 429 and "retry-after" in response.headers:
                        counts.retry_after += 1
                    if (
                        sum(len(k) + len(v) + 4 for k, v in response.headers.raw)
                        > LIMITS["header_bytes"]
                    ):
                        error = "headers"
                    elif response.headers.get("content-encoding", "identity").lower() != "identity":
                        error = "encoding"
                    else:
                        async for chunk in response.aiter_raw():
                            size += len(chunk)
                            if size > LIMITS["response_bytes"]:
                                error = "oversize"
                                break
                        if not error and (status == 429 or status not in e.expected):
                            error = "http"
                finally:
                    await response.aclose()
        except asyncio.CancelledError:
            error = "cancelled"
            raise
        except (TimeoutError, httpx.TimeoutException):
            error = "timeout"
        except httpx.HTTPError:
            error = "network"
        except Exception:
            error = "internal"
            raise
        finally:
            counts.finish(started, error, status, size)

    async def phase(self, pools, target, body, counts):
        counts.begin = time.monotonic()
        gate = asyncio.Lock()

        async def worker(pool):
            while not self.reason and counts.started < counts.total:
                async with gate:
                    if self.reason or counts.started >= counts.total:
                        return
                    if body.rate:
                        await asyncio.sleep(max(0, self.next_start - time.monotonic()))
                        self.next_start = time.monotonic() + 1 / body.rate
                    if self.reason:
                        return
                # No await between admission and the started counter.
                await self.send(pool, target, body.endpoint, counts)

        try:
            async with asyncio.TaskGroup() as group:
                self.workers = [group.create_task(worker(pool)) for pool in pools[: counts.total]]
        finally:
            self.workers = []
            counts.end = time.monotonic()

    async def run(self, manager, body, target):
        try:
            async with asyncio.timeout(body.seconds):
                # Shared HTTP/1.1 pool assignments can contend for the same
                # connection lock. Keep one reusable transport per worker.
                tls = httpx.create_ssl_context(trust_env=False)
                limits = httpx.Limits(max_connections=1, max_keepalive_connections=1)
                async with AsyncExitStack() as stack:
                    pools = [
                        await stack.enter_async_context(
                            httpx.AsyncHTTPTransport(
                                verify=tls, limits=limits, trust_env=False, retries=0
                            )
                        )
                        for _ in range(min(body.concurrency, max(body.requests, body.warmup)))
                    ]
                    self.next_start = time.monotonic()
                    if body.warmup and not self.reason:
                        self.state = "warming up"
                        await self.phase(pools, target, body, self.warmup)
                    if not self.reason:
                        self.state = "running"
                        await self.phase(pools, target, body, self.measured)
        except TimeoutError:
            self.reason = "deadline"
        except asyncio.CancelledError:
            self.reason = "shutdown"
            raise
        except Exception:
            self.reason = "worker failure"
        finally:
            self.state = (
                "cancelled"
                if self.reason in ("operator", "shutdown")
                else "failed"
                if self.reason
                else "completed"
            )
            self.end = time.monotonic()
            manager.lifecycle.release()


class Confirm(Input):
    confirm: bool = False


class Benchmarks:
    def __init__(self, manager):
        self.manager = manager
        self.engine = None
        self.saved: dict[str, str] = {}
        self.stale: set[str] = set()
        self.damaged: set[str] = set()
        self.targets = {}
        self.target_answers: dict[str, frozenset[str]] = {}
        self.pending = None
        self.job = None
        self.expiry = None
        self.validating = False

    async def validate_saved(self, origin, host, port, addresses):
        if origin not in self.saved:
            return
        from app.onboarding import checked_addresses

        check(
            origin not in self.stale, "Saved approval expired. Revoke and inspect the origin again."
        )
        try:
            check(
                addresses == self.target_answers[origin],
                "DNS answers changed. Revoke and inspect the origin again.",
            )
            await checked_addresses(host, port, resolved=addresses)
        except Invalid:
            grants.expire(self, origin)
            raise

    async def validate(self, e):
        check(not self.validating, "Target validation busy.")
        self.validating = True
        try:
            target = await authorize(e, self.targets, self.validate_saved)
            if target.origin not in self.saved and (
                target.origin in self.targets or len(target.addresses) > 1
            ):
                from app.onboarding import checked_addresses

                port = target.url.port or (443 if target.url.scheme == "https" else 80)
                await checked_addresses(target.host, port, resolved=target.addresses)
            if target.origin in self.targets:
                check(
                    target.addresses == self.target_answers.get(target.origin),
                    "DNS answers changed. Revoke and inspect the origin again.",
                )
            return target
        finally:
            self.validating = False

    async def preview(self, body):
        target = await self.validate(body.endpoint)
        key = str(uuid4())
        self.pending = (key, body, target.ip, target.addresses, time.monotonic() + 120)
        if self.expiry:
            self.expiry.cancel()
        self.expiry = asyncio.get_running_loop().call_later(120, setattr, self, "pending", None)
        return dict(id=key, eligible=True, origin=target.origin, **public_plan(body))

    async def start(self, key, confirm):
        check(self.pending and self.pending[0] == key, "Preview again. Plan expired or replaced.")
        pending = self.pending
        _, body, ip, addresses, expiry = pending
        check(
            not requires_confirmation(body) or confirm.confirm,
            "Confirm possible changes or high request volume on the target application.",
        )
        target = await self.validate(body.endpoint)
        check(
            self.pending is pending
            and expiry > time.monotonic()
            and target.ip == ip
            and target.addresses == addresses,
            "Target or plan changed. Preview again.",
        )
        check(
            self.manager.lifecycle.acquire(False), "Benchmark or sandbox operation already active."
        )
        try:
            self.pending = None
            self.expiry.cancel()
            self.job = Job(key, body)
            self.job.task = asyncio.create_task(self.job.run(self.manager, body, target))
        except Exception:
            self.manager.lifecycle.release()
            raise
        return self.job.snapshot()

    def get(self, key):
        check(
            self.job and self.job.id == key, "Result unavailable. Only the latest run is retained."
        )
        return self.job

    async def shutdown(self):
        if self.expiry:
            self.expiry.cancel()
        self.pending = None
        if self.job and not self.job.end:
            self.job.cancel()
            await self.job.task


class LocalRoute(APIRoute):
    max_bytes = 65536

    def get_route_handler(self):
        handler = super().get_route_handler()

        async def handle(request):
            host = request.headers.get("host", "")
            origin = request.headers.get("origin")

            def failure(message, status):
                return JSONResponse(
                    {"message": message}, status_code=status, headers={"Cache-Control": "no-store"}
                )

            if (
                not re.fullmatch(r"(localhost|127\.0\.0\.1|\[::1\])(:[0-9]{1,5})?", host)
                or (origin and origin != f"{request.url.scheme}://{host}")
                or request.headers.get("sec-fetch-site", "same-origin")
                not in ("same-origin", "none")
            ):
                return failure("Use the local QueryFlight origin.", 403)
            if request.method == "POST":
                length = request.headers.get("content-length", "")
                if request.headers.get("x-queryflight") != "1":
                    return failure("Local action header required.", 403)
                if (
                    not length.isdecimal()
                    or len(length) > len(str(self.max_bytes))
                    or int(length) > self.max_bytes
                    or "transfer-encoding" in request.headers
                ):
                    return failure(f"Use fixed JSON up to {self.max_bytes // 1024} KiB.", 413)
                if (
                    int(length)
                    and request.headers.get("content-type", "").split(";")[0] != "application/json"
                ):
                    return failure("Use JSON.", 415)
            try:
                response = await handler(request)
                response.headers["Cache-Control"] = "no-store"
                return response
            except Invalid as exc:
                return failure(str(exc), 409)
            except (RequestValidationError, ValueError, RecursionError):
                return failure(
                    "Check endpoint fields, status codes, count, timeout and concurrency.", 422
                )

        return handle


router = APIRouter(prefix="/api/benchmarks", route_class=LocalRoute, tags=["API benchmarks"])


@router.get("/capabilities")
async def capabilities():
    return dict(limits=LIMITS, methods=METHODS)


@router.post("/preview")
async def preview(request: Request, body: Workload):
    return await request.app.state.benchmarks.preview(body)


@router.post("/{key}/start", status_code=202)
async def start(request: Request, key: UUID, body: Confirm):
    return await request.app.state.benchmarks.start(str(key), body)


@router.get("/{key}")
async def status(request: Request, key: UUID):
    return request.app.state.benchmarks.get(str(key)).snapshot()


@router.post("/{key}/cancel")
async def cancel(request: Request, key: UUID):
    job = request.app.state.benchmarks.get(str(key))
    job.cancel()
    return job.snapshot()


@router.get("/{key}/export")
async def export(request: Request, key: UUID):
    return JSONResponse(
        await status(request, key),
        headers={"Content-Disposition": f'attachment; filename="http-{key}.json"'},
    )
