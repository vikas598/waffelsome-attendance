"""What a month adds up to for each employee: days, hours and the salary estimate.

An ended day from the joining date to the last working day with no check-in and no approved
leave is absent. Money is rounded once, at the end (docs/DECISIONS.md).
"""

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models import (
    AppSettings,
    AttendanceSession,
    EmployeeProfile,
    LeaveDay,
    Outlet,
    OutletAssignment,
    Salary,
    User,
)
from app.models.enums import SessionStatus
from app.services import attendance, clock

PAISE = Decimal("0.01")


@dataclass
class Figures:
    """One employee's month."""

    employee_id: int
    employee_name: str
    employee_code: str
    outlet_id: int
    outlet_name: str
    monthly_salary: Decimal  # the salary at the end of the month
    salary_earned: Decimal
    deduction: Decimal
    payroll_divisor: int
    attendance_days: int = 0
    full_shift_days: int = 0
    paid_leave_days: int = 0
    unpaid_leave_days: int = 0
    absent_days: int = 0
    incomplete_days: int = 0
    worked_minutes: int = 0
    required_minutes: int = 0
    short_minutes: int = 0
    overtime_minutes: int = 0
    # For the best performer, ended days only: the days worked or missed, and the full ones.
    expected_days: int = 0
    ended_full_shift_days: int = 0

    @property
    def payable(self) -> Decimal:
        return self.salary_earned - self.deduction

    @property
    def net_minutes(self) -> int:
        return self.overtime_minutes - self.short_minutes


def month_end(month: date) -> date:
    return (month + timedelta(days=31)).replace(day=1) - timedelta(days=1)


def _paise(amount: Decimal) -> Decimal:
    return amount.quantize(PAISE, rounding=ROUND_HALF_UP)


def _by_employee(rows) -> dict[int, list]:
    grouped: dict[int, list] = {}
    for row in rows:
        grouped.setdefault(row.employee_id, []).append(row)
    return grouped


def calculate(session: Session, month: date, employee_id: int | None = None) -> list[Figures]:
    """Live figures for everyone employed at some time in the month, by name.

    `month` is its first day. A few queries for the whole company, never one per employee.
    """
    first, last = month, month_end(month)
    conditions = [
        EmployeeProfile.joining_date <= last,
        or_(EmployeeProfile.left_on.is_(None), EmployeeProfile.left_on >= first),
    ]
    if employee_id is not None:
        conditions.append(EmployeeProfile.user_id == employee_id)
    people = session.execute(
        select(EmployeeProfile, User.full_name)
        .join(User, User.id == EmployeeProfile.user_id)
        .where(*conditions)
        .order_by(func.lower(User.full_name), User.id)
    ).all()
    if not people:
        return []
    ids = [profile.user_id for profile, _ in people]

    # Held so that the status of each session is worked out without another query.
    settings = session.get_one(AppSettings, 1)
    today, now = clock.today(session), clock.now()
    sessions = {
        (record.employee_id, record.attendance_date): record
        for record in session.scalars(
            select(AttendanceSession).where(
                AttendanceSession.employee_id.in_(ids),
                AttendanceSession.attendance_date.between(first, last),
            )
        )
    }
    leave = {
        (day.employee_id, day.leave_date): day.is_paid
        for day in session.scalars(
            select(LeaveDay).where(
                LeaveDay.employee_id.in_(ids), LeaveDay.leave_date.between(first, last)
            )
        )
    }
    salaries = _by_employee(
        session.scalars(
            select(Salary).where(Salary.employee_id.in_(ids)).order_by(Salary.effective_from)
        )
    )
    homes = _by_employee(
        session.execute(
            select(
                OutletAssignment.employee_id,
                OutletAssignment.start_date,
                Outlet.id,
                Outlet.name,
            )
            .join(Outlet, Outlet.id == OutletAssignment.outlet_id)
            .where(
                OutletAssignment.employee_id.in_(ids), OutletAssignment.is_temporary.is_(False)
            )
            .order_by(OutletAssignment.start_date)
        )
    )

    result = []
    for profile, name in people:
        person = profile.user_id
        start = max(first, profile.joining_date)
        end = min(last, profile.left_on or last)
        history = salaries[person]

        def salary_on(day: date) -> Decimal:
            in_force = [row for row in history if row.effective_from <= day]
            return (in_force[-1] if in_force else history[0]).monthly_amount

        home = [row for row in homes[person] if row.start_date <= end] or homes[person][:1]
        figures = Figures(
            employee_id=person,
            employee_name=name,
            employee_code=profile.employee_code,
            outlet_id=home[-1].id,
            outlet_name=home[-1].name,
            monthly_salary=salary_on(end),
            salary_earned=Decimal(0),
            deduction=Decimal(0),
            payroll_divisor=settings.payroll_divisor,
        )
        earned = lost = Decimal(0)  # in whole salaries per day, divided at the end
        day = start
        while day <= end:
            rate = salary_on(day)
            earned += rate
            ended = day < today
            record = sessions.get((person, day))
            paid = leave.get((person, day))
            if record is not None:
                figures.attendance_days += 1
                figures.expected_days += ended
                status = attendance.status_of(session, record, now)
                if status == SessionStatus.INCOMPLETE:
                    figures.incomplete_days += 1
                elif status == SessionStatus.COMPLETED:
                    worked, short, overtime = attendance.balance(record)
                    full = worked >= record.required_minutes
                    figures.worked_minutes += worked
                    figures.required_minutes += record.required_minutes
                    figures.short_minutes += short
                    figures.overtime_minutes += overtime
                    figures.full_shift_days += full
                    figures.ended_full_shift_days += full and ended
            elif paid is True:
                figures.paid_leave_days += 1
            elif paid is False:
                figures.unpaid_leave_days += 1
                lost += rate
            elif ended:
                figures.absent_days += 1
                figures.expected_days += 1
                lost += rate
            day += timedelta(days=1)

        figures.salary_earned = _paise(earned / ((last - first).days + 1))
        figures.deduction = min(_paise(lost / settings.payroll_divisor), figures.salary_earned)
        result.append(figures)
    return result
