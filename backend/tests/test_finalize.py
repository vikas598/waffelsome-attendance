"""Finalizing and reopening a month. It is 3 March 2026, so February has ended."""

from datetime import date
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import AttendanceSession, AuditLog, LeaveRequest, MonthlySummary, User
from app.models.enums import SessionStatus, UserRole
from app.services import finalize, payroll
from tests.helpers import (
    SetTime,
    Staff,
    approve,
    approve_leave,
    check_in,
    leave_preview,
    pending_employee,
    request_leave,
    work,
)

FEBRUARY = date(2026, 2, 1)


@pytest.fixture
def march(at: SetTime, staff: Staff) -> Staff:
    at(3, 12)
    return staff


def admin_id(db: Session) -> int:
    return db.scalar(select(User.id).where(User.role == UserRole.ADMIN))


def run(db: Session, month: date = FEBRUARY) -> str:
    """Finalize, and say what happened."""
    try:
        finalize.finalize(db, actor_id=admin_id(db), month=month)
    except AppError as refused:
        db.rollback()
        return refused.code
    return "finalized"


def reopen(db: Session, reason: str = "A day was wrong") -> None:
    finalize.reopen(db, actor_id=admin_id(db), month=FEBRUARY, reason=reason)


def stored(db: Session) -> list[MonthlySummary]:
    return list(db.scalars(select(MonthlySummary).order_by(MonthlySummary.version)))


def missed_checkin(client: TestClient, staff: Staff, day: str):
    return client.post(
        "/api/v1/me/corrections",
        headers=staff.headers,
        json={
            "type": "missed_checkin",
            "attendance_date": day,
            "check_in_time": "09:00",
            "check_out_time": "17:00",
            "reason": "Forgot",
        },
    )


def test_finalizing_stores_the_figures_and_they_stay(db: Session, march: Staff) -> None:
    work(db, march, [date(2026, 2, n) for n in range(1, 27)])

    assert run(db) == "finalized"
    (row,) = stored(db)
    assert (row.version, row.attendance_days, row.absent_days) == (1, 26, 2)
    assert (row.salary_earned, row.deduction, row.payable) == (
        Decimal("15000.00"),
        Decimal("1153.85"),
        Decimal("13846.15"),
    )
    assert row.required_minutes == 26 * 480

    # Whatever changes underneath, the finalized figures are what is read.
    work(db, march, [date(2026, 2, 27)])
    finalized, (figures,) = payroll.month_figures(db, FEBRUARY)
    assert finalized and figures.absent_days == 2 and str(figures.payable) == "13846.15"
    assert figures.employee_code == "WF001" and figures.expected_days == 28


def test_finalizing_keeps_the_short_time_deduction(db: Session, march: Staff) -> None:
    work(db, march, [date(2026, 2, n) for n in range(1, 27)])
    work(db, march, [date(2026, 2, n) for n in (27, 28)], hours=4)

    assert run(db) == "finalized"
    (row,) = stored(db)
    assert (row.short_deduction, row.deduction) == (Decimal("576.92"), Decimal("576.92"))
    _, (figures,) = payroll.month_figures(db, FEBRUARY)
    assert figures.short_deduction == Decimal("576.92")


def test_only_an_ended_month_can_be_finalized(db: Session, march: Staff) -> None:
    assert run(db, date(2026, 3, 1)) == "INVALID_DATE"
    assert run(db, date(2025, 12, 1)) == "INVALID_DATE"  # nobody was employed yet
    assert stored(db) == []


def test_a_month_is_finalized_once(db: Session, march: Staff) -> None:
    assert run(db) == "finalized"
    assert run(db) == "MONTH_FINALIZED"


def test_waiting_requests_block_finalizing(
    client: TestClient, db: Session, march: Staff
) -> None:
    leave_id = request_leave(client, march.headers, "2026-02-27", "2026-02-27").json()["id"]
    missed = missed_checkin(client, march, "2026-02-26")
    assert missed.status_code == 201, missed.text

    with pytest.raises(AppError) as refused:
        finalize.finalize(db, actor_id=admin_id(db), month=FEBRUARY)
    db.rollback()
    assert refused.value.code == "PENDING_REQUESTS"
    assert refused.value.extra["requests"] == [
        {"kind": "leave", "employee_name": "Test Employee", "date": "2026-02-27"},
        {"kind": "missed check-in", "employee_name": "Test Employee", "date": "2026-02-26"},
    ]

    for path in (f"leaves/{leave_id}", f"corrections/{missed.json()['id']}"):
        response = client.post(f"/api/v1/admin/{path}/reject", headers=march.admin, json={})
        assert response.status_code == 200, response.text
    assert run(db) == "finalized"


