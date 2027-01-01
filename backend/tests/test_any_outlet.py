"""Checking in and out at any active outlet, once an admin allows it for that employee."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AttendanceSession, AuditLog, Notification
from tests.helpers import (
    CHECK_IN,
    JPEG,
    FakePhotos,
    SetTime,
    Staff,
    add_outlet,
    add_shift,
    check_in,
    check_out,
    pending_employee,
)

OTHER = 12.6  # latitude of the second outlet, about 11 km from the first


@pytest.fixture
def other(client: TestClient, staff: Staff) -> dict:
    return add_outlet(client, staff.admin, name="Other outlet", latitude=OTHER)


def allow(client: TestClient, staff: Staff, allowed: bool = True, employee_id: int | None = None):
    return client.post(
        f"/api/v1/admin/employees/{employee_id or staff.id}/any-outlet",
        headers=staff.admin,
        json={"allowed": allowed},
    )


def today(client: TestClient, staff: Staff) -> dict:
    return client.get("/api/v1/me/today", headers=staff.headers).json()


def saved(db: Session) -> AttendanceSession:
    db.expire_all()
    return db.scalars(select(AttendanceSession)).one()


def test_nobody_may_use_another_outlet_until_an_admin_allows_it(
    client: TestClient, staff: Staff, other: dict, photos: FakePhotos
) -> None:
    detail = client.get(f"/api/v1/admin/employees/{staff.id}", headers=staff.admin).json()

    response = check_in(client, staff, latitude=OTHER)

    assert detail["any_outlet"] is False
    assert today(client, staff)["any_outlet"] is False
    assert response.json()["code"] == "OUTSIDE_RADIUS"
    assert "Test outlet" in response.json()["message"]
    assert photos.stored == {}


def test_an_admin_allows_it_with_an_audit_entry_and_an_alert(
    client: TestClient, db: Session, staff: Staff
) -> None:
    response = allow(client, staff)
    allow(client, staff)  # the same again changes nothing

    assert response.status_code == 200, response.text
    assert response.json()["any_outlet"] is True
    (entry,) = db.scalars(select(AuditLog).where(AuditLog.action == "any_outlet_changed"))
    assert (entry.entity_id, entry.before_data, entry.after_data) == (
        staff.id,
        {"any_outlet": False},
        {"any_outlet": True},
    )
    (alert,) = db.scalars(select(Notification).where(Notification.type == "any_outlet_changed"))
    assert alert.recipient_id == staff.id


def test_an_employee_cannot_allow_themselves(
    client: TestClient, staff: Staff, other: dict
) -> None:
    response = client.post(
        f"/api/v1/admin/employees/{staff.id}/any-outlet",
        headers=staff.headers,
        json={"allowed": True},
    )

    assert response.status_code == 403
    assert check_in(client, staff, latitude=OTHER).json()["code"] == "OUTSIDE_RADIUS"


def test_a_pending_account_cannot_be_allowed(client: TestClient, staff: Staff) -> None:
    pending = pending_employee(client, staff.admin, phone="+919000000004")

    assert allow(client, staff, employee_id=pending).json()["code"] == "INVALID_STATUS_CHANGE"


def test_check_in_at_one_outlet_and_checkout_at_another(
    client: TestClient, db: Session, staff: Staff, other: dict, at: SetTime
) -> None:
    allow(client, staff)

    arrived = check_in(client, staff, latitude=OTHER, metres=30)
    at(10, 23)
    left = check_out(client, staff, metres=20)

    assert arrived.status_code == 201, arrived.text
    assert arrived.json()["outlet_name"] == "Other outlet"
    assert left.status_code == 200, left.text
    assert (left.json()["outlet_name"], left.json()["check_out_outlet_name"]) == (
        "Other outlet",
        "Test outlet",
    )
    record = saved(db)
    assert (record.outlet_id, record.check_out_outlet_id) == (other["id"], staff.outlet_id)
    assert (record.check_in_distance_m, record.check_out_distance_m) == (30, 20)
    (row,) = client.get("/api/v1/admin/attendance", headers=staff.admin).json()["rows"]
    assert row["check_out_outlet_name"] == "Test outlet"


def test_checkout_at_the_same_outlet_names_no_second_one(
    client: TestClient, db: Session, staff: Staff, at: SetTime
) -> None:
    check_in(client, staff)
    at(10, 23)

    assert check_out(client, staff).json()["check_out_outlet_name"] is None
    assert saved(db).check_out_outlet_id == staff.outlet_id


def test_without_permission_checkout_stays_at_the_outlet_of_the_check_in(
    client: TestClient, staff: Staff, other: dict, at: SetTime
) -> None:
    allow(client, staff)
    check_in(client, staff, latitude=OTHER)
    allow(client, staff, False)
    at(10, 23)

    assert check_out(client, staff).json()["code"] == "OUTSIDE_RADIUS"
    assert check_out(client, staff, latitude=OTHER).status_code == 200


def test_the_nearest_outlet_whose_radius_they_are_inside_is_used(
    client: TestClient, db: Session, staff: Staff
) -> None:
    # 120 m away with a small radius: nearer to the person below, but they are not inside it.
    add_outlet(client, staff.admin, name="Small", latitude=12.5 + 120 / 111_195, radius_m=10)
    allow(client, staff)

    assert check_in(client, staff, metres=80).status_code == 201
    assert saved(db).outlet_id == staff.outlet_id


def test_outside_every_outlet_is_refused_naming_the_nearest(
    client: TestClient, staff: Staff, other: dict
) -> None:
    allow(client, staff)

    response = check_in(client, staff, latitude=OTHER, metres=300)

    assert response.json()["code"] == "OUTSIDE_RADIUS"
    assert response.json()["distance_m"] == 300
    assert "Other outlet" in response.json()["message"]


def test_an_inactive_outlet_does_not_count(client: TestClient, staff: Staff, other: dict) -> None:
    allow(client, staff)
    client.patch(
        f"/api/v1/admin/outlets/{other['id']}", headers=staff.admin, json={"is_active": False}
    )

    assert check_in(client, staff, latitude=OTHER).json()["code"] == "OUTSIDE_RADIUS"


def test_a_closed_home_outlet_does_not_stop_them_elsewhere(
    client: TestClient, staff: Staff, other: dict
) -> None:
    client.patch(
        f"/api/v1/admin/outlets/{staff.outlet_id}", headers=staff.admin, json={"is_active": False}
    )
    assert today(client, staff)["action"] == "none"
    allow(client, staff)

    assert today(client, staff)["action"] == "check_in"
    assert check_in(client, staff).json()["code"] == "OUTSIDE_RADIUS"
    assert check_in(client, staff, latitude=OTHER).status_code == 201


def test_checkout_still_works_where_they_started_if_that_outlet_closes(
    client: TestClient, staff: Staff, other: dict, at: SetTime
) -> None:
    allow(client, staff)
    check_in(client, staff, latitude=OTHER)
    client.patch(
        f"/api/v1/admin/outlets/{other['id']}", headers=staff.admin, json={"is_active": False}
    )
    at(10, 23)

    assert check_out(client, staff, latitude=OTHER).status_code == 200


def test_the_shift_still_comes_from_the_assigned_outlet(
    client: TestClient, db: Session, staff: Staff
) -> None:
    short = add_shift(client, staff.admin, name="4 hours", required_minutes=240)
    add_outlet(
        client, staff.admin, name="Other outlet", latitude=OTHER, shift_policy_id=short["id"]
    )
    allow(client, staff)

    check_in(client, staff, latitude=OTHER)

    assert saved(db).required_minutes == 480


def test_the_other_checks_still_apply(
    client: TestClient, db: Session, staff: Staff, other: dict
) -> None:
    allow(client, staff)
    fake = client.post(
        CHECK_IN,
        headers=staff.headers,
        data={"latitude": OTHER, "longitude": 77.5, "accuracy": 10, "mocked": "true"},
        files={"photo": ("photo.jpg", JPEG, "image/jpeg")},
    )

    assert fake.json()["code"] == "FAKE_LOCATION"
    rough = check_in(client, staff, latitude=OTHER, accuracy=80)
    assert rough.json()["code"] == "GPS_TOO_INACCURATE"
    assert check_in(client, staff, latitude=OTHER).status_code == 201
    assert check_in(client, staff).json()["code"] == "ALREADY_CHECKED_IN"
