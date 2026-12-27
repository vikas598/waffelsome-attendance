"""What the employee sees: today's state and the month's days."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tests.helpers import (
    EMPLOYEE_PHONE,
    SetTime,
    Staff,
    admin_headers,
    check_in,
    check_out,
    login,
    pending_employee,
)

TODAY = "/api/v1/me/today"
HISTORY = "/api/v1/me/attendance"


def today(client: TestClient, staff: Staff) -> dict:
    response = client.get(TODAY, headers=staff.headers)
    assert response.status_code == 200, response.text
    return response.json()


def history(client: TestClient, staff: Staff, month: str = "2026-03") -> list[dict]:
    response = client.get(f"{HISTORY}?month={month}", headers=staff.headers)
    assert response.status_code == 200, response.text
    return response.json()


def test_today_before_check_in(client: TestClient, staff: Staff) -> None:
    body = today(client, staff)

    assert body["action"] == "check_in"
    assert body["attendance_date"] == "2026-03-10"
    assert body["outlet"] == {"name": "Test outlet", "radius_m": 100}
    assert body["required_minutes"] == 480
    assert body["timezone"] == "Asia/Kolkata"
    assert body["server_now"].startswith("2026-03-10T12:30:00")  # 6 PM in India
    assert (body["session"], body["on_leave"], body["blocked_reason"]) == (None, False, None)


def test_an_overnight_session_stays_on_screen_until_checkout(
    client: TestClient, staff: Staff, at: SetTime
) -> None:
    check_in(client, staff)
    at(11, 6)  # a new attendance day

    body = today(client, staff)

    assert body["action"] == "check_out"
    assert body["attendance_date"] == "2026-03-11"
    assert body["session"]["attendance_date"] == "2026-03-10"
    assert body["session"]["worked_minutes"] is None

    check_out(client, staff)
    assert today(client, staff)["action"] == "check_in"


def test_after_checkout_there_is_nothing_more_to_do(
    client: TestClient, staff: Staff, at: SetTime
) -> None:
    check_in(client, staff)
    at(10, 23)
    check_out(client, staff)

    body = today(client, staff)

    assert body["action"] == "none"
    assert body["session"]["status"] == "completed"
    assert body["session"]["worked_minutes"] == 300


def test_a_session_past_the_cutoff_shows_as_incomplete_before_the_job_runs(
    client: TestClient, staff: Staff, at: SetTime
) -> None:
    check_in(client, staff)
    at(11, 9)

    body = today(client, staff)
    (day,) = history(client, staff)

    assert (body["action"], body["session"]) == ("check_in", None)
    assert day["status"] == "incomplete"
    assert (day["worked_minutes"], day["short_minutes"], day["overtime_minutes"]) == (0, 0, 0)
    assert day["colour"] is None


def test_today_says_why_check_in_is_not_possible(client: TestClient, staff: Staff) -> None:
    client.patch(
        f"/api/v1/admin/outlets/{staff.outlet_id}", headers=staff.admin, json={"is_active": False}
    )

    body = today(client, staff)

    assert body["action"] == "none"
    assert body["blocked_reason"] == "Test outlet is not active. Ask your admin."


def test_history_lists_the_month_newest_first_with_colours(
    client: TestClient, staff: Staff, at: SetTime
) -> None:
    for day, hours in ((10, 7), (11, 10)):
        at(day, 9)
        check_in(client, staff)
        at(day, 9 + hours)
        check_out(client, staff)

    days = history(client, staff)

    assert [day["attendance_date"] for day in days] == ["2026-03-11", "2026-03-10"]
    assert [day["colour"] for day in days] == ["green", "orange"]
    assert [day["overtime_minutes"] for day in days] == [120, 0]
    assert [day["short_minutes"] for day in days] == [0, 60]
    assert days[0]["outlet_name"] == "Test outlet"
    assert history(client, staff, "2026-02") == []


def test_history_is_only_the_employees_own(client: TestClient, staff: Staff) -> None:
    check_in(client, staff)
    other_phone = "+919000000003"
    other_id = pending_employee(client, staff.admin, phone=other_phone)
    client.post(
        f"/api/v1/admin/employees/{other_id}/approve",
        headers=staff.admin,
        json={"outlet_id": staff.outlet_id, "joining_date": "2026-01-01", "monthly_salary": "15000"},
    )
    other = Staff(staff.admin, login(client, other_phone), other_id, staff.outlet_id)

    assert history(client, other) == []


@pytest.mark.parametrize("month", ["", "2026-13", "2026-3", "0000-01", "March"])
def test_a_month_must_be_written_as_year_and_month(
    client: TestClient, staff: Staff, month: str
) -> None:
    response = client.get(f"{HISTORY}?month={month}", headers=staff.headers)

    assert response.status_code == 422


@pytest.mark.parametrize("path", [TODAY, f"{HISTORY}?month=2026-03"])
def test_only_an_active_employee_can_see_attendance(
    client: TestClient, db: Session, path: str
) -> None:
    admin = admin_headers(client, db)
    pending_employee(client, admin)

    assert client.get(path).status_code == 401
    assert client.get(path, headers=admin).json()["code"] == "FORBIDDEN"
    pending = login(client, EMPLOYEE_PHONE)
    assert client.get(path, headers=pending).json()["code"] == "ACCOUNT_NOT_ACTIVE"
