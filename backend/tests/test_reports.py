"""The summary, payroll, dashboard, performance and CSV endpoints. It is 10 March 2026."""

import csv
import io
from datetime import date

from fastapi.testclient import TestClient
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.models import User
from tests.helpers import (
    SetTime,
    Staff,
    add_outlet,
    approve,
    colleague,
    pending_employee,
    work,
)

FEBRUARY = "2026-02"


def days(first: int, last: int) -> list[date]:
    return [date(2026, 2, n) for n in range(first, last + 1)]


def get(client: TestClient, headers: dict[str, str], path: str) -> dict:
    response = client.get(f"/api/v1{path}", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def second_person(client: TestClient, db: Session, staff: Staff, name: str) -> Staff:
    employee_id, headers = colleague(client, staff.admin, staff.outlet_id, "+919000000003")
    db.execute(update(User).where(User.id == employee_id).values(full_name=name))
    db.commit()
    return Staff(staff.admin, headers, employee_id, staff.outlet_id)


def test_an_employee_sees_their_own_month(client: TestClient, db: Session, staff: Staff) -> None:
    work(db, staff, days(1, 26))
    second_person(client, db, staff, "Another Person")

    summary = get(client, staff.headers, f"/me/summary?month={FEBRUARY}")

    assert (summary["month"], summary["finalized"]) == ("2026-02-01", False)
    figures = summary["figures"]
    assert figures["employee_id"] == staff.id
    assert (figures["absent_days"], figures["payroll_divisor"]) == (2, 26)
    assert (figures["salary_earned"], figures["deduction"], figures["payable"]) == (
        15000.0,
        1153.85,
        13846.15,
    )
    assert get(client, staff.headers, "/me/summary?month=2025-12")["figures"] is None
    assert get(client, staff.headers, "/me/summary")["month"] == "2026-03-01"


def test_short_time_is_shown_apart_from_the_total_deduction(
    client: TestClient, db: Session, staff: Staff
) -> None:
    work(db, staff, days(1, 26))
    work(db, staff, days(27, 27), hours=4)

    mine = get(client, staff.headers, f"/me/summary?month={FEBRUARY}")["figures"]
    (theirs,) = get(client, staff.admin, f"/admin/payroll?month={FEBRUARY}")["rows"]

    assert (mine["short_deduction"], mine["deduction"]) == (288.46, 865.38)
    assert theirs == mine


def test_a_later_or_malformed_month_is_refused(client: TestClient, staff: Staff) -> None:
    for month in ("2026-04", "2026-13", "March", "0000-01"):
        response = client.get(f"/api/v1/me/summary?month={month}", headers=staff.headers)
        assert response.status_code == 422, month


def test_payroll_is_finalized_and_reopened_through_the_api(
    client: TestClient, db: Session, staff: Staff
) -> None:
    work(db, staff, days(1, 26))
    before = get(client, staff.admin, f"/admin/payroll?month={FEBRUARY}")
    assert (before["finalized"], before["ended"], before["waiting"]) == (False, True, [])
    assert before["totals"] == {"salary_earned": 15000.0, "deduction": 1153.85, "payable": 13846.15}
    assert get(client, staff.admin, "/admin/payroll")["ended"] is False

    def post(action: str, **body: str):
        return client.post(f"/api/v1/admin/payroll/{action}", headers=staff.admin, json=body)

    finalized = post("finalize", month=FEBRUARY)
    assert finalized.status_code == 200, finalized.text
    assert finalized.json()["finalized"] is True
    assert finalized.json()["rows"] == before["rows"]

    assert post("reopen", month=FEBRUARY).status_code == 422  # a reason is required
    assert post("reopen", month=FEBRUARY, reason="  ").status_code == 422
    reopened = post("reopen", month=FEBRUARY, reason="Wrong day")
    assert reopened.json()["finalized"] is False


def test_the_dashboard_counts_today(client: TestClient, db: Session, staff: Staff) -> None:
    second_person(client, db, staff, "Another Person")
    pending_employee(client, staff.admin, phone="+919000000004")
    work(db, staff, [date(2026, 3, 10)])

    today = get(client, staff.admin, "/admin/dashboard")["today"]

    assert today == {
        "date": "2026-03-10",
        "employees": 2,
        "active_outlets": 1,
        "present": 1,
        "on_leave": 0,
        "not_in": 1,
        "pending_approvals": 1,
        "pending_leaves": 0,
        "pending_corrections": 0,
    }


def test_outlet_totals_follow_where_each_day_was_worked(
    client: TestClient, db: Session, staff: Staff
) -> None:
    second = add_outlet(client, staff.admin, name="Second outlet")["id"]
    work(db, staff, days(1, 10), hours=10)
    work(db, staff, days(11, 15), hours=6, outlet_id=second)

    dashboard = get(client, staff.admin, f"/admin/dashboard?month={FEBRUARY}")

    by_name = {row["outlet_name"]: row for row in dashboard["outlets"]}
    assert (by_name["Test outlet"]["attendance_days"], by_name["Test outlet"]["overtime_minutes"]) == (
        10,
        1200,
    )
    assert (by_name["Second outlet"]["short_minutes"], by_name["Second outlet"]["net_minutes"]) == (
        600,
        -600,
    )
    assert dashboard["company"] == {
        "attendance_days": 15,
        "incomplete_days": 0,
        "short_minutes": 600,
        "overtime_minutes": 1200,
        "net_minutes": 600,
    }
    assert dashboard["overtime_leaders"] == [
        {
            "employee_id": staff.id,
            "employee_name": "Test Employee",
            "employee_code": "WF001",
            "overtime_minutes": 1200,
        }
    ]


def test_everyone_tied_for_best_is_named(client: TestClient, db: Session, staff: Staff) -> None:
    other = second_person(client, db, staff, "Another Person")
    work(db, staff, days(1, 21))
    work(db, other, days(8, 28))

    dashboard = get(client, staff.admin, f"/admin/dashboard?month={FEBRUARY}")

    assert dashboard["best_percent"] == 75  # 21 of 28 expected days each
    assert [row["employee_name"] for row in dashboard["best"]] == [
        "Another Person",
        "Test Employee",
    ]


def test_a_recent_joiner_does_not_win_on_two_days(
    client: TestClient, db: Session, staff: Staff, at: SetTime
) -> None:
    newcomer = pending_employee(client, staff.admin, phone="+919000000003")
    response = approve(
        client, staff.admin, newcomer, outlet_id=staff.outlet_id, joining_date="2026-02-27"
    )
    assert response.status_code == 200, response.text
    work(db, Staff(staff.admin, {}, newcomer, staff.outlet_id), days(27, 28))
    work(db, staff, days(1, 14))

    dashboard = get(client, staff.admin, f"/admin/dashboard?month={FEBRUARY}")

    assert dashboard["best_percent"] == 50
    assert [row["employee_id"] for row in dashboard["best"]] == [staff.id]


def test_nobody_is_best_without_a_full_shift(
    client: TestClient, db: Session, staff: Staff
) -> None:
    work(db, staff, days(1, 28), hours=7)

    dashboard = get(client, staff.admin, f"/admin/dashboard?month={FEBRUARY}")

    assert (dashboard["best_percent"], dashboard["best"]) == (None, [])


def test_performance_sorts_by_overtime_and_filters_by_outlet(
    client: TestClient, db: Session, staff: Staff
) -> None:
    other = second_person(client, db, staff, "Another Person")
    work(db, staff, days(1, 2), hours=10)
    work(db, other, days(1, 2), hours=9)
    second = add_outlet(client, staff.admin, name="Second outlet")["id"]

    def names(query: str) -> list[str]:
        path = f"/admin/performance?month={FEBRUARY}{query}"
        return [row["employee_name"] for row in get(client, staff.admin, path)["rows"]]

    assert names("") == ["Another Person", "Test Employee"]
    assert names("&sort=overtime") == ["Test Employee", "Another Person"]
    assert names(f"&outlet_id={staff.outlet_id}") == ["Another Person", "Test Employee"]
    assert names(f"&outlet_id={second}") == []


def test_the_csv_shows_names_as_text(client: TestClient, db: Session, staff: Staff) -> None:
    db.execute(update(User).where(User.id == staff.id).values(full_name="=HYPERLINK(1)"))
    db.commit()
    work(db, staff, days(1, 26), hours=7)

    response = client.get(f"/api/v1/admin/reports/monthly.csv?month={FEBRUARY}", headers=staff.admin)

    assert response.status_code == 200, response.text
    assert response.headers["content-type"] == "text/csv; charset=utf-8"
    assert 'filename="wafflesome-2026-02.csv"' in response.headers["content-disposition"]
    assert response.text.startswith("\ufeff")
    (row,) = csv.DictReader(io.StringIO(response.text.removeprefix("\ufeff")))
    assert row["Employee"] == "'=HYPERLINK(1)"
    assert (row["Figures"], row["Worked hours"], row["Net hours"]) == ("Estimate", "182.00", "-26.00")
    # 2 absent days, and an hour short on 26 days.
    assert (row["Short time deduction"], row["Deduction"], row["Estimated payable"]) == (
        "1875.00",
        "3028.85",
        "11971.15",
    )
