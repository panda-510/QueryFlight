from contextlib import asynccontextmanager
from threading import BoundedSemaphore

from fastapi import FastAPI, Request
from fastapi.exception_handlers import http_exception_handler
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException

from app import grants
from app.analysis.router import router as analysis_router
from app.benchmarks import Benchmarks
from app.benchmarks import router as benchmark_router
from app.config import Settings
from app.database import demo_engine, metadata_engine
from app.database_integration import DatabaseProfileManager
from app.demo.router import router as demo_router
from app.experiments import Experiments
from app.experiments import router as experiments_router
from app.explorer import router as explorer_router
from app.generation import Jobs
from app.health import router as health_router
from app.instrumentation import MemoryCollector
from app.instrumentation.demo import create_app as create_runtime_demo
from app.integration.router import router as database_router
from app.onboarding import Setup
from app.onboarding import router as setup_router
from app.plans.database import plan_engine
from app.plans.router import router as plans_router
from app.regression_api import router as regression_router
from app.sandbox import SandboxManager
from app.sandbox_router import router as sandbox_router
from app.simulations import Simulations
from app.simulations import router as simulations_router


def _page_navigation(request: Request) -> bool:
    # A matched endpoint or mount owns its own errors, even for HTML clients.
    if request.method != "GET" or "endpoint" in request.scope:
        return False
    path = request.scope["path"].lstrip("/")
    if "." in path or path.partition("/")[0].lower() in {
        "api",
        "assets",
        "static",
        "docs",
        "docs-assets",
        "openapi",
        "redoc",
    }:
        return False
    if request.headers.get("sec-fetch-dest", "document") != "document":
        return False
    for item in request.headers.get("accept", "").lower().split(","):
        media, *params = item.split(";")
        if media.strip() == "text/html":
            for param in params:
                key, _, value = param.partition("=")
                if key.strip() == "q":
                    try:
                        return 0 < float(value) <= 1
                    except ValueError:
                        return False
            return True
    return False


def create_app(settings: Settings | None = None) -> FastAPI:
    config = settings or Settings()
    collector = MemoryCollector(config.trace_capacity)
    runtime_demo = create_runtime_demo(config, collector)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.demo_engine = demo_engine(config)
        app.state.metadata_engine = metadata_engine(config)
        app.state.plan_engine = plan_engine(config)
        try:
            grants.restore(app.state.benchmarks, app.state.metadata_engine)
            # Mounted ASGI apps do not receive lifespan automatically.
            async with runtime_demo.router.lifespan_context(runtime_demo):
                yield
        finally:
            await app.state.benchmarks.shutdown()
            app.state.simulations.shutdown()
            app.state.experiments.shutdown()
            app.state.jobs.stop.set()
            if app.state.jobs.worker:
                app.state.jobs.worker.join(timeout=6)
            app.state.demo_engine.dispose()
            if app.state.plan_engine is not None:
                app.state.plan_engine.dispose()
            app.state.setup.close()
            app.state.metadata_engine.dispose()

    app = FastAPI(
        title="QueryFlight", version="0.1.0", lifespan=lifespan, docs_url=None, redoc_url=None
    )
    app.state.trace_collector = collector
    app.state.explorer_settings = config
    app.state.plan_slots = BoundedSemaphore(config.plan_limits.concurrency)
    app.state.database_profile_manager = DatabaseProfileManager(config.external_database)
    app.state.setup = Setup(app.state.database_profile_manager)
    app.include_router(setup_router)
    app.state.sandbox_manager = SandboxManager(config.sandbox)
    app.state.benchmarks = Benchmarks(app.state.sandbox_manager)
    app.include_router(benchmark_router)
    app.include_router(regression_router)
    app.state.simulations = Simulations(app.state.sandbox_manager)
    app.include_router(simulations_router)
    app.state.experiments = Experiments(app.state.sandbox_manager)
    app.include_router(experiments_router)
    app.state.jobs = Jobs(app.state.sandbox_manager)
    app.include_router(explorer_router)
    # Only this target is instrumented: explorer, health, assets and analysis stay out of traces.
    app.mount("/api/runtime-demo", runtime_demo)
    app.include_router(analysis_router)
    app.include_router(plans_router)
    app.include_router(database_router)
    app.include_router(sandbox_router)
    app.include_router(health_router)
    app.include_router(demo_router)

    if config.docs_dir.is_dir():
        app.mount("/docs-assets", StaticFiles(directory=config.docs_dir), name="docs-assets")

        @app.get("/docs", include_in_schema=False)
        def api_docs():
            return get_swagger_ui_html(
                openapi_url="/openapi.json",
                title="QueryFlight API",
                swagger_js_url="/docs-assets/swagger-ui-bundle.js",
                swagger_css_url="/docs-assets/swagger-ui.css",
                swagger_favicon_url="/docs-assets/favicon-32x32.png",
                swagger_ui_parameters={"validatorUrl": None},
            )

    @app.exception_handler(SQLAlchemyError)
    async def database_error(_request: Request, _exc: SQLAlchemyError):
        return JSONResponse(status_code=503, content={"detail": "Database temporarily unavailable"})

    if (config.static_dir / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=config.static_dir / "assets"), name="assets")

    if (config.static_dir / "index.html").is_file():

        @app.exception_handler(404)
        async def missing_page(request: Request, exc: HTTPException):
            if _page_navigation(request):
                return FileResponse(
                    config.static_dir / "index.html",
                    status_code=404,
                    headers={"Cache-Control": "no-store", "Vary": "Accept, Sec-Fetch-Dest"},
                )
            return await http_exception_handler(request, exc)

        def frontend():
            return FileResponse(
                config.static_dir / "index.html", headers={"Cache-Control": "no-cache"}
            )

        for route in (
            "/",
            "/analyzer",
            "/database",
            "/lab",
            "/traces",
            "/scale-lab",
            "/benchmarks",
            "/collections",
            "/connections",
            "/settings",
            "/experiments",
            "/baselines",
        ):
            app.add_api_route(route, frontend, include_in_schema=False)

    return app
