"""Test data. Every row made here is rolled back after the test."""

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.cli import create_admin
from app.models import User

PASSWORD = "waffle123"
ADMIN_PHONE = "+919000000001"
EMPLOYEE_PHONE = "+919000000002"


def register(client: TestClient, phone: str = EMPLOYEE_PHONE, name: str = "Test Employee") -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={"full_name": name, "phone": phone, "password": PASSWORD},
    )
    assert response.status_code == 201, response.text


def login(client: TestClient, phone: str, password: str = PASSWORD) -> dict[str, str]:
    response = client.post("/api/v1/auth/login", json={"phone": phone, "password": password})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def make_admin(db: Session, phone: str = ADMIN_PHONE) -> User:
    return create_admin(db, full_name="Test Admin", phone=phone, password=PASSWORD)


def admin_headers(client: TestClient, db: Session) -> dict[str, str]:
    make_admin(db)
    return login(client, ADMIN_PHONE)


def add_shift(client: TestClient, admin: dict[str, str], **changes: object) -> dict:
    body = {"name": "8 hours", "required_minutes": 480, **changes}
    response = client.post("/api/v1/admin/shift-policies", headers=admin, json=body)
    assert response.status_code == 201, response.text
    return response.json()


def outlet_body(**changes: object) -> dict:
    # Made-up test data. Real outlets are entered by an admin.
    return {
        "name": "Test outlet",
        "address": "Test address",
        "latitude": 12.5,
        "longitude": 77.5,
        "radius_m": 100,
        **changes,
    }


def add_outlet(client: TestClient, admin: dict[str, str], **changes: object) -> dict:
    response = client.post("/api/v1/admin/outlets", headers=admin, json=outlet_body(**changes))
    assert response.status_code == 201, response.text
    return response.json()
