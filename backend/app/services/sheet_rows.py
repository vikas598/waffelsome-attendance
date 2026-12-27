"""One row per record for each tab of the Google Sheet. The first column is the record's ID.

Photos, coordinates and leave reasons are never read into a row, and salary appears only in
the monthly summary.
"""

from collections.abc import Callable
from datetime import datetime
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    AppSettings,
    AttendanceSession,
    EmployeeProfile,
    LeaveDay,
    LeaveRequest,
    MonthlySummary,
    Outlet,
    User,
)
from app.models.enums import RequestStatus, SessionStatus
from app.services import clock, placement

EMPLOYEES_TAB = "Employees"
OUTLETS_TAB = "Outlets"
ATTENDANCE_TAB = "Daily Attendance"
LEAVE_TAB = "Leave Requests"
MONTHLY_TAB = "Monthly Summary"


def _hours(minutes: int) -> float:
    return round(minutes / 60, 2)


def _money(amount: Decimal) -> float:
    return float(amount)


def _word(value: str) -> str:
    return value.replace("_", " ").capitalize()


def _local(session: Session, moment: datetime | None) -> str | None:
    if moment is None:
        return None
    zone = ZoneInfo(session.get_one(AppSettings, 1).timezone)
    return f"{moment.astimezone(zone):%Y-%m-%d %H:%M}"


def _employees(session: Session, ids: list[int]) -> list[list[Any]]:
    homes = placement.home_outlets(session, clock.today(session))
    rows = session.execute(
        select(User, EmployeeProfile)
        .join(EmployeeProfile, EmployeeProfile.user_id == User.id)
        .where(User.id.in_(ids))
        .order_by(User.id)
    )
    return [
        [
            user.id,
            profile.employee_code,
            user.full_name,
            user.phone,
            _word(user.status),
            homes[user.id][1] if user.id in homes else None,
            profile.joining_date.isoformat(),
            profile.left_on and profile.left_on.isoformat(),
        ]
        for user, profile in rows
    ]


def _outlets(session: Session, ids: list[int]) -> list[list[Any]]:
    return [
        [
            outlet.id,
            outlet.name,
            outlet.address,
            outlet.radius_m,
            "Active" if outlet.is_active else "Inactive",
        ]
        for outlet in session.scalars(select(Outlet).where(Outlet.id.in_(ids)).order_by(Outlet.id))
    ]


def _attendance(session: Session, ids: list[int]) -> list[list[Any]]:
    rows = session.execute(
        select(AttendanceSession, User.full_name, EmployeeProfile.employee_code, Outlet.name)
        .join(User, User.id == AttendanceSession.employee_id)
        .join(EmployeeProfile, EmployeeProfile.user_id == AttendanceSession.employee_id)
        .join(Outlet, Outlet.id == AttendanceSession.outlet_id)
        .where(AttendanceSession.id.in_(ids))
        .order_by(AttendanceSession.id)
        # The database works out worked_minutes, so read it again after a checkout.
        .execution_options(populate_existing=True)
    )
    return [
        [
            record.id,
            record.attendance_date.isoformat(),
            code,
            name,
            outlet,
            _local(session, record.check_in_at),
            _local(session, record.check_out_at),
            _hours(record.worked_minutes) if record.status == SessionStatus.COMPLETED else None,
            _hours(record.required_minutes),
            _word(record.status),
            _word(record.source),
        ]
        for record, name, code, outlet in rows
    ]


def _leave(session: Session, ids: list[int]) -> list[list[Any]]:
    days = dict.fromkeys(ids, (0, 0))
    for request_id, total, paid in session.execute(
        select(
            LeaveDay.leave_request_id,
            func.count(),
            func.count().filter(LeaveDay.is_paid),
        )
        .where(LeaveDay.leave_request_id.in_(ids))
        .group_by(LeaveDay.leave_request_id)
    ):
        days[request_id] = (paid, total - paid)
    rows = session.execute(
        select(LeaveRequest, User.full_name, EmployeeProfile.employee_code)
        .join(User, User.id == LeaveRequest.employee_id)
        .join(EmployeeProfile, EmployeeProfile.user_id == LeaveRequest.employee_id)
        .where(LeaveRequest.id.in_(ids))
        .order_by(LeaveRequest.id)
    )
    result = []
    for request, name, code in rows:
        # Nothing is paid or unpaid until the request is decided.
        paid, unpaid = (
            (None, None) if request.status == RequestStatus.PENDING else days[request.id]
        )
        result.append(
            [
                request.id,
                code,
                name,
                request.start_date.isoformat(),
                request.end_date.isoformat(),
                paid,
                unpaid,
                _word(request.status),
                _local(session, request.decided_at),
            ]
        )
    return result


def _monthly(session: Session, ids: list[int]) -> list[list[Any]]:
    rows = session.execute(
        select(MonthlySummary, User.full_name, EmployeeProfile.employee_code, Outlet.name)
        .join(User, User.id == MonthlySummary.employee_id)
        .join(EmployeeProfile, EmployeeProfile.user_id == MonthlySummary.employee_id)
        .join(Outlet, Outlet.id == MonthlySummary.outlet_id)
        .where(MonthlySummary.id.in_(ids))
        .order_by(MonthlySummary.id)
        .execution_options(populate_existing=True)
    )
    return [
        [
            row.id,
            f"{row.month:%Y-%m}",
            row.version,
            "Finalized" if row.reopened_at is None else "Reopened",
            code,
            name,
            outlet,
            _hours(row.required_minutes),
            row.attendance_days,
            row.paid_leave_days,
            row.unpaid_leave_days,
            row.absent_days,
            row.incomplete_days,
            _hours(row.worked_minutes),
            _hours(row.short_minutes),
            _hours(row.overtime_minutes),
            _hours(row.net_minutes),
            _money(row.monthly_salary),
            _money(row.salary_earned),
            _money(row.deduction),
            _money(row.payable),
        ]
        for row, name, code, outlet in rows
    ]


TABS: dict[str, tuple[list[str], Callable[[Session, list[int]], list[list[Any]]]]] = {
    EMPLOYEES_TAB: (
        ["ID", "Code", "Name", "Phone", "Status", "Home outlet", "Joined", "Last working day"],
        _employees,
    ),
    OUTLETS_TAB: (["ID", "Name", "Address", "Radius (m)", "Status"], _outlets),
    ATTENDANCE_TAB: (
        [
            "ID", "Date", "Code", "Employee", "Outlet", "In", "Out", "Worked hours",
            "Required hours", "Status", "Source",
        ],
        _attendance,
    ),
    LEAVE_TAB: (
        [
            "ID", "Code", "Employee", "From", "To", "Paid days", "Unpaid days", "Status",
            "Decided",
        ],
        _leave,
    ),
    MONTHLY_TAB: (
        [
            "ID", "Month", "Version", "State", "Code", "Employee", "Outlet", "Required hours",
            "Attendance days", "Paid leave", "Unpaid leave", "Absent days", "Missed checkouts",
            "Worked hours", "Short hours", "Overtime hours", "Net hours", "Monthly salary",
            "Salary earned", "Deduction", "Payable",
        ],
        _monthly,
    ),
}


def build(session: Session, tab: str, ids: list[int]) -> tuple[list[str], list[list[Any]]]:
    """The tab's header and its rows for these records. An empty cell is an empty string."""
    header, rows = TABS[tab]
    # Google leaves a cell as it was for a null, so a cleared value has to be written as "".
    return header, [["" if cell is None else cell for cell in row] for row in rows(session, ids)]
