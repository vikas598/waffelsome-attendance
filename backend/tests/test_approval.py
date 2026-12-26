from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AuditLog, SheetSyncJob
from tests.helpers import (
    active_employee,
    add_outlet,
    add_shift,
    admin_headers,
    approve,
    pending_employee,
)

EMPLOYEES = "/api/v1/admin/employees"


def test_approval_is_refused_until_an_outlet_exists(client: TestClient, db: Session) -> None:
    admin = admin_headers(client, db)
    add_shift(client, admin)
    employee_id = pending_employee(client, admin)

    response = approve(client, admin, employee_id, outlet_id=1)

    assert response.status_code == 409
    assert response.json()["code"] == "NO_ACTIVE_OUTLET"


def test_an_inactive_outlet_does_not_count(client: TestClient, db: Session) -> None:
    admin = admin_headers(client, db)
    add_shift(client, admin)
    outlet = add_outlet(client, admin, is_active=False)
    employee_id = pending_employee(client, admin)

    response = approve(client, admin, employee_id, outlet_id=outlet["id"])

    assert response.json()["code"] == "NO_ACTIVE_OUTLET"


def test_approval_needs_a_shift_to_fall_back_on(client: TestClient, db: Session) -> None:
    admin = admin_headers(client, db)
    outlet = add_outlet(client, admin)
    employee_id = pending_employee(client, admin)

    response = approve(client, admin, employee_id, outlet_id=outlet["id"])

    assert response.json()["code"] == "NO_SHIFT_POLICY"


def test_approval_creates_the_profile_and_histories(client: TestClient, db: Session) -> None:
    admin = admin_headers(client, db)

    employee_id = active_employee(client, admin, joining_date="2026-01-05")

    body = client.get(f"{EMPLOYEES}/{employee_id}", headers=admin).json()
    assert (body["status"], body["employee_code"]) == ("active", "WF001")
    assert body["outlet_name"] == "Test outlet"
    assert [a["start_date"] for a in body["assignments"]] == ["2026-01-05"]
    assert body["shift_overrides"] == []  # blank: the outlet's shift or the default applies
    assert body["salaries"] == [
        {"monthly_amount": 15000.0, "effective_from": "2026-01-05", "reason": "Initial salary"}
    ]
    assert "employee_approved" in db.scalars(select(AuditLog.action)).all()
    assert "Employees" in db.scalars(select(SheetSyncJob.tab)).all()


def test_employee_codes_count_up_and_a_chosen_shift_is_stored(
    client: TestClient, db: Session
) -> None:
    admin = admin_headers(client, db)
    active_employee(client, admin)
    outlet_id = client.get("/api/v1/admin/outlets", headers=admin).json()[0]["id"]
    long_shift = add_shift(client, admin, name="10 hours", required_minutes=600)
    second = pending_employee(client, admin, phone="+919000000003")

    response = approve(
        client, admin, second, outlet_id=outlet_id, shift_policy_id=long_shift["id"]
    )

    assert response.json()["employee_code"] == "WF002"
    assert [s["name"] for s in response.json()["shift_overrides"]] == ["10 hours"]


def test_a_negative_salary_is_rejected(client: TestClient, db: Session) -> None:
    admin = admin_headers(client, db)
    employee_id = pending_employee(client, admin)

    response = approve(client, admin, employee_id, outlet_id=1, monthly_salary="-1")

    assert response.status_code == 422


def test_an_account_cannot_be_approved_twice(client: TestClient, db: Session) -> None:
    admin = admin_headers(client, db)
    employee_id = active_employee(client, admin)

    response = approve(client, admin, employee_id, outlet_id=1)

    assert response.json()["code"] == "INVALID_STATUS_CHANGE"


def test_rejecting_needs_a_reason_and_frees_the_number(client: TestClient, db: Session) -> None:
    admin = admin_headers(client, db)
    employee_id = pending_employee(client, admin)
    url = f"{EMPLOYEES}/{employee_id}/reject"
    assert client.post(url, headers=admin, json={"reason": " "}).status_code == 422

    response = client.post(url, headers=admin, json={"reason": "Unknown number"})

    assert response.json()["status"] == "rejected"
    assert pending_employee(client, admin) != employee_id


def test_the_list_filters_by_status_and_outlet(client: TestClient, db: Session) -> None:
    admin = admin_headers(client, db)
    active = active_employee(client, admin)
    pending = pending_employee(client, admin, phone="+919000000003")
    outlet_id = client.get("/api/v1/admin/outlets", headers=admin).json()[0]["id"]

    def ids(query: str) -> list[int]:
        return [i["id"] for i in client.get(f"{EMPLOYEES}{query}", headers=admin).json()]

    assert sorted(ids("")) == sorted([active, pending])
    assert ids("?status=pending") == [pending]
    assert ids(f"?outlet_id={outlet_id}") == [active]
    outlets = client.get("/api/v1/admin/outlets", headers=admin).json()
    assert outlets[0]["employee_count"] == 1
