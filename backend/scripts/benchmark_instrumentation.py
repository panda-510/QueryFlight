"""Read-only controlled PostgreSQL overhead experiment. No CI timing threshold."""

import asyncio
import json
import math
import platform
import statistics
from time import perf_counter_ns

import httpx
import sqlalchemy
from fastapi import FastAPI
from sqlalchemy import text

from app.config import Settings
from app.database import demo_engine
from app.instrumentation import Instrumentation, MemoryCollector, TraceMiddleware


def summary(values):
    return {
        "samples": len(values),
        "p50_ms": statistics.median(values),
        "p95_ms": sorted(values)[math.ceil(len(values) * 0.95) - 1],
    }


async def main():
    settings = Settings()
    if settings.postgres_db != "queryflight_test":
        raise RuntimeError("Benchmark requires the disposable queryflight_test database")
    engine = demo_engine(settings)
    runtime = Instrumentation(MemoryCollector())
    apps = {}
    for enabled in (False, True):
        app = FastAPI()
        if enabled:
            app.add_middleware(TraceMiddleware, instrumentation=runtime)

        @app.get("/query")
        def query():
            with engine.connect() as connection:
                return {"value": connection.scalar(text("SELECT :value"), {"value": 1})}

        apps[enabled] = app
    samples = {False: [], True: []}
    rounds = []
    try:
        with engine.connect() as connection:
            version = connection.scalar(text("SHOW server_version"))
        for round_id in range(5):
            round_samples = {}
            for enabled in (False, True) if round_id % 2 == 0 else (True, False):
                if enabled:
                    runtime.attach(engine)
                try:
                    async with httpx.AsyncClient(
                        transport=httpx.ASGITransport(app=apps[enabled]), base_url="http://test"
                    ) as client:
                        values = []
                        for index in range(120):
                            start = perf_counter_ns()
                            response = await client.get("/query")
                            elapsed = (perf_counter_ns() - start) / 1e6
                            if response.status_code != 200 or response.json() != {"value": 1}:
                                raise RuntimeError("Benchmark request failed; results invalid")
                            if index >= 20:
                                values.append(elapsed)
                        samples[enabled].extend(values)
                        round_samples["instrumented" if enabled else "baseline"] = summary(values)
                finally:
                    if enabled:
                        runtime.detach(engine)
            rounds.append(round_samples)
        baseline, instrumented = summary(samples[False]), summary(samples[True])
        print(
            json.dumps(
                {
                    "python": platform.python_version(),
                    "system": platform.system(),
                    "architecture": platform.machine(),
                    "sqlalchemy": sqlalchemy.__version__,
                    "postgres": version,
                    "workload": "one parameterized SELECT 1 per FastAPI sync route",
                    "transport": "httpx in-process ASGI, real PostgreSQL over Docker network",
                    "concurrency": 1,
                    "rounds": rounds,
                    "warmup_per_mode_per_round": 20,
                    "baseline": baseline,
                    "instrumented": instrumented,
                    "p50_delta_ms": instrumented["p50_ms"] - baseline["p50_ms"],
                    "errors": 0,
                    "limitations": [
                        "Warm normalization cache; source inspection disabled",
                        "Small synthetic workload on a shared machine; "
                        "no universal overhead guarantee",
                        "Includes framework, threadpool, pool pre-ping, DB and client overhead",
                        "Query duration excludes result fetch, commit and connection acquisition",
                    ],
                },
                indent=2,
            )
        )
    finally:
        engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