def test_an_open_shift_from_the_last_day_blocks_until_the_cutoff(
    client: TestClient, db: Session, march: Staff, at: SetTime
) -> None:
    at(28, 18, month=2)
    assert check_in(client, march).status_code == 201
    at(1, 7, month=3)  # 13 hours later, in the next attendance day

    assert run(db) == "STILL_CHECKED_IN"

    at(1, 9, month=3)
    assert run(db) == "finalized"
    assert db.scalar(select(AttendanceSession.status)) == SessionStatus.INCOMPLETE
    assert stored(db)[0].incomplete_days == 1


def test_reopening_keeps_both_versions(client: TestClient, db: Session, march: Staff) -> None:
    assert run(db) == "finalized"
    reopen(db)
    work(db, march, [date(2026, 2, n) for n in range(1, 29)])
    assert run(db) == "finalized"

    first, second = stored(db)
    assert (first.version, first.payable, first.reopen_reason) == (
        1,
        Decimal("0.00"),
        "A day was wrong",
    )
    assert first.reopened_at is not None and first.reopened_by == admin_id(db)
    assert (second.version, second.payable, second.reopened_at) == (
        2,
        Decimal("15000.00"),
        None,
    )
    log = db.scalars(
        select(AuditLog).where(AuditLog.entity == "month").order_by(AuditLog.id)
    ).all()
    assert [entry.action for entry in log] == [
        "month_finalized",
        "month_reopened",
        "month_finalized",
    ]
    assert log[1].before_data["employees"][0]["deduction"] == "15000.00"
    assert log[2].after_data["employees"][0]["version"] == 2


def test_only_a_finalized_month_can_be_reopened(db: Session, march: Staff) -> None:
    with pytest.raises(AppError) as refused:
        reopen(db)
    assert refused.value.code == "MONTH_NOT_FINALIZED"


def test_new_requests_for_a_finalized_month_are_refused(
    client: TestClient, db: Session, march: Staff
) -> None:
    assert run(db) == "finalized"

    for response in (
        leave_preview(client, march.headers, "2026-02-27", "2026-02-27"),
        request_leave(client, march.headers, "2026-02-27", "2026-03-02"),
        missed_checkin(client, march, "2026-02-27"),
    ):
        assert (response.status_code, response.json()["code"]) == (409, "MONTH_FINALIZED")
    assert missed_checkin(client, march, "2026-03-02").status_code == 201


def test_approving_a_request_for_a_finalized_month_is_refused(
    client: TestClient, db: Session, march: Staff
) -> None:
    # Finalizing refuses while requests wait, so this one is made straight in the database.
    assert run(db) == "finalized"
    request = LeaveRequest(
        employee_id=march.id, start_date=date(2026, 2, 27), end_date=date(2026, 2, 27)
    )
    db.add(request)
    db.commit()

    response = approve_leave(client, march.admin, request.id)

    assert (response.status_code, response.json()["code"]) == (409, "MONTH_FINALIZED")


def test_joining_and_leaving_dates_cannot_reach_a_finalized_month(
    client: TestClient, db: Session, march: Staff
) -> None:
    assert run(db) == "finalized"
    newcomer = pending_employee(client, march.admin, phone="+919000000003")
    for joining in ("2026-02-20", "2026-01-15"):
        response = approve(
            client, march.admin, newcomer, outlet_id=march.outlet_id, joining_date=joining
        )
        assert response.json()["code"] == "MONTH_FINALIZED", joining

    def deactivate(last_day: str):
        return client.post(
            f"/api/v1/admin/employees/{march.id}/status",
            headers=march.admin,
            json={"action": "deactivate", "last_working_day": last_day},
        )

    assert deactivate("2026-02-28").json()["code"] == "MONTH_FINALIZED"
    assert deactivate("2026-03-02").status_code == 200
    response = approve(
        client, march.admin, newcomer, outlet_id=march.outlet_id, joining_date="2026-03-01"
    )
    assert response.status_code == 200, response.text


def test_reactivating_cannot_reach_a_finalized_month(
    client: TestClient, db: Session, march: Staff
) -> None:
    def set_status(**body: str):
        return client.post(
            f"/api/v1/admin/employees/{march.id}/status", headers=march.admin, json=body
        )

    assert set_status(action="deactivate", last_working_day="2026-02-10").status_code == 200
    assert run(db) == "finalized"

    response = set_status(action="reactivate")

    assert (response.status_code, response.json()["code"]) == (409, "MONTH_FINALIZED")
