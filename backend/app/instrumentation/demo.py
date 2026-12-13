"""Small loopback-only integration example; see docs/RUNTIME.md for the run command."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.config import Settings
from app.database import demo_engine
from app.instrumentation import Instrumentation, MemoryCollector, TraceMiddleware


def create_app(
    settings: Settings | None = None, collector: MemoryCollector | None = None
) -> FastAPI:
    config = settings or Settings()
    collector = collector if collector is not None else MemoryCollector(config.trace_capacity)
    runtime = Instrumentation(collector, max_queries=config.trace_query_limit)

    @asynccontextmanager
    async def lifespan(app):
        engine = demo_engine(config)
        runtime.attach(engine)
        app.state.engine = engine
        try:
            yield
        finally:
            runtime.detach(engine)
            engine.dispose()

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None)
    app.state.collector = collector
    app.state.instrumentation = runtime
    app.add_middleware(TraceMiddleware, instrumentation=runtime)

    @app.get("/healthy")
    def healthy():
        with app.state.engine.connect() as connection:
            value = connection.scalar(text("SELECT :value"), {"value": 1})
        return {"value": value}

    @app.get("/multiple")
    def multiple():
        with app.state.engine.connect() as connection:
            values = [connection.scalar(text("SELECT :value"), {"value": n}) for n in range(3)]
        return {"values": values}

    @app.get("/failure")
    def failure():
        with app.state.engine.connect() as connection:
            connection.execute(text("SELECT 1 / 0"))
        return {"unreachable": True}

    @app.exception_handler(SQLAlchemyError)
    async def database_error(request, error):
        return JSONResponse(status_code=503, content={"detail": "Controlled database failure"})

    # No trace-export HTTP endpoint. Inspect app.state.collector in trusted local code.
    return app
