"""Asking for leave. The clock is at 6 PM on 10 March 2026 (the `staff` fixture)."""

from datetime import date

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import EmployeeProfile, LeaveRequest, Notification, SheetSyncJob
from tests.helpers import (
    Staff,
    approve,
    check_in,
    leave_preview,
    login,
    pending_employee,
    request_leave,
)

LEAVES = "/api/v1/me/leaves"


def count(db: Session, model: type, *where) -> int:
    return db.scalar(select(func.count()).select_from(model).where(*where))


def test_preview_says_how_many_days_are_paid_and_unpaid(client: TestClient, staff: Staff) -> None:
    response = leave_preview(client, staff.headers, "2026-03-12", "2026-03-17")

    assert response.status_code == 200, response.text
    assert (response.json()["days"], response.json()["paid"], response.json()["unpaid"]) == (6, 4, 2)


def test_each_month_has_its_own_paid_days(client: TestClient, staff: Staff) -> None:
    preview = leave_preview(client, staff.headers, "2026-03-27", "2026-04-05").json()

    assert [(m["month"], m["requested"], m["paid"], m["unpaid"]) for m in preview["months"]] == [
        ("2026-03-01", 5, 4, 1),
        ("2026-04-01", 5, 4, 1),
    ]


def test_dates_that_cannot_be_requested(client: TestClient, staff: Staff) -> None:
    def code(start: str, end: str) -> str:
        return leave_preview(client, staff.headers, start, end).json().get("code", "OK")

    assert code("2026-03-03", "2026-03-03") == "OK"  # 7 days back
    assert code("2026-03-02", "2026-03-02") == "INVALID_DATE"
    assert code("2026-03-12", "2026-03-11") == "INVALID_DATE"
    assert code("2026-03-11", "2026-04-10") == "OK"  # 31 days
    assert code("2026-03-11", "2026-04-11") == "INVALID_DATE"


def test_no_leave_before_the_joining_date(client: TestClient, db: Session, staff: Staff) -> None:
    db.get(EmployeeProfile, staff.id).joining_date = date(2026, 3, 9)
    db.commit()

    assert leave_preview(client, staff.headers, "2026-03-08", "2026-03-09").status_code == 422
    assert leave_preview(client, staff.headers, "2026-03-09", "2026-03-09").status_code == 200


def test_no_leave_for_a_day_already_worked(client: TestClient, staff: Staff) -> None:
    assert check_in(client, staff).status_code == 201

    response = request_leave(client, staff.headers, "2026-03-10", "2026-03-12")

    assert response.status_code == 422
    assert "10 Mar 2026" in response.json()["message"]


def test_a_request_waits_for_an_admin(client: TestClient, db: Session, staff: Staff) -> None:
    response = request_leave(client, staff.headers, "2026-03-12", "2026-03-13", reason="Family")

    assert response.status_code == 201, response.text
    assert response.json()["status"] == "pending"
    assert response.json()["days"] == []
    alert = db.scalar(select(Notification).where(Notification.type == "leave_requested"))
    assert "Family" in alert.message
    assert count(db, SheetSyncJob, SheetSyncJob.tab == "Leave Requests") == 1

    mine = client.get(LEAVES, headers=staff.headers).json()
    assert mine["balance"] == {"month": "2026-03-01", "allowance": 4, "used": 0, "paid_left": 4}
    assert [item["id"] for item in mine["requests"]] == [response.json()["id"]]


def test_overlapping_requests_are_refused(client: TestClient, db: Session, staff: Staff) -> None:
    assert request_leave(client, staff.headers, "2026-03-12", "2026-03-14").status_code == 201

    response = request_leave(client, staff.headers, "2026-03-14", "2026-03-15")

    assert response.status_code == 409
    assert response.json()["code"] == "LEAVE_OVERLAP"
    assert count(db, LeaveRequest) == 1
    assert request_leave(client, staff.headers, "2026-03-15", "2026-03-15").status_code == 201


def test_a_pending_request_can_be_cancelled_even_when_past(
    client: TestClient, staff: Staff
) -> None:
    request = request_leave(client, staff.headers, "2026-03-05", "2026-03-06").json()
    assert request["can_cancel"] is True

    response = client.post(f"{LEAVES}/{request['id']}/cancel", headers=staff.headers)

    assert response.status_code == 200, response.text
    assert response.json()["status"] == "cancelled"
    again = client.post(f"{LEAVES}/{request['id']}/cancel", headers=staff.headers)
    assert again.json()["code"] == "REQUEST_NOT_PENDING"
    assert request_leave(client, staff.headers, "2026-03-05", "2026-03-06").status_code == 201


def test_nobody_can_cancel_someone_elses_request(client: TestClient, staff: Staff) -> None:
    request = request_leave(client, staff.headers, "2026-03-12", "2026-03-12").json()
    other = pending_employee(client, staff.admin, phone="+919000000003")
    approve(client, staff.admin, other, outlet_id=staff.outlet_id, joining_date="2026-01-01")
    theirs = login(client, "+919000000003")

    response = client.post(f"{LEAVES}/{request['id']}/cancel", headers=theirs)

    assert response.status_code == 404
    assert client.get(LEAVES, headers=theirs).json()["requests"] == []


def test_leave_routes_are_for_employees(client: TestClient, staff: Staff) -> None:
    assert client.get(LEAVES, headers=staff.admin).status_code == 403
    assert client.get(LEAVES).status_code == 401
