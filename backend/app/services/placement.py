"""Where an employee belongs on a given day. Used by attendance, assignments and leave."""

from datetime import date

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models import Outlet, OutletAssignment


def in_force(model: type, user_id: int, on: date) -> list:
    """Conditions for the dated rows of one employee that apply on a day."""
    return [
        model.employee_id == user_id,
        model.start_date <= on,
        or_(model.end_date.is_(None), model.end_date >= on),
    ]


def outlet_for(session: Session, employee_id: int, day: date) -> Outlet | None:
    """Temporary cover first, then the home outlet. It may be inactive."""
    return session.scalar(
        select(Outlet)
        .join(OutletAssignment, OutletAssignment.outlet_id == Outlet.id)
        .where(*in_force(OutletAssignment, employee_id, day))
        .order_by(OutletAssignment.is_temporary.desc())
        .limit(1)
    )


def home_outlets(session: Session, today: date) -> dict[int, tuple[int, str]]:
    """Employee id -> (outlet id, name): the current home, or the first one still to start."""
    rows = session.execute(
        select(OutletAssignment.employee_id, Outlet.id, Outlet.name)
        .join(Outlet, Outlet.id == OutletAssignment.outlet_id)
        .where(
            OutletAssignment.is_temporary.is_(False),
            or_(OutletAssignment.end_date.is_(None), OutletAssignment.end_date >= today),
        )
        .order_by(OutletAssignment.start_date)
    )
    homes: dict[int, tuple[int, str]] = {}
    for employee_id, outlet_id, name in rows:
        homes.setdefault(employee_id, (outlet_id, name))
    return homes
