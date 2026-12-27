"""Finalizing a month stores its figures. Reopening keeps them and allows a new version."""

from datetime import date
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import AttendanceCorrection, AttendanceSession, LeaveRequest, MonthlySummary, User
from app.models.enums import CorrectionType, RequestStatus, SessionStatus
from app.services import attendance, audit, clock, month_lock, payroll, sync


def _waiting(session: Session, month: date) -> list[dict[str, Any]]:
    """Requests for the month that nobody has decided yet."""
    last = payroll.month_end(month)
    leave = session.execute(
        select(LeaveRequest, User.full_name)
        .join(User, User.id == LeaveRequest.employee_id)
        .where(
            LeaveRequest.status == RequestStatus.PENDING,
            LeaveRequest.start_date <= last,
            LeaveRequest.end_date >= month,
        )
        .order_by(LeaveRequest.start_date, User.full_name)
    )
    waiting = [
        {"kind": "leave", "employee_name": name, "date": request.start_date.isoformat()}
        for request, name in leave
    ]
    missed = session.execute(
        select(AttendanceCorrection, User.full_name)
        .join(User, User.id == AttendanceCorrection.employee_id)
        .where(
            AttendanceCorrection.status == RequestStatus.PENDING,
            AttendanceCorrection.attendance_date.between(month, last),
        )
        .order_by(AttendanceCorrection.attendance_date, User.full_name)
    )
    waiting += [
        {
            "kind": "missed check-in"
            if request.type == CorrectionType.MISSED_CHECKIN
            else "missed checkout",
            "employee_name": name,
            "date": request.attendance_date.isoformat(),
        }
        for request, name in missed
    ]
    return waiting


def _ensure_nobody_checked_in(session: Session, month: date) -> None:
    """A shift from the last day of the month can still be open the next morning."""
    conditions = [
        AttendanceSession.status == SessionStatus.OPEN,
        AttendanceSession.attendance_date.between(month, payroll.month_end(month)),
    ]
    now = clock.now()
    for employee_id in session.scalars(
        select(AttendanceSession.employee_id).where(*conditions).distinct()
    ).all():
        attendance.close_stale_sessions(session, employee_id, now)
    session.flush()
    names = session.scalars(
        select(User.full_name)
        .join(AttendanceSession, AttendanceSession.employee_id == User.id)
        .where(*conditions)
        .order_by(User.full_name)
    ).all()
    if names:
        raise AppError(
            "STILL_CHECKED_IN",
            f"Still checked in for that month: {', '.join(names)}. Try again after they check out.",
            409,
        )


def _summary(figures: MonthlySummary) -> dict[str, Any]:
    """What the audit log keeps of one employee's stored month."""
    return {
        "employee_id": figures.employee_id,
        "version": figures.version,
        **{name: getattr(figures, name) for name in payroll.STORED},
    }


def finalize(session: Session, *, actor_id: int, month: date) -> None:
    month_lock.lock(session, exclusive=True)
    name = f"{month:%B %Y}"
    if payroll.month_end(month) >= clock.today(session):
        raise AppError("INVALID_DATE", f"{name} has not ended yet.", 422)
    if payroll.is_finalized(session, month):
        raise AppError("MONTH_FINALIZED", f"{name} is already finalized.", 409)
    waiting = _waiting(session, month)
    if waiting:
        raise AppError(
            "PENDING_REQUESTS",
            f"Decide the requests still waiting for {name} first.",
            409,
            requests=waiting,
        )
    _ensure_nobody_checked_in(session, month)

    everyone = payroll.calculate(session, month)
    if not everyone:
        raise AppError("INVALID_DATE", f"Nobody was employed in {name}.", 422)
    versions = dict(
        session.execute(
            select(MonthlySummary.employee_id, func.max(MonthlySummary.version))
            .where(MonthlySummary.month == month)
            .group_by(MonthlySummary.employee_id)
        ).all()
    )
    rows = [
        MonthlySummary(
            employee_id=figures.employee_id,
            month=month,
            version=versions.get(figures.employee_id, 0) + 1,
            finalized_by=actor_id,
            finalized_at=clock.now(),
            **{field: getattr(figures, field) for field in payroll.STORED},
        )
        for figures in everyone
    ]
    session.add_all(rows)
    session.flush()
    audit.record(
        session,
        actor_id=actor_id,
        action="month_finalized",
        entity="month",
        entity_id=month.year * 100 + month.month,
        after={"employees": [_summary(row) for row in rows]},
    )
    for row in rows:
        sync.enqueue(session, sync.MONTHLY_TAB, row.id)
    session.commit()


def reopen(session: Session, *, actor_id: int, month: date, reason: str) -> None:
    month_lock.lock(session, exclusive=True)
    rows = session.scalars(
        select(MonthlySummary)
        .where(MonthlySummary.month == month, MonthlySummary.reopened_at.is_(None))
        .order_by(MonthlySummary.employee_id)
    ).all()
    if not rows:
        raise AppError("MONTH_NOT_FINALIZED", f"{month:%B %Y} is not finalized.", 409)
    for row in rows:
        row.reopened_by = actor_id
        row.reopened_at = clock.now()
        row.reopen_reason = reason
        sync.enqueue(session, sync.MONTHLY_TAB, row.id)
    audit.record(
        session,
        actor_id=actor_id,
        action="month_reopened",
        entity="month",
        entity_id=month.year * 100 + month.month,
        before={"employees": [_summary(row) for row in rows]},
        reason=reason,
    )
    session.commit()
