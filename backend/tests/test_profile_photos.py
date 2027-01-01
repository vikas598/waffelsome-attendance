"""A photo for each account: added once approved, private, and changed only by its owner."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import User
from app.services import attendance
from tests.helpers import (
    ADMIN_PHONE,
    EMPLOYEE_PHONE,
    JPEG,
    FakePhotos,
    active_employee,
    admin_headers,
    login,
    pending_employee,
    register,
)

PHOTO = "/api/v1/me/photo"
ME = "/api/v1/me"
EMPLOYEES = "/api/v1/admin/employees"
ADMINS = "/api/v1/admin/admins"
TOO_BIG = attendance.JPEG_START + b"0" * attendance.MAX_PHOTO_BYTES


def user(db: Session, phone: str = EMPLOYEE_PHONE) -> User:
    db.expire_all()
    return db.scalars(select(User).where(User.phone == phone)).one()


def upload(client: TestClient, headers: dict[str, str] | None, data: bytes = JPEG):
    return client.put(PHOTO, headers=headers, files={"photo": ("me.jpg", data, "image/jpeg")})


def link(photo_id: str) -> str:
    return f"https://photos.test/{photo_id}"


def employee(client: TestClient, db: Session) -> dict[str, str]:
    active_employee(client, admin_headers(client, db))
    return login(client, EMPLOYEE_PHONE)


def test_a_new_account_has_no_photo(client: TestClient, db: Session) -> None:
    register(client)

    assert client.get(ME, headers=login(client, EMPLOYEE_PHONE)).json()["photo_url"] is None


def test_an_employee_adds_a_photo_and_sees_it(
    client: TestClient, db: Session, photos: FakePhotos
) -> None:
    headers = employee(client, db)

    response = upload(client, headers)

    assert response.status_code == 200, response.text
    assert client.get(ME, headers=headers).json()["photo_url"] == link("test-profile-1")
    assert photos.profiles == {"test-profile-1": JPEG}
    assert photos.stored == {}  # not among the check-in photos, which are deleted after 45 days


def test_an_account_without_a_photo_adds_one_and_later_replaces_it(
    client: TestClient, db: Session, photos: FakePhotos
) -> None:
    admin = admin_headers(client, db)
    assert client.get(ME, headers=admin).json()["photo_url"] is None

    first = upload(client, admin)
    second = upload(client, admin)

    assert first.status_code == second.status_code == 200, second.text
    assert second.json()["photo_url"] == link("test-profile-2")
    assert photos.deleted == ["test-profile-1"]
    assert user(db, ADMIN_PHONE).photo_id == "test-profile-2"


@pytest.mark.parametrize("data", [b"", b"not a picture", TOO_BIG])
def test_a_bad_photo_is_refused_and_the_old_one_kept(
    client: TestClient, db: Session, photos: FakePhotos, data: bytes
) -> None:
    headers = employee(client, db)
    upload(client, headers)

    response = upload(client, headers, data)

    assert response.status_code == 422
    assert response.json()["code"] == "INVALID_PHOTO"
    assert photos.deleted == []
    assert user(db).photo_id == "test-profile-1"


def test_changing_a_photo_needs_a_login(client: TestClient, photos: FakePhotos) -> None:
    assert upload(client, None).status_code == 401
    assert photos.profiles == {}


@pytest.mark.parametrize("rejected", [False, True])
def test_an_account_that_is_not_approved_cannot_add_a_photo(
    client: TestClient, db: Session, photos: FakePhotos, rejected: bool
) -> None:
    admin = admin_headers(client, db)
    employee_id = pending_employee(client, admin)
    if rejected:
        client.post(f"{EMPLOYEES}/{employee_id}/reject", headers=admin, json={"reason": "No"})

    response = upload(client, login(client, EMPLOYEE_PHONE))

    assert response.status_code == 403
    assert photos.profiles == {}


def test_admins_see_the_photos(client: TestClient, db: Session) -> None:
    admin = admin_headers(client, db)
    employee_id = active_employee(client, admin)
    upload(client, login(client, EMPLOYEE_PHONE))
    upload(client, admin)

    listed = client.get(EMPLOYEES, headers=admin).json()
    detail = client.get(f"{EMPLOYEES}/{employee_id}", headers=admin).json()
    admins = client.get(ADMINS, headers=admin).json()

    assert listed[0]["photo_url"] == detail["photo_url"] == link("test-profile-1")
    assert admins[0]["photo_url"] == link("test-profile-2")


def test_an_employee_sees_their_own_work_details(client: TestClient, db: Session) -> None:
    admin = admin_headers(client, db)
    active_employee(client, admin)

    mine = client.get("/api/v1/me/profile", headers=login(client, EMPLOYEE_PHONE)).json()
    theirs = client.get("/api/v1/me/profile", headers=admin).json()

    assert (mine["outlet_name"], mine["shift_name"]) == ("Test outlet", "8 hours")
    assert mine["joining_date"] is not None
    assert theirs == {"outlet_name": None, "shift_name": None, "joining_date": None}
