"""Browser grants expire in memory first. Commit approvals and removals before use."""

import os
from datetime import UTC, datetime
from ipaddress import IPv4Address

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.http_target import Endpoint, Invalid, check, inputs, operator_targets, validated_addresses
from app.metadata import OriginGrant


def revision():
    # Bump when the destination rules change, even if old addresses remain eligible.
    return ":".join(
        (
            "ipv4-v1",
            os.getenv("QF_COMPOSE_NETWORK", "0"),
            os.getenv("QF_MANAGEMENT_PORT", "8000"),
            os.getenv("QF_DEMO_PORT", "5433"),
        )
    )


def restore(service, engine):
    service.engine = engine
    OriginGrant.__table__.create(engine, checkfirst=True)
    with Session(engine) as session, session.begin():
        for row in session.scalars(select(OriginGrant).limit(8)):
            try:
                origin, *_ = inputs(Endpoint(id="check", name="Check", url=row.origin))
                if origin != row.origin:
                    raise ValueError
                addresses = validated_addresses(set(row.answers.split(",")))
                if row.pin != min(addresses, key=IPv4Address):
                    raise ValueError
                datetime.fromisoformat(row.verified)
            except (Invalid, ValueError, TypeError, AttributeError):
                service.damaged.add(row.origin)
                continue
            service.targets[origin] = row.pin
            service.target_answers[origin] = addresses
            service.saved[origin] = row.verified
            try:
                operator_pin = operator_targets().get(origin, row.pin)
            except Invalid:
                operator_pin = None
            if row.policy != revision() or operator_pin != row.pin:
                row.policy = "expired"
                service.stale.add(origin)


def change(service, origin, pin=None, addresses=None, *, stale=False):
    check(service.engine is not None, "Local authorization storage unavailable.")
    try:
        with Session(service.engine) as session, session.begin():
            row = session.get(OriginGrant, origin)
            if stale:
                if row:
                    row.policy = "expired"
            elif pin is None:
                if row:
                    session.delete(row)
            else:
                check(row is None, "Saved registration exists. Revoke it before replacing.")
                verified = datetime.now(UTC).isoformat()
                session.add(
                    OriginGrant(
                        origin=origin,
                        pin=pin,
                        answers=",".join(sorted(addresses)),
                        policy=revision(),
                        verified=verified,
                    )
                )
                return verified
    except SQLAlchemyError:
        raise Invalid("Cannot update local grants. Check SQLite storage and retry.") from None


def expire(service, origin):
    if origin in service.saved and origin not in service.stale:
        service.stale.add(origin)
        service.pending = None
        change(service, origin, stale=True)
