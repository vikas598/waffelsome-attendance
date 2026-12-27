"""The rules of an attendance day: which outlet, which shift, how near, and what colour."""

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import EmployeeShiftPolicy, Outlet, OutletAssignment, ShiftPolicy
from app.services import geo, shift_policies
from app.services.assignments import in_force

# A rougher GPS reading than this proves too little (docs/DECISIONS.md).
# app_settings has no column for it, so it lives here.
MAX_ACCURACY_M = 50


def outlet_for(session: Session, employee_id: int, day: date) -> Outlet | None:
    """Temporary cover first, then the home outlet. It may be inactive."""
    return session.scalar(
        select(Outlet)
        .join(OutletAssignment, OutletAssignment.outlet_id == Outlet.id)
        .where(*in_force(OutletAssignment, employee_id, day))
        .order_by(OutletAssignment.is_temporary.desc())
        .limit(1)
    )


def shift_for(session: Session, employee_id: int, day: date, outlet: Outlet) -> ShiftPolicy | None:
    """The employee's own shift, then the outlet's, then the default."""
    own_id = session.scalar(
        select(EmployeeShiftPolicy.shift_policy_id).where(
            *in_force(EmployeeShiftPolicy, employee_id, day)
        )
    )
    policy_id = own_id or outlet.shift_policy_id
    if policy_id is not None:
        return session.get_one(ShiftPolicy, policy_id)
    return shift_policies.default_policy(session)


def check_position(outlet: Outlet, latitude: float, longitude: float, accuracy_m: float) -> int:
    """The distance to the outlet in whole metres, or an error saying why it is refused."""
    if accuracy_m > MAX_ACCURACY_M:
        raise AppError(
            "GPS_TOO_INACCURATE",
            f"Your location is only accurate to {round(accuracy_m)} m. "
            f"It must be within {MAX_ACCURACY_M} m. Wait a moment or move near a window, "
            "then try again.",
            422,
            accuracy_m=round(accuracy_m),
            max_accuracy_m=MAX_ACCURACY_M,
        )
    distance = round(
        geo.distance_m(latitude, longitude, float(outlet.latitude), float(outlet.longitude))
    )
    if distance > outlet.radius_m:
        raise AppError(
            "OUTSIDE_RADIUS",
            f"You are {distance} m from {outlet.name}. You must be within {outlet.radius_m} m.",
            422,
            distance_m=distance,
            radius_m=outlet.radius_m,
        )
    return distance


def colour(worked_minutes: int, required_minutes: int, red_below_pct: int) -> str:
    """Red under the policy's percentage of the shift, orange under all of it, else green."""
    # Whole numbers, so the exact limit never depends on rounding.
    if worked_minutes * 100 < required_minutes * red_below_pct:
        return "red"
    return "orange" if worked_minutes < required_minutes else "green"
