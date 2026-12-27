"""The monthly calculation. Today is 10 March 2026 unless a test says otherwise."""

from datetime import date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import AttendanceSession, EmployeeProfile
from app.models.enums import SessionStatus
from app.services import payroll
from tests.helpers import (
    SetTime,
    Staff,
    add_outlet,
    approve,
    approve_leave,
    pending_employee,
    request_leave,
    work,
)

FEBRUARY = date(2026, 2, 1)  # 28 days
APRIL = date(2026, 4, 1)  # 30 days


def one(db: Session, employee_id: int, month: date) -> payroll.Figures:
    (figures,) = payroll.calculate(db, month, employee_id)
    return figures


def money(figures: payroll.Figures) -> tuple[str, str, str]:
    return tuple(str(v) for v in (figures.salary_earned, figures.deduction, figures.payable))


def days(month: date, first: int, last: int, *, but: tuple[int, ...] = ()) -> list[date]:
    return [month.replace(day=n) for n in range(first, last + 1) if n not in but]


def joiner(client: TestClient, staff: Staff, joining: str) -> int:
    employee_id = pending_employee(client, staff.admin, phone="+919000000003")
    response = approve(
        client, staff.admin, employee_id, outlet_id=staff.outlet_id, joining_date=joining
    )
    assert response.status_code == 200, response.text
    return employee_id


def test_two_absent_days_are_deducted_at_a_26th_each(db: Session, staff: Staff) -> None:
    work(db, staff, days(FEBRUARY, 1, 28, but=(5, 6)))

    figures = one(db, staff.id, FEBRUARY)

    assert (figures.attendance_days, figures.absent_days) == (26, 2)
    assert money(figures) == ("15000.00", "1153.85", "13846.15")


def test_a_fully_absent_month_pays_nothing_and_never_less(db: Session, staff: Staff) -> None:
    figures = one(db, staff.id, FEBRUARY)

    assert figures.absent_days == 28  # 28 x 15000 / 26 is more than the salary
    assert money(figures) == ("15000.00", "15000.00", "0.00")


def test_overtime_and_short_time_do_not_change_salary(db: Session, staff: Staff) -> None:
    work(db, staff, days(FEBRUARY, 1, 14), hours=10)
    work(db, staff, days(FEBRUARY, 15, 28), hours=5)

    figures = one(db, staff.id, FEBRUARY)

    assert (figures.overtime_minutes, figures.short_minutes) == (14 * 120, 14 * 180)
    assert figures.net_minutes == 14 * 120 - 14 * 180
    assert figures.full_shift_days == 14
    assert figures.required_minutes == 28 * 480
    assert money(figures) == ("15000.00", "0.00", "15000.00")


def test_days_before_joining_are_not_absent_and_the_month_is_pro_rated(
    client: TestClient, db: Session, staff: Staff, at: SetTime
) -> None:
    employee_id = joiner(client, staff, "2026-04-16")
    at(10, 18, month=5)

    nothing = one(db, employee_id, APRIL)
    assert nothing.absent_days == 15  # 16 to 30 April only

    work(db, Staff(staff.admin, {}, employee_id, staff.outlet_id), days(APRIL, 16, 30))
    figures = one(db, employee_id, APRIL)

    assert figures.absent_days == 0
    assert money(figures) == ("7500.00", "0.00", "7500.00")
    assert payroll.calculate(db, date(2026, 3, 1), employee_id) == []


def test_a_raise_mid_month_splits_the_month_by_days(
    client: TestClient, db: Session, staff: Staff, at: SetTime
) -> None:
    at(16, 12, month=4)
    response = client.post(
        f"/api/v1/admin/employees/{staff.id}/salary",
        headers=staff.admin,
        json={"monthly_amount": "18000", "effective_from": "2026-04-16", "reason": "Raise"},
    )
    assert response.status_code == 200, response.text
    at(10, 18, month=5)
    work(db, staff, days(APRIL, 1, 30))

    figures = one(db, staff.id, APRIL)
    assert money(figures) == ("16500.00", "0.00", "16500.00")
    assert figures.monthly_salary == Decimal("18000.00")

    # One absence on each side of the raise costs that day's salary, rounded once.
    for day in (date(2026, 4, 10), date(2026, 4, 20)):
        db.query(AttendanceSession).filter_by(employee_id=staff.id, attendance_date=day).delete()
    db.commit()

    assert money(one(db, staff.id, APRIL)) == ("16500.00", "1269.23", "15230.77")


