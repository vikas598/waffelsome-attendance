from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AuditLog
from tests.helpers import active_employee, add_outlet, add_shift, admin_headers

EMPLOYEES = "/api/v1/admin/employees"


@pytest.fixture
def setup(client: TestClient, db: Session):
    """An employee who joined a month ago, and a second outlet."""
    admin = admin_headers(client, db)
    joined = date.today() - timedelta(days=30)
    employee_id = active_employee(client, admin, joining_date=joined.isoformat())
    other = add_outlet(client, admin, name="Second outlet")
    detail = client.get(f"{EMPLOYEES}/{employee_id}", headers=admin).json()

    def post(path: str, **body: object):
        body = {k: v.isoformat() if isinstance(v, date) else v for k, v in body.items()}
        return client.post(f"{EMPLOYEES}/{employee_id}/{path}", headers=admin, json=body)

    # The server's attendance day, which before 5 AM is yesterday.
    return admin, employee_id, other, detail["outlet_id"], date.fromisoformat(detail["today"]), post


def homes(detail: dict) -> list[tuple[int, str, str | None]]:
    rows = [a for a in detail["assignments"] if not a["is_temporary"]]
    return sorted(
        ((a["outlet_id"], a["start_date"], a["end_date"]) for a in rows), key=lambda r: r[1]
    )


def test_a_transfer_closes_the_old_outlet_the_day_before(setup) -> None:
    _, _, other, first_outlet, today, post = setup
    start = today + timedelta(days=3)

    response = post("transfer", outlet_id=other["id"], start_date=start)

    assert response.status_code == 200, response.text
    old, new = homes(response.json())
    assert old[0] == first_outlet and old[2] == (start - timedelta(days=1)).isoformat()
    assert new == (other["id"], start.isoformat(), None)
    assert response.json()["outlet_id"] == first_outlet  # not moved yet


def test_a_new_transfer_replaces_the_scheduled_one(setup) -> None:
    _, _, other, first_outlet, today, post = setup
    post("transfer", outlet_id=other["id"], start_date=today + timedelta(days=10))

    response = post("transfer", outlet_id=other["id"], start_date=today)

    assert [row[0] for row in homes(response.json())] == [first_outlet, other["id"]]
    assert homes(response.json())[1][1] == today.isoformat()


@pytest.mark.parametrize(
    ("path", "body"),
    [
        ("transfer", {"outlet_id": 1, "start_date": "2000-01-01"}),
        ("shift-policy", {"shift_policy_id": None, "start_date": "2000-01-01"}),
        ("salary", {"monthly_amount": "1", "effective_from": "2000-01-01", "reason": "r"}),
        (
            "temporary-assignments",
            {"outlet_id": 1, "start_date": "2000-01-01", "end_date": "2000-01-02"},
        ),
    ],
)
def test_nothing_can_start_in_the_past(setup, path: str, body: dict) -> None:
    *_, post = setup

    response = post(path, **body)

    assert response.status_code == 422
    assert response.json()["code"] == "INVALID_DATE"


def test_salary_changes_keep_history_and_same_day_changes_replace(
    setup, db: Session
) -> None:
    *_, today, post = setup
    post("salary", monthly_amount="16000", effective_from=today, reason="Raise")

    response = post("salary", monthly_amount="17000", effective_from=today, reason="Correction")

    assert [s["monthly_amount"] for s in response.json()["salaries"]] == [17000.0, 15000.0]
    assert db.scalars(select(AuditLog.action)).all().count("salary_changed") == 2


def test_a_salary_change_needs_a_reason(setup) -> None:
    *_, today, post = setup

    response = post("salary", monthly_amount="16000", effective_from=today, reason=" ")

    assert response.status_code == 422


def test_an_own_shift_can_be_set_and_removed(setup, client: TestClient) -> None:
    admin, *_, today, post = setup
    shift = add_shift(client, admin, name="10 hours", required_minutes=600)

    added = post("shift-policy", shift_policy_id=shift["id"], start_date=today)
    removed = post("shift-policy", shift_policy_id=None, start_date=today + timedelta(days=5))

    assert [s["name"] for s in added.json()["shift_overrides"]] == ["10 hours"]
    assert removed.json()["shift_overrides"][0]["end_date"] == (
        today + timedelta(days=4)
    ).isoformat()


def test_temporary_cover_keeps_the_home_outlet_and_cannot_overlap(setup) -> None:
    _, _, other, first_outlet, today, post = setup
    start, end = today + timedelta(days=1), today + timedelta(days=3)

    added = post("temporary-assignments", outlet_id=other["id"], start_date=start, end_date=end)
    again = post("temporary-assignments", outlet_id=other["id"], start_date=end, end_date=end)

    assert added.status_code == 201, added.text
    assert added.json()["outlet_id"] == first_outlet
    assert again.json()["code"] == "ASSIGNMENT_OVERLAP"


def test_cover_at_the_home_outlet_is_refused(setup) -> None:
    _, _, _, first_outlet, today, post = setup

    response = post(
        "temporary-assignments", outlet_id=first_outlet, start_date=today, end_date=today
    )

    assert response.json()["code"] == "INVALID_STATUS_CHANGE"


def test_only_cover_that_has_not_started_can_be_removed(setup, client: TestClient) -> None:
    admin, _, other, _, today, post = setup
    tomorrow = today + timedelta(days=1)
    post("temporary-assignments", outlet_id=other["id"], start_date=today, end_date=today)
    detail = post(
        "temporary-assignments", outlet_id=other["id"], start_date=tomorrow, end_date=tomorrow
    ).json()
    cover = {a["start_date"]: a["id"] for a in detail["assignments"] if a["is_temporary"]}

    def remove(assignment_id: int):
        return client.delete(f"/api/v1/admin/temporary-assignments/{assignment_id}", headers=admin)

    assert remove(cover[today.isoformat()]).json()["code"] == "INVALID_DATE"
    assert remove(cover[tomorrow.isoformat()]).status_code == 200
