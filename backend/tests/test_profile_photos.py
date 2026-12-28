"""A photo for each account: added at sign-up or later, private, and changed only by its owner."""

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
    send_registration,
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


def test_signing_up_needs_a_photo(client: TestClient, db: Session, photos: FakePhotos) -> None:
    response = send_registration(client, photo=None)

    assert response.status_code == 422
    assert db.scalars(select(User)).all() == []
    assert photos.profiles == {}


@pytest.mark.parametrize("data", [b"", b"not a picture", TOO_BIG])
def test_a_bad_photo_is_refused_before_it_is_stored(
    client: TestClient, db: Session, photos: FakePhotos, data: bytes
) -> None:
    response = send_registration(client, photo=data)

    assert response.status_code == 422
    assert response.json()["code"] == "INVALID_PHOTO"
    assert db.scalars(select(User)).all() == []
    assert photos.profiles == {}


def test_signing_up_stores_the_photo_and_shows_it_to_its_owner(
    client: TestClient, db: Session, photos: FakePhotos
) -> None:
    register(client)

    me = client.get(ME, headers=login(client, EMPLOYEE_PHONE)).json()

    assert photos.profiles == {"test-profile-1": JPEG}
    assert photos.stored == {}  # not among the check-in photos, which are deleted after 45 days
    assert user(db).photo_id == "test-profile-1"
    assert me["photo_url"] == link("test-profile-1")


def test_a_taken_phone_number_stores_no_photo(client: TestClient, photos: FakePhotos) -> None:
    register(client)

    response = send_registration(client)

    assert response.json()["code"] == "PHONE_IN_USE"
    assert list(photos.profiles) == ["test-profile-1"]


def test_rejecting_a_registration_deletes_the_photo(
    client: TestClient, db: Session, photos: FakePhotos
) -> None:
    admin = admin_headers(client, db)
    employee_id = pending_employee(client, admin)

    response = client.post(
        f"{EMPLOYEES}/{employee_id}/reject", headers=admin, json={"reason": "Not our staff"}
    )

    assert response.status_code == 200, response.text
    assert response.json()["photo_url"] is None
    assert photos.deleted == ["test-profile-1"]
    assert user(db).photo_id is None


def test_a_photo_that_cannot_be_deleted_is_not_forgotten(
    client: TestClient, db: Session, photos: FakePhotos
) -> None:
    admin = admin_headers(client, db)
    employee_id = pending_employee(client, admin)
    photos.refuse_delete = True

    response = client.post(
        f"{EMPLOYEES}/{employee_id}/reject", headers=admin, json={"reason": "Not our staff"}
    )

    assert response.status_code == 200, response.text
    assert user(db).photo_id == "test-profile-1"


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


def test_a_bad_replacement_keeps_the_old_photo(
    client: TestClient, db: Session, photos: FakePhotos
) -> None:
    register(client)

    response = upload(client, login(client, EMPLOYEE_PHONE), b"not a picture")

    assert response.json()["code"] == "INVALID_PHOTO"
    assert photos.deleted == []
    assert user(db).photo_id == "test-profile-1"


def test_changing_a_photo_needs_a_login(client: TestClient, photos: FakePhotos) -> None:
    assert upload(client, None).status_code == 401
    assert photos.profiles == {}


def test_a_rejected_account_cannot_add_a_photo(
    client: TestClient, db: Session, photos: FakePhotos
) -> None:
    admin = admin_headers(client, db)
    employee_id = pending_employee(client, admin)
    client.post(f"{EMPLOYEES}/{employee_id}/reject", headers=admin, json={"reason": "No"})

    response = upload(client, login(client, EMPLOYEE_PHONE))

    assert response.status_code == 403
    assert list(photos.profiles) == ["test-profile-1"]


def test_admins_see_the_photos(client: TestClient, db: Session) -> None:
    admin = admin_headers(client, db)
    employee_id = active_employee(client, admin)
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
