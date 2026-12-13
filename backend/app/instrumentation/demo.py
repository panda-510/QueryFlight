"""Small loopback-only integration example; see docs/RUNTIME.md for the run command."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, selectinload

from app.config import Settings
from app.database import demo_engine
from app.demo.models import Order
from app.instrumentation import Instrumentation, MemoryCollector, TraceMiddleware
from app.instrumentation.runtime import current_trace_id


class ComparisonItem(BaseModel):
    product_id: int
    quantity: int
    unit_price_cents: int


class ComparisonOrder(BaseModel):
    id: int
    items: list[ComparisonItem]


class ComparisonResult(BaseModel):
    trace_id: str | None
    orders: list[ComparisonOrder]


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
        return {"value": value, "trace_id": current_trace_id()}

    @app.get("/multiple")
    def multiple():
        with app.state.engine.connect() as connection:
            values = [connection.scalar(text("SELECT :value"), {"value": n}) for n in range(3)]
        return {"values": values}

    def read_orders(eager: bool) -> ComparisonResult:
        # Fixed, read-only synthetic workload. No user SQL or adjustable fan-out.
        statement = select(Order).order_by(Order.id).limit(5)
        if eager:
            statement = statement.options(selectinload(Order.items))
        with Session(app.state.engine) as session:
            orders = session.scalars(statement).all()
            result = [
                ComparisonOrder(
                    id=order.id,
                    items=[
                        ComparisonItem(
                            product_id=item.product_id,
                            quantity=item.quantity,
                            unit_price_cents=item.unit_price_cents,
                        )
                        for item in sorted(order.items, key=lambda item: item.id)
                    ],
                )
                for order in orders
            ]
        return ComparisonResult(trace_id=current_trace_id(), orders=result)

    @app.get("/orders-lazy", response_model=ComparisonResult)
    def orders_lazy():
        return read_orders(eager=False)

    @app.get("/orders-eager", response_model=ComparisonResult)
    def orders_eager():
        return read_orders(eager=True)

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
