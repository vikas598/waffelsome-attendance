"""What admins see of a month: payroll, performance, the dashboard and the CSV download."""

import csv
import io
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from fractions import Fraction
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    AppSettings,
    AttendanceCorrection,
    AttendanceSession,
    EmployeeProfile,
    LeaveDay,
    LeaveRequest,
    Outlet,
    User,
)
from app.models.enums import AccountStatus, RequestStatus, SessionStatus, UserRole
from app.services import attendance, clock, finalize, payroll

LEADERS = 5


def payroll_view(session: Session, month: date) -> dict[str, Any]:
    finalized, rows = payroll.month_figures(session, month)
    return {
        "month": month,
        "finalized": finalized,
        "ended": payroll.month_end(month) < clock.today(session),
        "rows": rows,
        "totals": {
            name: sum((getattr(row, name) for row in rows), Decimal(0))
            for name in ("salary_earned", "deduction", "payable")
        },
        "waiting": [] if finalized else finalize.waiting(session, month),
    }


def performance(
    session: Session, month: date, *, outlet_id: int | None, sort: str
) -> dict[str, Any]:
    finalized, rows = payroll.month_figures(session, month)
    if outlet_id is not None:
        rows = [row for row in rows if row.outlet_id == outlet_id]
    if sort == "overtime":
        rows = sorted(rows, key=lambda row: -row.overtime_minutes)  # ties stay by name
    return {"month": month, "finalized": finalized, "rows": rows}


def _today_counts(session: Session) -> dict[str, Any]:
    today = clock.today(session)
    active = set(
        session.scalars(
            select(User.id)
            .join(EmployeeProfile, EmployeeProfile.user_id == User.id)
            .where(User.status == AccountStatus.ACTIVE, EmployeeProfile.joining_date <= today)
        )
    )
    present = set(
        session.scalars(
            select(AttendanceSession.employee_id).where(AttendanceSession.attendance_date == today)
        )
    )
    on_leave = set(
        session.scalars(select(LeaveDay.employee_id).where(LeaveDay.leave_date == today))
    )

    def count(model, *conditions) -> int:
        return session.scalar(select(func.count()).select_from(model).where(*conditions))

    return {
        "date": today,
        "employees": count(
            User, User.role == UserRole.EMPLOYEE, User.status == AccountStatus.ACTIVE
        ),
        "active_outlets": count(Outlet, Outlet.is_active),
        "present": len(present),
        "on_leave": len((on_leave & active) - present),
        "not_in": len(active - present - on_leave),
        "pending_approvals": count(
            User, User.role == UserRole.EMPLOYEE, User.status == AccountStatus.PENDING
        ),
        "pending_leaves": count(LeaveRequest, LeaveRequest.status == RequestStatus.PENDING),
        "pending_corrections": count(
            AttendanceCorrection, AttendanceCorrection.status == RequestStatus.PENDING
        ),
    }


def _balance() -> dict[str, int]:
    return dict.fromkeys(
        ("attendance_days", "incomplete_days", "short_minutes", "overtime_minutes", "net_minutes"),
        0,
    )


def _outlet_balances(session: Session, month: date) -> list[dict[str, Any]]:
    """Each day counts at the outlet where it was worked."""
    session.get_one(AppSettings, 1)  # read once, not once per session below
    now = clock.now()
    totals: dict[int, dict[str, int]] = defaultdict(_balance)
    for record in session.scalars(
        select(AttendanceSession).where(
            AttendanceSession.attendance_date.between(month, payroll.month_end(month))
        )
    ):
        total = totals[record.outlet_id]
        total["attendance_days"] += 1
        status = attendance.status_of(session, record, now)
        if status == SessionStatus.INCOMPLETE:
            total["incomplete_days"] += 1
        elif status == SessionStatus.COMPLETED:
            _, short, overtime = attendance.balance(record)
            total["short_minutes"] += short
            total["overtime_minutes"] += overtime
            total["net_minutes"] += overtime - short
    return [
        {"outlet_id": outlet.id, "outlet_name": outlet.name, **totals.get(outlet.id, _balance())}
        for outlet in session.scalars(select(Outlet).order_by(func.lower(Outlet.name), Outlet.id))
        if outlet.is_active or outlet.id in totals
    ]


