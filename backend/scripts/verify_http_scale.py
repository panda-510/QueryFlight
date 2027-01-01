"""Run only against a private, ephemeral loopback fixture. One fresh process per size."""

import argparse
import asyncio
import json
import os
import platform
import resource
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace

from app.benchmarks import Benchmarks, Confirm
from app.http_target import Endpoint, Workload


def peak_bytes():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (
        1 if sys.platform == "darwin" else 1024
    )


async def fixture():
    connections = live = peak = received = 0

    async def handle(reader, writer):
        nonlocal connections, live, peak, received
        connections += 1
        live += 1
        peak = max(live, peak)
        try:
            while True:
                headers = await reader.readuntil(b"\r\n\r\n")
                if not headers.startswith(b"GET /ok HTTP/1.1\r\n"):
                    break
                received += 1
                writer.write(b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\nok")
                await writer.drain()
        except (asyncio.IncompleteReadError, ConnectionError):
            pass
        finally:
            writer.close()
            await writer.wait_closed()
            live -= 1

    async with await asyncio.start_server(handle, "127.0.0.1", 0) as server:
        print(server.sockets[0].getsockname()[1], flush=True)
        cpu = time.process_time()
        await asyncio.to_thread(sys.stdin.readline)
        for _ in range(100):
            if not live:
                break
            await asyncio.sleep(0.01)
        print(
            json.dumps(
                dict(
                    received=received,
                    connections=connections,
                    peak=peak,
                    live_after=live,
                    cpu_seconds=time.process_time() - cpu,
                    peak_bytes=peak_bytes(),
                )
            ),
            flush=True,
        )


async def measure(n, output, workers, timeout):
    proc = await asyncio.create_subprocess_exec(
        sys.executable, "-m", "scripts.verify_http_scale", "--fixture", stdin=-1, stdout=-1
    )
    try:
        port = int(await proc.stdout.readline())
        origin = f"http://127.0.0.1:{port}"
        os.environ["QF_API_TARGETS"] = origin + "=127.0.0.1"
        manager = SimpleNamespace(lifecycle=threading.BoundedSemaphore(1))
        service = Benchmarks(manager)
        body = Workload(
            endpoint=Endpoint(
                id="loopback-v1", name="Local fixture", url=origin + "/ok", timeout=timeout
            ),
            requests=n,
            concurrency=workers,
            seconds=3600,
        )
        plan = await service.preview(body)
        before = peak_bytes()
        cpu = time.process_time()
        await service.start(plan["id"], Confirm(confirm=True))
        job = service.job
        ticks = []
        while not job.task.done():
            start = time.monotonic()
            await asyncio.wait([job.task], timeout=1)
            now = time.monotonic()
            snapshot = job.snapshot()
            size = len(json.dumps(snapshot).encode())
            ticks.append(
                dict(
                    completed=snapshot["measured"]["completed"],
                    bytes=size,
                    peak_bytes=peak_bytes(),
                    poll_ms=round(1000 * (time.monotonic() - now), 3),
                    delay_ms=round(max(0, now - start - 1) * 1000, 3),
                )
            )
            if len(ticks) % 20 == 0:
                print(n, ticks[-1], flush=True)
        await job.task
        used = time.process_time() - cpu
        report = job.snapshot()
        await service.shutdown()
        assert manager.lifecycle.acquire(False)
        manager.lifecycle.release()
        assert not job.workers
    finally:
        out, _ = await proc.communicate(b"stop\n")
    server = json.loads(out)
    seconds = report["elapsed"]
    stats = dict(
        platform=platform.platform(),
        cpu_seconds=used,
        cpu_percent_one_core=100 * used / seconds,
        peak_before_bytes=before,
        peak_bytes=peak_bytes(),
        fixture=server,
        worker_tasks_after=len(job.workers),
        lifecycle_released=True,
        polls=len(ticks),
        max_poll_ms=max(t["poll_ms"] for t in ticks),
        max_timer_delay_ms=max(t["delay_ms"] for t in ticks),
        max_snapshot_bytes=max(t["bytes"] for t in ticks),
        samples=ticks[:: max(1, len(ticks) // 10)][:10] + [ticks[-1]],
    )
    print(n, report["state"], server, report["measured"]["rps"], flush=True)
    for label, record in (("http", report), ("resources", stats)):
        with (output / f"{label}-{n}.json").open("x") as f:
            json.dump(record, f, indent=2)
            f.write("\n")
    assert (
        report["state"] == "completed"
        and report["measured"]["successful"] == server["received"] == n
    )
    assert server["live_after"] == 0 and server["peak"] <= body.concurrency


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--fixture", action="store_true")
    parser.add_argument("--requests", type=int, choices=[1000, 10000, 100000, 1000000])
    parser.add_argument("--output", type=Path)
    parser.add_argument("--workers", type=int, choices=range(1, 51), default=10)
    parser.add_argument("--timeout", type=int, choices=range(1, 31), default=5)
    args = parser.parse_args()
    if args.fixture:
        asyncio.run(fixture())
    elif args.requests and args.output and args.output.is_dir():
        asyncio.run(measure(args.requests, args.output, args.workers, args.timeout))
    else:
        parser.error("Specify --requests and an existing --output directory")
