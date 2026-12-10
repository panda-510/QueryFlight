from typing import Literal

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel
from sqlalchemy import select, text
from sqlalchemy.exc import SQLAlchemyError

from app.demo.models import Fixture
from app.demo.seed import FIXTURE_VERSION
from app.metadata import Workspace

router = APIRouter(prefix="/api/health", tags=["Health"])


class Readiness(BaseModel):
    status: Literal["ready", "degraded"]
    postgres: Literal["ok", "unavailable"]
    sqlite: Literal["ok", "unavailable"]


@router.get("/live")
def live() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/ready", response_model=Readiness)
def ready(request: Request, response: Response) -> Readiness:
    checks = {}
    for name, engine, query, expected in (
        (
            "postgres",
            request.app.state.demo_engine,
            select(Fixture.version).where(Fixture.id == 1),
            FIXTURE_VERSION,
        ),
        (
            "sqlite",
            request.app.state.metadata_engine,
            select(Workspace.id).where(Workspace.id == 1),
            1,
        ),
    ):
        try:
            with engine.connect() as connection:
                connection.execute(text("SELECT 1"))
                checks[name] = "ok" if connection.scalar(query) == expected else "unavailable"
        except SQLAlchemyError:
            checks[name] = "unavailable"
    healthy = all(value == "ok" for value in checks.values())
    response.status_code = 200 if healthy else 503
    return Readiness(status="ready" if healthy else "degraded", **checks)