def _best(rows: list[payroll.Figures], ended_days: int) -> tuple[int | None, list[payroll.Figures]]:
    """The highest share of expected days with a full shift, and everyone who has it.

    Only those expected on at least half of the month's ended days take part.
    """
    scores = {
        row.employee_id: Fraction(row.ended_full_shift_days, row.expected_days)
        for row in rows
        if row.expected_days > 0 and row.expected_days * 2 >= ended_days
    }
    top = max(scores.values(), default=0)
    if not top:
        return None, []
    return round(top * 100), [row for row in rows if scores.get(row.employee_id) == top]


def overview(session: Session, month: date) -> dict[str, Any]:
    finalized, rows = payroll.month_figures(session, month)
    outlets = _outlet_balances(session, month)
    company = _balance()
    for outlet in outlets:
        for name in company:
            company[name] += outlet[name]
    last_ended = min(payroll.month_end(month), clock.today(session) - timedelta(days=1))
    percent, best = _best(rows, (last_ended - month).days + 1)
    leaders = sorted(
        (row for row in rows if row.overtime_minutes), key=lambda row: -row.overtime_minutes
    )
    return {
        "month": month,
        "finalized": finalized,
        "today": _today_counts(session),
        "company": company,
        "outlets": outlets,
        "best_percent": percent,
        "best": [
            {
                "employee_id": row.employee_id,
                "employee_name": row.employee_name,
                "employee_code": row.employee_code,
                "full_shift_days": row.ended_full_shift_days,
                "expected_days": row.expected_days,
            }
            for row in best
        ],
        "overtime_leaders": [
            {
                "employee_id": row.employee_id,
                "employee_name": row.employee_name,
                "employee_code": row.employee_code,
                "overtime_minutes": row.overtime_minutes,
            }
            for row in leaders[:LEADERS]
        ],
    }


def _text(value: str) -> str:
    """A spreadsheet must show a name, never run it as a formula."""
    return f"'{value}" if value.startswith(("=", "+", "-", "@", "\t", "\r")) else value


def _hours(minutes: int) -> str:
    return f"{minutes / 60:.2f}"


def monthly_csv(session: Session, month: date) -> str:
    finalized, rows = payroll.month_figures(session, month)
    out = io.StringIO()
    out.write("\ufeff")  # tells Excel the file is UTF-8
    writer = csv.writer(out)
    writer.writerow(
        [
            "Employee code", "Employee", "Outlet", "Month", "Figures",
            "Attendance days", "Paid leave", "Unpaid leave", "Absent days", "Missed checkouts",
            "Required hours", "Worked hours", "Short hours", "Overtime hours", "Net hours",
            "Monthly salary", "Salary earned",
            "Short time deduction", "Deduction", "Estimated payable",
        ]
    )
    for row in rows:
        writer.writerow(
            [
                row.employee_code,
                _text(row.employee_name),
                _text(row.outlet_name),
                f"{month:%Y-%m}",
                "Finalized" if finalized else "Estimate",
                row.attendance_days,
                row.paid_leave_days,
                row.unpaid_leave_days,
                row.absent_days,
                row.incomplete_days,
                _hours(row.required_minutes),
                _hours(row.worked_minutes),
                _hours(row.short_minutes),
                _hours(row.overtime_minutes),
                _hours(row.net_minutes),
                f"{row.monthly_salary:.2f}",
                f"{row.salary_earned:.2f}",
                f"{row.short_deduction:.2f}",
                f"{row.deduction:.2f}",
                f"{row.payable:.2f}",
            ]
        )
    return out.getvalue()
