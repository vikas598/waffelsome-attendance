import re

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.main import app
from app.models import AuditLog
from tests.helpers import active_employee, admin_headers, login

ADMINS = "/api/v1/admin/admins"
NEW_ADMIN = {"full_name": "Second Admin", "phone": "9000000009", "password": "temporary1"}


def admin_routes() -> list[tuple[str, str]]:
    return [
        (method, re.sub(r"\{[^}]+\}", "1", path))
        for path, operations in app.openapi()["paths"].items()
        if path.startswith("/api/v1/admin")
        for method in operations
    ]


def test_an_employee_gets_403_on_every_admin_route(client: TestClient, db: Session) -> None:
    active_employee(client, admin_headers(client, db))
    employee = login(client, "+919000000002")
    routes = admin_routes()
    assert len(routes) >= 20  # guards against the list silently coming back empty

    wrong = {}
    for method, path in routes:
        status = client.request(method, path, headers=employee, json={}).status_code
        if status != 403:
            wrong[f"{method} {path}"] = status
    assert wrong == {}


def test_admin_routes_need_a_login(client: TestClient) -> None:
    for method, path in admin_routes():
        assert client.request(method, path, json={}).status_code == 401, path


def test_an_admin_added_by_an_admin_must_change_the_password_first(
    client: TestClient, db: Session
) -> None:
    first = admin_headers(client, db)

    created = client.post(ADMINS, headers=first, json=NEW_ADMIN)
    second = login(client, "+919000000009", "temporary1")

    assert created.status_code == 201
    assert client.get(ADMINS, headers=second).json()["code"] == "PASSWORD_CHANGE_REQUIRED"
    changed = client.post(
        "/api/v1/auth/change-password",
        headers=second,
        json={"current_password": "temporary1", "new_password": "waffle456"},
    )
    token = {"Authorization": f"Bearer {changed.json()['access_token']}"}
    assert len(client.get(ADMINS, headers=token).json()) == 2
    assert "admin_created" in db.scalars(select(AuditLog.action)).all()
