from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AuditLog, Notification, User
from app.models.enums import AccountStatus
from tests.helpers import (
    ADMIN_PHONE,
    EMPLOYEE_PHONE,
    PASSWORD,
    login,
    make_admin,
    register,
)


def employee(db: Session) -> User:
    db.expire_all()
    return db.scalars(select(User).where(User.phone == EMPLOYEE_PHONE)).one()


def try_login(client: TestClient, password: str, phone: str = EMPLOYEE_PHONE):
    return client.post("/api/v1/auth/login", json={"phone": phone, "password": password})


def test_register_creates_a_pending_account_and_alerts_admins(
    client: TestClient, db: Session
) -> None:
    admin = make_admin(db)

    register(client, phone="90000 00002")

    assert employee(db).status == AccountStatus.PENDING
    assert employee(db).password_hash != PASSWORD
    alert = db.scalars(select(Notification)).one()
    assert (alert.recipient_id, alert.type) == (admin.id, "registration_pending")


@pytest.mark.parametrize("phone", ["12345", "+449000000002", "900000000a", "+9190000000021"])
def test_register_accepts_indian_numbers_only(client: TestClient, phone: str) -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={"full_name": "A", "phone": phone, "password": PASSWORD},
    )

    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"


@pytest.mark.parametrize("password", ["short1", "onlyletters", "1234567890"])
def test_register_enforces_the_password_rule(client: TestClient, password: str) -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={"full_name": "A", "phone": EMPLOYEE_PHONE, "password": password},
    )

    assert response.status_code == 422
    assert password not in response.text


def test_a_live_phone_number_cannot_register_twice(client: TestClient) -> None:
    register(client)

    response = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Again", "phone": "9000000002", "password": PASSWORD},
    )

    assert response.status_code == 409
    assert response.json()["code"] == "PHONE_IN_USE"


def test_a_pending_user_can_log_in_and_see_the_status(client: TestClient) -> None:
    register(client)

    me = client.get("/api/v1/me", headers=login(client, EMPLOYEE_PHONE)).json()

    assert (me["status"], me["role"], me["employee_code"]) == ("pending", "employee", None)


def test_unknown_phone_and_wrong_password_look_the_same(client: TestClient) -> None:
    register(client)

    wrong = try_login(client, "wrong-pass1")
    unknown = try_login(client, PASSWORD, phone="+919999999999")

    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_five_wrong_passwords_lock_the_account_for_15_minutes(
    client: TestClient, db: Session
) -> None:
    register(client)
    for _ in range(4):
        assert try_login(client, "wrong-pass1").status_code == 401

    fifth = try_login(client, "wrong-pass1")

    assert fifth.status_code == 429
    assert fifth.json()["code"] == "ACCOUNT_LOCKED"
    assert 890 <= fifth.json()["retry_after_seconds"] <= 900
    # Even the right password is refused while locked.
    assert try_login(client, PASSWORD).json()["code"] == "ACCOUNT_LOCKED"

    user = employee(db)
    user.locked_until = datetime.now(UTC) - timedelta(seconds=1)
    db.commit()
    assert try_login(client, PASSWORD).status_code == 200
    assert employee(db).locked_until is None


def test_a_successful_login_clears_the_failure_count(client: TestClient, db: Session) -> None:
    register(client)
    for _ in range(4):
        try_login(client, "wrong-pass1")

    login(client, EMPLOYEE_PHONE)

    assert employee(db).failed_login_count == 0


def test_refresh_uses_the_cookie_and_logout_clears_it(client: TestClient) -> None:
    register(client)
    response = try_login(client, PASSWORD)
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie and "secure" in cookie and "samesite=strict" in cookie

    refreshed = client.post("/api/v1/auth/refresh")
    assert refreshed.status_code == 200

    client.post("/api/v1/auth/logout")
    assert client.post("/api/v1/auth/refresh").status_code == 401


def test_a_refresh_token_is_not_an_access_token(client: TestClient) -> None:
    register(client)
    try_login(client, PASSWORD)
    refresh_token = client.cookies["refresh_token"]

    response = client.get("/api/v1/me", headers={"Authorization": f"Bearer {refresh_token}"})

    assert response.status_code == 401
    assert response.json()["code"] == "NOT_AUTHENTICATED"


def test_change_password_logs_out_older_tokens(client: TestClient) -> None:
    register(client)
    old = login(client, EMPLOYEE_PHONE)

    response = client.post(
        "/api/v1/auth/change-password",
        headers=old,
        json={"current_password": PASSWORD, "new_password": "new-waffle9"},
    )

    assert response.status_code == 200
    assert client.get("/api/v1/me", headers=old).status_code == 401
    new = {"Authorization": f"Bearer {response.json()['access_token']}"}
    assert client.get("/api/v1/me", headers=new).status_code == 200
    login(client, EMPLOYEE_PHONE, "new-waffle9")


@pytest.mark.parametrize(
    ("current", "new"), [("wrong-pass1", "new-waffle9"), (PASSWORD, PASSWORD)]
)
def test_change_password_refusals(client: TestClient, current: str, new: str) -> None:
    register(client)

    response = client.post(
        "/api/v1/auth/change-password",
        headers=login(client, EMPLOYEE_PHONE),
        json={"current_password": current, "new_password": new},
    )

    assert response.status_code == 422
    assert response.json()["code"] == "INVALID_CREDENTIALS"


def test_create_admin_makes_an_active_admin_and_audits_it(
    client: TestClient, db: Session
) -> None:
    admin = make_admin(db)

    me = client.get("/api/v1/me", headers=login(client, ADMIN_PHONE)).json()

    assert (me["role"], me["status"], me["must_change_password"]) == ("admin", "active", False)
    entry = db.scalars(select(AuditLog)).one()
    assert (entry.action, entry.entity_id, entry.actor_id) == ("admin_created", admin.id, None)
    assert "password" not in str(entry.after_data).lower()
