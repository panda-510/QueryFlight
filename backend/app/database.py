from collections.abc import Generator

from fastapi import Request
from sqlalchemy import URL, Engine, create_engine
from sqlalchemy.orm import Session

from app.config import Settings


def demo_engine(settings: Settings) -> Engine:
    return create_engine(
        settings.database_url,
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=5,
        pool_timeout=5,
        connect_args={"connect_timeout": 5, "options": "-c statement_timeout=3000"},
    )


def metadata_engine(settings: Settings) -> Engine:
    settings.metadata_path.parent.mkdir(parents=True, exist_ok=True)
    return create_engine(
        URL.create("sqlite", database=str(settings.metadata_path)),
        connect_args={"check_same_thread": False, "timeout": 3},
    )


def demo_session(request: Request) -> Generator[Session]:
    with Session(request.app.state.demo_engine) as session:
        yield session
