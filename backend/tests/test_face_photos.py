"""The photo check-ins will be compared with: agreed to, taken by the employee, approved by an admin."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import AuditLog, FacePhoto, Notification
from app.services import attendance
from tests.helpers import (
    EMPLOYEE_PHONE,
    JPEG,
    FakePhotos,
    Staff,
    admin_headers,
    colleague,
    login,
    pending_employee,
)

MINE = "/api/v1/me/face-photo"
ALL = "/api/v1/admin/face-photos"
TOO_BIG = attendance.JPEG_START + b"0" * attendance.MAX_PHOTO_BYTES
SECRET = "test-secret-that-is-long-enough-123"


def send(client: TestClient, headers: dict[str, str], data: bytes = JPEG, version: object = 1):
    return client.put(
        MINE,
        headers=headers,
        data={} if version is None else {"consent_version": version},
        files={"photo": ("face.jpg", data, "image/jpeg")},
    )


def listed(client: TestClient, staff: Staff, show: str = "pending") -> list[dict]:
    response = client.get(f"{ALL}?show={show}", headers=staff.admin)
    assert response.status_code == 200, response.text
    return response.json()


def decide(client: TestClient, staff: Staff, photo_id: int, outcome: str, reason: str = "Blurred"):
    body = {"reason": reason} if outcome == "reject" else None
    return client.post(f"{ALL}/{photo_id}/{outcome}", headers=staff.admin, json=body)


def approved(client: TestClient, staff: Staff) -> int:
    assert send(client, staff.headers).status_code == 200
    face_id = listed(client, staff)[0]["id"]
    assert decide(client, staff, face_id, "approve").status_code == 200
    return face_id


def rows(db: Session) -> list[FacePhoto]:
    db.expire_all()
    return list(db.scalars(select(FacePhoto).order_by(FacePhoto.id)))


def alerts(db: Session, recipient_id: int) -> list[str]:
    return list(
        db.scalars(
            select(Notification.message)
            .where(Notification.recipient_id == recipient_id, Notification.type == "face_photo")
            .order_by(Notification.id)
        )
    )


def deactivate(client: TestClient, staff: Staff):
    return client.post(
        f"/api/v1/admin/employees/{staff.id}/status",
        headers=staff.admin,
        json={"action": "deactivate"},
    )


def test_nothing_is_kept_until_the_employee_sends_one(
    client: TestClient, db: Session, staff: Staff
) -> None:
    assert client.get(MINE, headers=staff.headers).json() == {
        "status": None,
        "photo_url": None,
        "admin_note": None,
    }
    assert [item["employee_id"] for item in listed(client, staff, "missing")] == [staff.id]


def test_a_photo_waits_for_an_admin_and_the_agreement_is_kept(
    client: TestClient, db: Session, staff: Staff, photos: FakePhotos
) -> None:
    response = send(client, staff.headers)

    assert response.status_code == 200, response.text
    assert response.json()["status"] == "pending"
    assert response.json()["photo_url"] == "https://photos.test/test-face-1"
    assert photos.faces == {"test-face-1": JPEG}
    assert photos.stored == photos.profiles == {}  # kept apart from the other photos
    [row] = rows(db)
    assert row.consent_version == 1 and row.consented_at is not None
    [item] = listed(client, staff)
    assert (item["employee_id"], item["employee_code"]) == (staff.id, "WF001")
    assert listed(client, staff, "missing") == listed(client, staff, "approved") == []
    sent = db.scalars(select(Notification).where(Notification.type == "face_photo")).one()
    assert "Test Employee" in sent.message and sent.recipient_id != staff.id


@pytest.mark.parametrize("version", [None, 0, 2])
def test_without_agreeing_to_the_current_wording_nothing_is_stored(
    client: TestClient, db: Session, staff: Staff, photos: FakePhotos, version: object
) -> None:
    assert send(client, staff.headers, version=version).status_code == 422
    assert photos.faces == {} and rows(db) == []


@pytest.mark.parametrize("data", [b"", b"not a picture", TOO_BIG])
def test_a_bad_photo_is_refused(
    client: TestClient, db: Session, staff: Staff, photos: FakePhotos, data: bytes
) -> None:
    response = send(client, staff.headers, data)

    assert (response.status_code, response.json()["code"]) == (422, "INVALID_PHOTO")
    assert photos.faces == {} and rows(db) == []


def test_sending_again_while_waiting_replaces_the_first(
    client: TestClient, db: Session, staff: Staff, photos: FakePhotos
) -> None:
    send(client, staff.headers)
    first = listed(client, staff)[0]["id"]

    assert send(client, staff.headers).status_code == 200

    assert [row.status for row in rows(db)] == ["cancelled", "pending"]
    assert photos.deleted == ["test-face-1"]
    assert rows(db)[0].photo_id is None
    # The admin was looking at the first one: they must not approve a photo they have not seen.
    assert decide(client, staff, first, "approve").status_code == 409


def test_approval_is_recorded_and_the_employee_is_told(
    client: TestClient, db: Session, staff: Staff
) -> None:
    face_id = approved(client, staff)

    assert client.get(MINE, headers=staff.headers).json()["status"] == "approved"
    assert [item["id"] for item in listed(client, staff, "approved")] == [face_id]
    assert alerts(db, staff.id) == ["Your face photo was approved."]
    entry = db.scalars(select(AuditLog).where(AuditLog.action == "face_photo_approved")).one()
    assert (entry.entity, entry.entity_id) == ("employee", staff.id)
    assert "test-face" not in str(entry.after_data)
    assert decide(client, staff, face_id, "approve").status_code == 409


def test_an_approved_photo_cannot_be_swapped_by_the_employee(
    client: TestClient, db: Session, staff: Staff, photos: FakePhotos
) -> None:
    approved(client, staff)

    response = send(client, staff.headers)

    assert (response.status_code, response.json()["code"]) == (409, "FACE_PHOTO_APPROVED")
    assert list(photos.faces) == ["test-face-1"] and photos.deleted == []


@pytest.mark.parametrize("after_approval", [False, True])
def test_an_admin_asks_for_a_new_one_and_the_old_one_is_deleted(
    client: TestClient, db: Session, staff: Staff, photos: FakePhotos, after_approval: bool
) -> None:
    if after_approval:
        face_id = approved(client, staff)
    else:
        send(client, staff.headers)
        face_id = listed(client, staff)[0]["id"]

    assert decide(client, staff, face_id, "reject", "Too dark").status_code == 200

    assert photos.deleted == ["test-face-1"]
    mine = client.get(MINE, headers=staff.headers).json()
    assert mine == {"status": "rejected", "photo_url": None, "admin_note": "Too dark"}
    assert "Too dark" in alerts(db, staff.id)[-1]
    entry = db.scalars(select(AuditLog).where(AuditLog.action == "face_photo_rejected")).one()
    assert entry.reason == "Too dark"
    assert [item["employee_id"] for item in listed(client, staff, "missing")] == [staff.id]
    assert send(client, staff.headers).json()["status"] == "pending"


def test_asking_again_needs_a_reason(client: TestClient, staff: Staff) -> None:
    send(client, staff.headers)

    assert decide(client, staff, listed(client, staff)[0]["id"], "reject", " ").status_code == 422
    assert decide(client, staff, 999_999, "approve").status_code == 404


def test_leaving_deletes_the_photo_and_coming_back_needs_a_new_one(
    client: TestClient, db: Session, staff: Staff, photos: FakePhotos
) -> None:
    approved(client, staff)

    assert deactivate(client, staff).status_code == 200

    assert photos.deleted == ["test-face-1"]
    assert [(row.status, row.photo_id) for row in rows(db)] == [("cancelled", None)]
    assert listed(client, staff, "approved") == listed(client, staff, "missing") == []
    client.post(
        f"/api/v1/admin/employees/{staff.id}/status",
        headers=staff.admin,
        json={"action": "reactivate"},
    )
    headers = login(client, EMPLOYEE_PHONE)
    assert client.get(MINE, headers=headers).json()["status"] is None


def test_the_job_deletes_what_storage_refused_to(
    client: TestClient,
    db: Session,
    staff: Staff,
    photos: FakePhotos,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("JOBS_SECRET", SECRET)
    get_settings.cache_clear()
    approved(client, staff)
    photos.refuse_delete = True
    deactivate(client, staff)
    assert rows(db)[0].photo_id == "test-face-1"
    job = {"headers": {"X-Jobs-Secret": SECRET}}

    assert client.post("/api/v1/internal/jobs/run", **job).json()["media_failed"] == 1
    photos.refuse_delete = False
    result = client.post("/api/v1/internal/jobs/run", **job)

    monkeypatch.undo()
    get_settings.cache_clear()
    assert result.json()["media_deleted"] == 1, result.text
    assert rows(db)[0].photo_id is None


def test_a_photo_in_use_is_not_touched_by_the_job(
    client: TestClient, db: Session, staff: Staff, photos: FakePhotos
) -> None:
    from app.services import face_photos

    approved(client, staff)

    assert face_photos.purge(db, photos) == (0, 0)
    assert photos.deleted == []


def test_a_waiting_account_and_an_admin_have_no_face_photo(
    client: TestClient, db: Session, photos: FakePhotos
) -> None:
    admin = admin_headers(client, db)
    pending_employee(client, admin)

    assert send(client, login(client, EMPLOYEE_PHONE)).status_code == 403
    assert send(client, admin).status_code == 403
    assert client.get(MINE, headers=admin).status_code == 403
    assert photos.faces == {}


def test_employees_see_only_their_own(client: TestClient, staff: Staff) -> None:
    _, other = colleague(client, staff.admin, staff.outlet_id, "+919000000003")
    send(client, staff.headers)

    assert client.get(MINE, headers=other).json()["status"] is None
    assert client.get(ALL, headers=other).status_code == 403
