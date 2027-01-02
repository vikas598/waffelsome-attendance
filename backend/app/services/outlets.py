"""Outlets are entered by admins. Nothing here creates one on its own."""

from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import Outlet, OutletAssignment, User
from app.models.enums import AccountStatus
from app.services import audit, clock, shift_policies, sync

_FIELDS = (
    "name",
    "address",
    "latitude",
    "longitude",
    "radius_m",
    "shift_policy_id",
    "is_active",
    "face_check",
)


def _snapshot(outlet: Outlet) -> dict[str, Any]:
    return {field: getattr(outlet, field) for field in _FIELDS}


def get(session: Session, outlet_id: int) -> Outlet:
    outlet = session.get(Outlet, outlet_id)
    if outlet is None:
        raise AppError("NOT_FOUND", "That outlet does not exist.", 404)
    return outlet


def employee_counts(session: Session, on: date) -> dict[int, int]:
    """Current employees per home outlet, leaving out rejected and deactivated ones."""
    rows = session.execute(
        select(OutletAssignment.outlet_id, func.count())
        .join(User, User.id == OutletAssignment.employee_id)
        .where(
            OutletAssignment.is_temporary.is_(False),
            OutletAssignment.start_date <= on,
            or_(OutletAssignment.end_date.is_(None), OutletAssignment.end_date >= on),
            User.status.in_((AccountStatus.ACTIVE, AccountStatus.SUSPENDED)),
        )
        .group_by(OutletAssignment.outlet_id)
    )
    return dict(rows.tuples().all())


def _as_item(outlet: Outlet, employee_count: int) -> dict[str, Any]:
    return {"id": outlet.id, **_snapshot(outlet), "employee_count": employee_count}


def list_all(session: Session) -> list[dict[str, Any]]:
    counts = employee_counts(session, clock.today(session))
    outlets = session.scalars(select(Outlet).order_by(func.lower(Outlet.name)))
    return [_as_item(outlet, counts.get(outlet.id, 0)) for outlet in outlets]


def detail(session: Session, outlet_id: int) -> dict[str, Any]:
    outlet = get(session, outlet_id)
    counts = employee_counts(session, clock.today(session))
    return _as_item(outlet, counts.get(outlet.id, 0))


def _save(session: Session, outlet: Outlet) -> None:
    try:
        session.flush()
    except IntegrityError:
        session.rollback()
        raise AppError("OUTLET_NAME_IN_USE", "An outlet already has this name.", 409) from None
    sync.enqueue(session, sync.OUTLETS_TAB, outlet.id)


def create(session: Session, *, actor_id: int, values: dict[str, Any]) -> dict[str, Any]:
    if values["shift_policy_id"] is not None:
        shift_policies.get(session, values["shift_policy_id"])
    outlet = Outlet(**values, created_by=actor_id)
    session.add(outlet)
    _save(session, outlet)
    audit.record(
        session,
        actor_id=actor_id,
        action="outlet_created",
        entity="outlet",
        entity_id=outlet.id,
        after=_snapshot(outlet),
    )
    session.commit()
    return _as_item(outlet, 0)


def update(
    session: Session, *, actor_id: int, outlet_id: int, changes: dict[str, Any]
) -> dict[str, Any]:
    outlet = get(session, outlet_id)
    before = _snapshot(outlet)
    # Only the shift can be cleared; a null for any other field means "leave it".
    changes = {
        field: value
        for field, value in changes.items()
        if value is not None or field == "shift_policy_id"
    }
    if changes.get("shift_policy_id") is not None:
        shift_policies.get(session, changes["shift_policy_id"])
    for field, value in changes.items():
        setattr(outlet, field, value)
    outlet.updated_at = datetime.now(UTC)
    _save(session, outlet)
    audit.record(
        session,
        actor_id=actor_id,
        action="outlet_updated",
        entity="outlet",
        entity_id=outlet.id,
        before=before,
        after=_snapshot(outlet),
    )
    session.commit()
    return detail(session, outlet_id)
