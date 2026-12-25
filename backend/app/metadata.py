from datetime import UTC, datetime

from sqlalchemy import Engine, String
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column


class MetadataBase(DeclarativeBase):
    pass


class Workspace(MetadataBase):
    __tablename__ = "workspace"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    initialized_at: Mapped[str] = mapped_column(String(40))


def initialize_metadata(engine: Engine) -> None:
    MetadataBase.metadata.create_all(engine)
    with Session(engine) as session, session.begin():
        if session.get(Workspace, 1) is None:
            session.add(
                Workspace(
                    id=1, name="Local workspace", initialized_at=datetime.now(UTC).isoformat()
                )
            )


class OriginGrant(MetadataBase):
    """No endpoint paths, headers, auth material or payloads."""

    __tablename__ = "origin_grants_v1"
    origin: Mapped[str] = mapped_column(String(320), primary_key=True)
    pin: Mapped[str] = mapped_column(String(15))
    answers: Mapped[str] = mapped_column(String(1024))
    policy: Mapped[str] = mapped_column(String(128))
    verified: Mapped[str] = mapped_column(String(40))
