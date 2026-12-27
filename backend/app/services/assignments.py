"""Dated outlet, shift and salary changes. Nothing here can change a past day.

A transfer, shift change or salary change replaces whatever was already scheduled from
its start date onwards. Temporary cover never replaces: overlapping cover is refused.
"""

from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import delete, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import (
    EmployeeProfile,
    EmployeeShiftPolicy,
    OutletAssignment,
    Salary,
)
from app.models.enums import AccountStatus
from app.services import audit, clock, leave, shift_policies, sync
from app.services.employees import active_outlet, lock_employee, wrong_status
from app.services.placement import in_force


def _check_start(session: Session, user_id: int, start_date: date) -> None:
    """The employee must be approved, and the change must not reach into the past."""
    user = lock_employee(session, user_id)
    profile = session.get(EmployeeProfile, user_id)
    if profile is None or user.status not in (AccountStatus.ACTIVE, AccountStatus.SUSPENDED):
        raise wrong_status("Only an approved, current employee can be changed.")
    earliest = max(clock.today(session), profile.joining_date)
    if start_date < earliest:
        raise AppError("INVALID_DATE", f"Choose {earliest.isoformat()} or a later date.", 422)


def _home_on(session: Session, user_id: int, on: date) -> OutletAssignment | None:
    return session.scalar(
        select(OutletAssignment).where(
            *in_force(OutletAssignment, user_id, on), OutletAssignment.is_temporary.is_(False)
        )
    )


def _finish(
    session: Session, *, actor_id: int, user_id: int, action: str, before: dict, after: dict,
    reason: str | None = None,
) -> None:
    audit.record(
        session,
        actor_id=actor_id,
        action=action,
        entity="employee",
        entity_id=user_id,
        before=before,
        after=after,
        reason=reason,
    )
    sync.enqueue(session, sync.EMPLOYEES_TAB, user_id)
    session.commit()


def transfer(
    session: Session, *, actor_id: int, user_id: int, outlet_id: int, start_date: date
) -> list[str]:
    _check_start(session, user_id, start_date)
    outlet = active_outlet(session, outlet_id)
    current = _home_on(session, user_id, start_date)
    home = [OutletAssignment.employee_id == user_id, OutletAssignment.is_temporary.is_(False)]
    scheduled = session.scalar(
        select(OutletAssignment.id).where(*home, OutletAssignment.start_date > start_date).limit(1)
    )
    old_outlet_id = current.outlet_id if current else None
    if old_outlet_id == outlet.id and scheduled is None:
        raise wrong_status("That is already the home outlet from this date.")

    # Deletes and updates run first, so the new row never overlaps an old one.
    session.execute(
        delete(OutletAssignment).where(*home, OutletAssignment.start_date >= start_date)
    )
    session.execute(
        update(OutletAssignment)
        .where(
            *home,
            or_(OutletAssignment.end_date.is_(None), OutletAssignment.end_date >= start_date),
        )
        .values(end_date=start_date - timedelta(days=1))
    )
    session.add(
        OutletAssignment(
            employee_id=user_id,
            outlet_id=outlet.id,
            start_date=start_date,
            assigned_by=actor_id,
        )
    )
    warnings = leave.move_days(session, user_id, start_date)
    _finish(
        session,
        actor_id=actor_id,
        user_id=user_id,
        action="employee_transferred",
        before={"outlet_id": old_outlet_id},
        after={"outlet_id": outlet.id, "start_date": start_date},
    )
    return warnings


