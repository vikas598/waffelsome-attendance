"""The days of a month with no check-in: paid leave, unpaid leave or absent.

Worked days come from the attendance history, which has their times and colours.
"""

from datetime import timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import AttendanceSession, EmployeeProfile, LeaveDay
from app.services import clock, payroll


def month_days(session: Session, employee_id: int, month: str) -> dict[str, Any]:
    """One employee's month, from their joining date to their last working day."""
    profile = session.get(EmployeeProfile, employee_id)
    if profile is None or profile.joining_date is None:
        raise AppError("NOT_FOUND", "There is no such employee.", 404)
    first = payroll.month_of(session, month)
    last = payroll.month_end(first)
    today = clock.today(session)

    worked = set(
        session.scalars(
            select(AttendanceSession.attendance_date).where(
                AttendanceSession.employee_id == employee_id,
                AttendanceSession.attendance_date.between(first, last),
            )
        )
    )
    leave = {
        day.leave_date: day.is_paid
        for day in session.scalars(
            select(LeaveDay).where(
                LeaveDay.employee_id == employee_id, LeaveDay.leave_date.between(first, last)
            )
        )
    }

    days = []
    day = max(first, profile.joining_date)
    end = min(last, profile.left_on or last)
    while day <= end:
        if day not in worked:
            mark = payroll.day_off(leave.get(day), ended=day < today)
            if mark is not None:
                days.append({"date": day, "mark": mark})
        day += timedelta(days=1)
    return {"today": today, "days": days}
