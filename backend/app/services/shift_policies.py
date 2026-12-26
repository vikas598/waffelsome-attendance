"""Required daily hours. Past sessions keep the values copied onto them at check-in."""

from typing import Any

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import ShiftPolicy
from app.services import audit

_FIELDS = ("name", "required_minutes", "red_below_pct", "is_default")


def _snapshot(policy: ShiftPolicy) -> dict[str, Any]:
    return {field: getattr(policy, field) for field in _FIELDS}


def get(session: Session, policy_id: int) -> ShiftPolicy:
    policy = session.get(ShiftPolicy, policy_id)
    if policy is None:
        raise AppError("NOT_FOUND", "That shift policy does not exist.", 404)
    return policy


def default_policy(session: Session) -> ShiftPolicy | None:
    return session.scalar(select(ShiftPolicy).where(ShiftPolicy.is_default))


def list_all(session: Session) -> list[ShiftPolicy]:
    return list(session.scalars(select(ShiftPolicy).order_by(ShiftPolicy.required_minutes)))


def _flush(session: Session) -> None:
    try:
        session.flush()
    except IntegrityError:
        session.rollback()
        raise AppError(
            "SHIFT_NAME_IN_USE", "A shift policy already has this name.", 409
        ) from None


def _clear_default(session: Session) -> None:
    session.execute(
        update(ShiftPolicy).where(ShiftPolicy.is_default).values(is_default=False)
    )


def create(session: Session, *, actor_id: int, values: dict[str, Any]) -> ShiftPolicy:
    # The first policy is the default, so a blank shift always has something to fall back on.
    if default_policy(session) is None:
        values = {**values, "is_default": True}
    elif values["is_default"]:
        _clear_default(session)

    policy = ShiftPolicy(**values)
    session.add(policy)
    _flush(session)
    audit.record(
        session,
        actor_id=actor_id,
        action="shift_policy_created",
        entity="shift_policy",
        entity_id=policy.id,
        after=_snapshot(policy),
    )
    session.commit()
    return policy


def update_policy(
    session: Session, *, actor_id: int, policy_id: int, changes: dict[str, Any]
) -> ShiftPolicy:
    policy = get(session, policy_id)
    before = _snapshot(policy)
    changes = {field: value for field, value in changes.items() if value is not None}
    if changes.get("is_default") and not policy.is_default:
        _clear_default(session)
    for field, value in changes.items():
        setattr(policy, field, value)
    _flush(session)
    audit.record(
        session,
        actor_id=actor_id,
        action="shift_policy_updated",
        entity="shift_policy",
        entity_id=policy.id,
        before=before,
        after=_snapshot(policy),
    )
    session.commit()
    return policy