def set_shift(
    session: Session,
    *,
    actor_id: int,
    user_id: int,
    shift_policy_id: int | None,
    start_date: date,
) -> None:
    """A null policy removes the employee's own shift, so the outlet's or default applies."""
    _check_start(session, user_id, start_date)
    if shift_policy_id is not None:
        shift_policies.get(session, shift_policy_id)
    current = session.scalar(
        select(EmployeeShiftPolicy).where(*in_force(EmployeeShiftPolicy, user_id, start_date))
    )
    old_policy_id = current.shift_policy_id if current else None

    mine = EmployeeShiftPolicy.employee_id == user_id
    session.execute(
        delete(EmployeeShiftPolicy).where(mine, EmployeeShiftPolicy.start_date >= start_date)
    )
    session.execute(
        update(EmployeeShiftPolicy)
        .where(
            mine,
            or_(
                EmployeeShiftPolicy.end_date.is_(None),
                EmployeeShiftPolicy.end_date >= start_date,
            ),
        )
        .values(end_date=start_date - timedelta(days=1))
    )
    if shift_policy_id is not None:
        session.add(
            EmployeeShiftPolicy(
                employee_id=user_id,
                shift_policy_id=shift_policy_id,
                start_date=start_date,
                assigned_by=actor_id,
            )
        )
    _finish(
        session,
        actor_id=actor_id,
        user_id=user_id,
        action="employee_shift_changed",
        before={"shift_policy_id": old_policy_id},
        after={"shift_policy_id": shift_policy_id, "start_date": start_date},
    )


def set_salary(
    session: Session,
    *,
    actor_id: int,
    user_id: int,
    monthly_amount: Decimal,
    effective_from: date,
    reason: str,
) -> None:
    _check_start(session, user_id, effective_from)
    current = session.scalar(
        select(Salary.monthly_amount)
        .where(Salary.employee_id == user_id, Salary.effective_from <= effective_from)
        .order_by(Salary.effective_from.desc())
        .limit(1)
    )
    session.execute(
        delete(Salary).where(
            Salary.employee_id == user_id, Salary.effective_from >= effective_from
        )
    )
    session.add(
        Salary(
            employee_id=user_id,
            monthly_amount=monthly_amount,
            effective_from=effective_from,
            reason=reason,
            set_by=actor_id,
        )
    )
    _finish(
        session,
        actor_id=actor_id,
        user_id=user_id,
        action="salary_changed",
        before={"monthly_salary": current},
        after={"monthly_salary": monthly_amount, "effective_from": effective_from},
        reason=reason,
    )


def add_temporary(
    session: Session,
    *,
    actor_id: int,
    user_id: int,
    outlet_id: int,
    start_date: date,
    end_date: date,
) -> list[str]:
    if end_date < start_date:
        raise AppError("INVALID_DATE", "The end date is before the start date.", 422)
    _check_start(session, user_id, start_date)
    outlet = active_outlet(session, outlet_id)
    home = _home_on(session, user_id, start_date)
    if home is not None and home.outlet_id == outlet.id:
        raise wrong_status("That is the employee's home outlet on those dates.")

    session.add(
        OutletAssignment(
            employee_id=user_id,
            outlet_id=outlet.id,
            is_temporary=True,
            start_date=start_date,
            end_date=end_date,
            assigned_by=actor_id,
        )
    )
    try:
        session.flush()
    except IntegrityError:
        session.rollback()
        raise AppError(
            "ASSIGNMENT_OVERLAP", "Temporary cover already exists for some of those dates.", 409
        ) from None
    warnings = leave.move_days(session, user_id, start_date)
    _finish(
        session,
        actor_id=actor_id,
        user_id=user_id,
        action="temporary_assignment_added",
        before={},
        after={"outlet_id": outlet.id, "start_date": start_date, "end_date": end_date},
    )
    return warnings


def remove_temporary(session: Session, *, actor_id: int, assignment_id: int) -> list[str]:
    assignment = session.get(OutletAssignment, assignment_id)
    if assignment is None or not assignment.is_temporary:
        raise AppError("NOT_FOUND", "That temporary assignment does not exist.", 404)
    lock_employee(session, assignment.employee_id)
    if assignment.start_date <= clock.today(session):
        raise AppError("INVALID_DATE", "Cover that has started cannot be removed.", 422)
    session.delete(assignment)
    warnings = leave.move_days(session, assignment.employee_id, assignment.start_date)
    _finish(
        session,
        actor_id=actor_id,
        user_id=assignment.employee_id,
        action="temporary_assignment_removed",
        before={
            "outlet_id": assignment.outlet_id,
            "start_date": assignment.start_date,
            "end_date": assignment.end_date,
        },
        after={},
    )
    return warnings
