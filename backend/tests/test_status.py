from datetime import date

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth import ActiveEmployee
from app.core.database import get_session
from app.core.errors import register_error_handlers
from app.main import app
from app.models import AuditLog
from tests.helpers import (
    EMPLOYEE_PHONE,
    PASSWORD,
    SetTime,
    Staff,
    active_employee,
    admin_headers,
    login,
    pending_employee,
    register,
    work,
)

EMPLOYEES = "/api/v1/admin/employees"


def employee_route_status(headers: dict[str, str]) -> tuple[int, str]:
    """Call a route guarded like every employee route (the real ones arrive in Phase 3)."""
    probe = FastAPI()
    register_error_handlers(probe)
    probe.dependency_overrides[get_session] = app.dependency_overrides[get_session]

    @probe.get("/employee-only")
    def employee_only(employee: ActiveEmployee) -> None:
        pass

    response = TestClient(probe).get("/employee-only", headers=headers)
    return response.status_code, (response.json() or {}).get("code", "")


def set_status(client: TestClient, admin: dict[str, str], employee_id: int, action: str):
    return client.post(
        f"{EMPLOYEES}/{employee_id}/status", headers=admin, json={"action": action}
    )


def test_a_pending_user_cannot_use_employee_routes(client: TestClient, db: Session) -> None:
    register(client)

    assert employee_route_status(login(client, EMPLOYEE_PHONE)) == (403, "ACCOUNT_NOT_ACTIVE")


def test_suspension_takes_effect_at_once_and_can_be_lifted(
    client: TestClient, db: Session
) -> None:
    admin = admin_headers(client, db)
    employee_id = active_employee(client, admin)
    headers = login(client, EMPLOYEE_PHONE)
    assert employee_route_status(headers)[0] == 200

    set_status(client, admin, employee_id, "suspend")

    assert employee_route_status(headers) == (403, "ACCOUNT_NOT_ACTIVE")
    set_status(client, admin, employee_id, "reactivate")
    assert employee_route_status(headers)[0] == 200
    actions = db.scalars(select(AuditLog.action)).all()
    assert {"employee_suspended", "employee_reactivated"} <= set(actions)


def test_deactivating_records_the_leaving_date_and_reactivating_clears_it(
    client: TestClient, db: Session
) -> None:
    admin = admin_headers(client, db)
    employee_id = active_employee(client, admin)

    left = set_status(client, admin, employee_id, "deactivate").json()
    assert (left["status"], left["left_on"]) == ("deactivated", left["today"])

    back = set_status(client, admin, employee_id, "reactivate").json()
    assert (back["status"], back["left_on"]) == ("active", None)


def test_reactivation_is_refused_if_the_number_was_taken(
    client: TestClient, db: Session
) -> None:
    admin = admin_headers(client, db)
    employee_id = active_employee(client, admin)
    set_status(client, admin, employee_id, "deactivate")
    register(client)  # the same number, again

    response = set_status(client, admin, employee_id, "reactivate")

    assert response.json()["code"] == "PHONE_IN_USE"


def test_a_pending_account_cannot_be_suspended(client: TestClient, db: Session) -> None:
    admin = admin_headers(client, db)
    employee_id = pending_employee(client, admin)

    response = set_status(client, admin, employee_id, "suspend")

    assert response.json()["code"] == "INVALID_STATUS_CHANGE"


def test_a_reset_password_must_be_changed_at_next_login(
    client: TestClient, db: Session
) -> None:
    admin = admin_headers(client, db)
    employee_id = active_employee(client, admin)
    old = login(client, EMPLOYEE_PHONE)

    client.post(
        f"{EMPLOYEES}/{employee_id}/reset-password",
        headers=admin,
        json={"temporary_password": "temporary1"},
    )

    assert client.get("/api/v1/me", headers=old).status_code == 401
    temporary = login(client, EMPLOYEE_PHONE, "temporary1")
    assert client.get("/api/v1/me", headers=temporary).json()["must_change_password"] is True
    assert employee_route_status(temporary) == (403, "PASSWORD_CHANGE_REQUIRED")

    changed = client.post(
        "/api/v1/auth/change-password",
        headers=temporary,
        json={"current_password": "temporary1", "new_password": PASSWORD},
    )
    token = changed.json()["access_token"]
    assert employee_route_status({"Authorization": f"Bearer {token}"})[0] == 200


def test_editing_changes_name_and_phone_but_not_to_a_used_number(
    client: TestClient, db: Session
) -> None:
    admin = admin_headers(client, db)
    employee_id = active_employee(client, admin)
    register(client, phone="+919000000003")

    taken = client.patch(
        f"{EMPLOYEES}/{employee_id}", headers=admin, json={"phone": "9000000003"}
    )
    renamed = client.patch(
        f"{EMPLOYEES}/{employee_id}", headers=admin, json={"full_name": "New Name"}
    )

    assert taken.json()["code"] == "PHONE_IN_USE"
    assert (renamed.json()["full_name"], renamed.json()["phone"]) == ("New Name", EMPLOYEE_PHONE)


def deactivate(client: TestClient, admin: dict[str, str], employee_id: int, last_day: str | None):
    body = {"action": "deactivate", "last_working_day": last_day}
    return client.post(f"{EMPLOYEES}/{employee_id}/status", headers=admin, json=body)


def test_deactivating_records_the_last_working_day_the_admin_chose(
    client: TestClient, db: Session, at: SetTime
) -> None:
    at(10, 18)
    admin = admin_headers(client, db)
    employee_id = active_employee(client, admin, joining_date="2026-01-01")

    response = deactivate(client, admin, employee_id, "2026-03-03")

    assert response.status_code == 200, response.text
    assert response.json()["left_on"] == "2026-03-03"
    entry = db.scalar(select(AuditLog).where(AuditLog.action == "employee_deactivated"))
    assert entry.after_data["left_on"] == "2026-03-03"


def test_the_last_working_day_defaults_to_today(
    client: TestClient, db: Session, at: SetTime
) -> None:
    at(11, 2)  # 2 AM still belongs to the 10th
    admin = admin_headers(client, db)
    employee_id = active_employee(client, admin, joining_date="2026-01-01")

    assert deactivate(client, admin, employee_id, None).json()["left_on"] == "2026-03-10"


def test_the_last_working_day_lies_between_joining_and_today(
    client: TestClient, db: Session, at: SetTime
) -> None:
    at(10, 18)
    admin = admin_headers(client, db)
    employee_id = active_employee(client, admin, joining_date="2026-03-02")

    for day in ("2026-03-01", "2026-03-11"):
        response = deactivate(client, admin, employee_id, day)
        assert (response.status_code, response.json()["code"]) == (422, "INVALID_DATE"), day

    assert deactivate(client, admin, employee_id, "2026-03-02").status_code == 200


def test_the_last_working_day_cannot_be_before_a_day_they_checked_in(
    client: TestClient, db: Session, staff: Staff
) -> None:
    work(db, staff, [date(2026, 3, 5)])

    response = deactivate(client, staff.admin, staff.id, "2026-03-04")

    assert (response.status_code, response.json()["code"]) == (422, "INVALID_DATE")
    assert "05 Mar 2026" in response.json()["message"]
    assert deactivate(client, staff.admin, staff.id, "2026-03-05").status_code == 200