def test_a_leaver_is_paid_up_to_their_last_working_day(db: Session, staff: Staff) -> None:
    db.get_one(EmployeeProfile, staff.id).left_on = date(2026, 2, 10)
    db.commit()
    work(db, staff, days(FEBRUARY, 1, 8))

    figures = one(db, staff.id, FEBRUARY)

    assert figures.absent_days == 2  # the 9th and 10th; later days are not expected
    assert money(figures) == ("5357.14", "1153.85", "4203.29")
    assert payroll.calculate(db, date(2026, 3, 1), staff.id) == []


def test_suspended_days_are_absent(client: TestClient, db: Session, staff: Staff) -> None:
    response = client.post(
        f"/api/v1/admin/employees/{staff.id}/status",
        headers=staff.admin,
        json={"action": "suspend", "reason": "Test"},
    )
    assert response.status_code == 200, response.text

    assert one(db, staff.id, FEBRUARY).absent_days == 28


def test_a_month_in_progress_counts_absence_only_for_ended_days(
    client: TestClient, db: Session, staff: Staff
) -> None:
    # Five days of leave later in March: four paid, one unpaid, all counted already.
    requested = request_leave(client, staff.headers, "2026-03-11", "2026-03-15").json()
    assert approve_leave(client, staff.admin, requested["id"]).status_code == 200
    work(db, staff, [date(2026, 3, 10)])

    figures = one(db, staff.id, date(2026, 3, 1))

    assert figures.absent_days == 9  # 1 to 9 March; today has a check-in
    assert (figures.paid_leave_days, figures.unpaid_leave_days) == (4, 1)
    assert figures.attendance_days == 1
    assert (figures.expected_days, figures.ended_full_shift_days) == (9, 0)
    assert money(figures) == ("15000.00", "5769.23", "9230.77")


def test_incomplete_and_open_days_have_no_hours_and_are_not_absent(
    db: Session, staff: Staff
) -> None:
    zone = ZoneInfo("Asia/Kolkata")
    for day, status in ((8, SessionStatus.INCOMPLETE), (9, SessionStatus.OPEN)):
        db.add(
            AttendanceSession(
                employee_id=staff.id,
                outlet_id=staff.outlet_id,
                attendance_date=date(2026, 3, day),
                status=status,
                check_in_at=datetime(2026, 3, day, 9, tzinfo=zone),
                required_minutes=480,
                red_below_pct=75,
            )
        )
    db.commit()

    figures = one(db, staff.id, date(2026, 3, 1))

    # The open one on the 9th is past the 14 hour cutoff, so it counts as incomplete.
    assert (figures.attendance_days, figures.incomplete_days) == (2, 2)
    assert figures.absent_days == 7
    assert (figures.worked_minutes, figures.required_minutes, figures.short_minutes) == (0, 0, 0)


def test_the_outlet_is_the_home_outlet_at_the_end_of_the_month(
    client: TestClient, db: Session, staff: Staff, at: SetTime
) -> None:
    second = add_outlet(client, staff.admin, name="Second outlet")["id"]
    at(16, 12, month=4)
    response = client.post(
        f"/api/v1/admin/employees/{staff.id}/transfer",
        headers=staff.admin,
        json={"outlet_id": second, "start_date": (date(2026, 4, 16)).isoformat()},
    )
    assert response.status_code == 200, response.text

    assert one(db, staff.id, APRIL).outlet_id == second
    assert one(db, staff.id, APRIL - timedelta(days=31)).outlet_id == staff.outlet_id
