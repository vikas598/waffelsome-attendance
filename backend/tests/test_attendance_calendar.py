"""Which days of a month are leave or absent. Today is 10 March 2026 unless a test says otherwise."""

from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.services import payroll
from tests.helpers import (
    Staff,
    approve,
    approve_leave,
    login,
    pending_employee,
    request_leave,
    work,
)

MINE = "/api/v1/me/attendance/calendar"
ADMINS = "/api/v1/admin/attendance/calendar"


def march(*numbers: int) -> list[str]:
    return [date(2026, 3, n).isoformat() for n in numbers]


def calendar(client: TestClient, staff: Staff, month: str = "2026-03") -> dict:
    response = client.get(f"{MINE}?month={month}", headers=staff.headers)
    assert response.status_code == 200, response.text
    return response.json()


def marked(body: dict, mark: str) -> list[str]:
    return [day["date"] for day in body["days"] if day["mark"] == mark]


def take_leave(client: TestClient, staff: Staff, start: str, end: str) -> None:
    request = request_leave(client, staff.headers, start, end)
    assert request.status_code == 201, request.text
    approved = approve_leave(client, staff.admin, request.json()["id"])
    assert approved.status_code == 200, approved.text


def test_ended_days_with_nothing_are_absent_but_today_is_not(
    client: TestClient, db: Session, staff: Staff
) -> None:
    work(db, staff, [date(2026, 3, 1), date(2026, 3, 3)])

    body = calendar(client, staff)

    assert body["today"] == "2026-03-10"
    assert marked(body, "absent") == march(2, 4, 5, 6, 7, 8, 9)
    # Worked days come from the history endpoint, and the days to come have nothing yet.
    assert [day["date"] for day in body["days"]] == march(2, 4, 5, 6, 7, 8, 9)


def test_leave_is_paid_then_unpaid_and_shows_before_the_day_comes(
    client: TestClient, staff: Staff
) -> None:
    # Four paid days a month: the two latest of these six are unpaid.
    take_leave(client, staff, "2026-03-08", "2026-03-13")

    body = calendar(client, staff)

    assert marked(body, "paid_leave") == march(8, 9, 10, 11)
    assert marked(body, "unpaid_leave") == march(12, 13)
    assert marked(body, "absent") == march(1, 2, 3, 4, 5, 6, 7)


def test_nothing_is_marked_before_joining_or_after_leaving(
    client: TestClient, staff: Staff
) -> None:
    phone = "+919000000003"
    joiner = pending_employee(client, staff.admin, phone=phone)
    response = approve(
        client, staff.admin, joiner, outlet_id=staff.outlet_id, joining_date="2026-03-04"
    )
    assert response.status_code == 200, response.text
    path = f"{ADMINS}?employee_id={joiner}&month=2026-03"

    body = client.get(path, headers=staff.admin).json()
    assert marked(body, "absent") == march(4, 5, 6, 7, 8, 9)
    assert client.get(
        f"{ADMINS}?employee_id={joiner}&month=2026-02", headers=staff.admin
    ).json()["days"] == []

    left = client.post(
        f"/api/v1/admin/employees/{joiner}/status",
        headers=staff.admin,
        json={"action": "deactivate", "last_working_day": "2026-03-06"},
    )
    assert left.status_code == 200, left.text

    body = client.get(path, headers=staff.admin).json()
    assert marked(body, "absent") == march(4, 5, 6)


def test_the_calendar_counts_the_same_days_as_salary(
    client: TestClient, db: Session, staff: Staff
) -> None:
    work(db, staff, [date(2026, 3, 2)])
    take_leave(client, staff, "2026-03-05", "2026-03-09")

    body = calendar(client, staff)
    (figures,) = payroll.calculate(db, date(2026, 3, 1), staff.id)

    assert len(marked(body, "absent")) == figures.absent_days
    assert len(marked(body, "paid_leave")) == figures.paid_leave_days
    assert len(marked(body, "unpaid_leave")) == figures.unpaid_leave_days


def test_an_employee_sees_only_their_own(client: TestClient, staff: Staff) -> None:
    take_leave(client, staff, "2026-03-11", "2026-03-11")
    phone = "+919000000003"
    other = pending_employee(client, staff.admin, phone=phone)
    response = approve(
        client, staff.admin, other, outlet_id=staff.outlet_id, joining_date="2026-03-01"
    )
    assert response.status_code == 200, response.text

    # A made-up id in the address changes nothing: the token says who is asking.
    body = client.get(
        f"{MINE}?month=2026-03&employee_id={staff.id}", headers=login(client, phone)
    ).json()

    assert marked(body, "paid_leave") == []


def test_the_admin_sees_the_same_days_as_the_employee(client: TestClient, staff: Staff) -> None:
    response = client.get(f"{ADMINS}?employee_id={staff.id}&month=2026-03", headers=staff.admin)

    assert response.status_code == 200, response.text
    assert response.json() == calendar(client, staff)


def test_an_unknown_employee_is_not_found(client: TestClient, staff: Staff) -> None:
    response = client.get(f"{ADMINS}?employee_id=999999&month=2026-03", headers=staff.admin)

    assert response.status_code == 404
    assert response.json()["code"] == "NOT_FOUND"


@pytest.mark.parametrize("month", ["", "2026-13", "March"])
def test_a_month_must_be_written_as_year_and_month(
    client: TestClient, staff: Staff, month: str
) -> None:
    assert client.get(f"{MINE}?month={month}", headers=staff.headers).status_code == 422


def test_only_an_admin_can_ask_for_someone_else(client: TestClient, staff: Staff) -> None:
    path = f"{ADMINS}?employee_id={staff.id}&month=2026-03"

    assert client.get(path, headers=staff.headers).status_code == 403
    assert client.get(path).status_code == 401
