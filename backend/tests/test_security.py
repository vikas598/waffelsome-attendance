"""Fake or repeatedly refused locations, oversized uploads, sign-out and registration floods."""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.body_limit import MAX_BODY_BYTES
from app.models import AttendanceSession, AuditLog, Notification
from app.services import auth
from tests.helpers import (
    CHECK_IN,
    CHECK_OUT,
    EMPLOYEE_PHONE,
    JPEG,
    PASSWORD,
    FakePhotos,
    SetTime,
    Staff,
    check_in,
    check_out,
    login,
    register,
)

HERE = {"latitude": 12.5, "longitude": 77.5, "accuracy": 10}


def alerts(db: Session, kind: str) -> list[str]:
    db.expire_all()
    return list(db.scalars(select(Notification.message).where(Notification.type == kind)))


def refusals(db: Session) -> list[AuditLog]:
    db.expire_all()
    return list(db.scalars(select(AuditLog).where(AuditLog.action.like("location_%"))))


def test_a_fake_location_cannot_check_in_and_admins_are_told_once_a_day(
    client: TestClient, db: Session, staff: Staff, photos: FakePhotos, at: SetTime
) -> None:
    def fake():
        return client.post(
            CHECK_IN,
            headers=staff.headers,
            data={**HERE, "mocked": "true"},
            files={"photo": ("photo.jpg", JPEG, "image/jpeg")},
        )

    first, second = fake(), fake()

    assert first.status_code == second.status_code == 422
    assert first.json()["code"] == "FAKE_LOCATION"
    assert db.scalar(select(func.count()).select_from(AttendanceSession)) == 0
    assert photos.stored == {}
    (message,) = alerts(db, "fake_location")
    data = db.scalar(select(Notification.data).where(Notification.type == "fake_location"))
    assert data == {"employee_id": staff.id, "date": "2026-03-10"}
    assert "Test Employee" in message
    at(11, 18)
    fake()
    assert len(alerts(db, "fake_location")) == 2


def test_a_fake_location_cannot_check_out(client: TestClient, db: Session, staff: Staff) -> None:
    check_in(client, staff)

    response = client.post(CHECK_OUT, headers=staff.headers, json={**HERE, "mocked": True})

    assert response.json()["code"] == "FAKE_LOCATION"
    db.expire_all()
    assert db.scalars(select(AttendanceSession)).one().status == "open"
    assert len(alerts(db, "fake_location")) == 1


def test_admins_are_told_on_the_third_refusal_outside_the_radius(
    client: TestClient, db: Session, staff: Staff, at: SetTime
) -> None:
    check_in(client, staff, metres=150)
    check_in(client, staff, metres=150)
    assert alerts(db, "location_refused") == []
    assert check_in(client, staff).status_code == 201
    at(10, 23)

    for _ in range(3):
        assert check_out(client, staff, metres=300).json()["code"] == "OUTSIDE_RADIUS"

    (message,) = alerts(db, "location_refused")
    assert "Test Employee" in message and "300 m" in message
    # Hammering the button must not fill the append-only log.
    assert len(refusals(db)) == 3
    assert check_out(client, staff).status_code == 200


def test_a_refusal_keeps_the_distance_but_no_coordinates(
    client: TestClient, db: Session, staff: Staff
) -> None:
    check_in(client, staff, metres=150)

    (entry,) = refusals(db)

    assert (entry.actor_id, entry.entity_id) == (staff.id, staff.id)
    assert entry.after_data["distance_m"] == 150
    assert not {"latitude", "longitude"} & set(entry.after_data)


@pytest.mark.parametrize("streamed", [False, True], ids=["with a length", "without a length"])
def test_an_oversized_body_is_refused_before_sign_in_is_checked(
    client: TestClient, streamed: bool
) -> None:
    def pieces() -> Iterator[bytes]:
        for _ in range(MAX_BODY_BYTES // 1024 + 2):
            yield b"x" * 1024

    body = pieces() if streamed else b"x" * (MAX_BODY_BYTES + 1)
    kind = {"Content-Type": "application/x-www-form-urlencoded"}

    response = client.post(CHECK_IN, content=body, headers=kind)

    assert response.status_code == 413
    assert response.json()["code"] == "BODY_TOO_LARGE"


def test_signing_out_ends_copied_tokens(client: TestClient) -> None:
    register(client)
    headers = login(client, EMPLOYEE_PHONE)
    copied = client.cookies["refresh_token"]

    assert client.post("/api/v1/auth/logout").status_code == 200

    client.cookies.set("refresh_token", copied)
    assert client.post("/api/v1/auth/refresh").status_code == 401
    assert client.get("/api/v1/me", headers=headers).status_code == 401


def test_signing_out_without_a_session_still_works(client: TestClient) -> None:
    assert client.post("/api/v1/auth/logout").status_code == 200
    client.cookies.set("refresh_token", "not a token")
    assert client.post("/api/v1/auth/logout").status_code == 200


def test_a_flood_of_registrations_is_stopped(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(auth, "MAX_REGISTRATIONS_PER_HOUR", 2)
    register(client, phone="+919000000011")
    register(client, phone="+919000000012")

    response = client.post(
        "/api/v1/auth/register",
        json={"full_name": "One more", "phone": "+919000000013", "password": PASSWORD},
    )

    assert response.status_code == 429
    assert response.json()["code"] == "TOO_MANY_REGISTRATIONS"
