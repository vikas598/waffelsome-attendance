"""Check-in and checkout through the API, at chosen times in India."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.models import (
    AttendanceSession,
    AuditLog,
    LeaveDay,
    LeaveRequest,
    Notification,
    Outlet,
    SheetSyncJob,
)
from app.models.enums import RequestStatus
from app.services import attendance, clock, sync
from tests.helpers import (
    EMPLOYEE_PHONE,
    FakePhotos,
    active_employee,
    add_outlet,
    admin_headers,
    login,
    pending_employee,
)

CHECK_IN = "/api/v1/me/attendance/check-in"
CHECK_OUT = "/api/v1/me/attendance/check-out"
JPEG = attendance.JPEG_START + b"made-up picture"
METRE = 1 / 111_195  # of latitude, in degrees

SetTime = Callable[..., None]


@pytest.fixture
def at(monkeypatch: pytest.MonkeyPatch) -> SetTime:
    """Set the server's clock to a time in India."""

    def set_time(day: int, hour: int, minute: int = 0, month: int = 3) -> None:
        moment = datetime(2026, month, day, hour, minute, tzinfo=ZoneInfo("Asia/Kolkata"))
        monkeypatch.setattr(clock, "now", lambda: moment.astimezone(UTC))

    return set_time


@dataclass
class Staff:
    admin: dict[str, str]
    headers: dict[str, str]
    id: int
    outlet_id: int


@pytest.fixture
def staff(client: TestClient, db: Session, at: SetTime) -> Staff:
    """An employee with an 8 hour shift and a 100 m outlet. It is 6 PM on 10 March."""
    at(10, 18)
    admin = admin_headers(client, db)
    employee_id = active_employee(client, admin, joining_date="2026-01-01")
    outlet_id = client.get("/api/v1/admin/outlets", headers=admin).json()[0]["id"]
    return Staff(admin, login(client, EMPLOYEE_PHONE), employee_id, outlet_id)


def check_in(client: TestClient, staff: Staff, *, metres=0, accuracy=10, photo=JPEG, latitude=12.5):
    return client.post(
        CHECK_IN,
        headers=staff.headers,
        data={"latitude": latitude + metres * METRE, "longitude": 77.5, "accuracy": accuracy},
        files={"photo": ("photo.jpg", photo, "image/jpeg")},
    )


def check_out(client: TestClient, staff: Staff, *, metres=0, accuracy=10, latitude=12.5):
    return client.post(
        CHECK_OUT,
        headers=staff.headers,
        json={"latitude": latitude + metres * METRE, "longitude": 77.5, "accuracy": accuracy},
    )


def sessions(db: Session) -> list[AttendanceSession]:
    db.expire_all()
    return list(db.scalars(select(AttendanceSession).order_by(AttendanceSession.check_in_at)))


def count(db: Session, model: type, *where) -> int:
    return db.scalar(select(func.count()).select_from(model).where(*where))


def test_check_in_inside_the_radius(
    client: TestClient, db: Session, staff: Staff, photos: FakePhotos
) -> None:
    response = check_in(client, staff, metres=60)

    assert response.status_code == 201, response.text
    assert response.json()["status"] == "open"
    assert response.json()["attendance_date"] == "2026-03-10"
    (record,) = sessions(db)
    assert record.check_in_distance_m == 60
    assert (record.required_minutes, record.red_below_pct) == (480, 75)
    assert photos.stored == {record.check_in_photo_id: JPEG}
    assert count(db, SheetSyncJob, SheetSyncJob.tab == sync.ATTENDANCE_TAB) == 1


@pytest.mark.parametrize(
    ("changes", "code"),
    [
        ({"metres": 101}, "OUTSIDE_RADIUS"),
        ({"accuracy": 80}, "GPS_TOO_INACCURATE"),
        ({"photo": b"\x89PNG not a jpeg"}, "INVALID_PHOTO"),
        ({"photo": JPEG + bytes(attendance.MAX_PHOTO_BYTES)}, "INVALID_PHOTO"),
    ],
    ids=["outside", "inaccurate", "not a JPEG", "too big"],
)
def test_a_refused_check_in_saves_nothing(
    client: TestClient, db: Session, staff: Staff, photos: FakePhotos, changes: dict, code: str
) -> None:
    response = check_in(client, staff, **changes)

    assert response.status_code == 422
    assert response.json()["code"] == code
    assert sessions(db) == [] and photos.stored == {}


def test_a_second_check_in_on_the_same_day_is_refused(
    client: TestClient, db: Session, staff: Staff, at: SetTime
) -> None:
    check_in(client, staff)
    while_open = check_in(client, staff)
    at(10, 20)
    check_out(client, staff)
    after_checkout = check_in(client, staff)

    for response in (while_open, after_checkout):
        assert response.status_code == 409
        assert response.json()["code"] == "ALREADY_CHECKED_IN"
    assert len(sessions(db)) == 1


@pytest.mark.parametrize(("month", "day"), [(3, 10), (3, 31)], ids=["midweek", "month end"])
def test_a_shift_from_6_pm_to_2_am_belongs_to_the_day_it_started(
    client: TestClient, staff: Staff, at: SetTime, month: int, day: int
) -> None:
    at(day, 18, month=month)
    check_in(client, staff)
    at(1 if day == 31 else day + 1, 2, month=4 if day == 31 else month)

    response = check_out(client, staff)

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["attendance_date"] == date(2026, month, day).isoformat()
    assert (body["worked_minutes"], body["colour"]) == (480, "green")
    assert (body["short_minutes"], body["overtime_minutes"]) == (0, 0)


def test_a_check_in_at_half_past_midnight_belongs_to_the_day_before(
    client: TestClient, staff: Staff, at: SetTime
) -> None:
    at(11, 0, 30)

    assert check_in(client, staff).json()["attendance_date"] == "2026-03-10"


def test_an_open_session_within_14_hours_blocks_the_next_day(
    client: TestClient, staff: Staff, at: SetTime
) -> None:
    at(10, 20)
    check_in(client, staff)
    at(11, 9, 59)  # a new attendance day, 13 hours 59 minutes later

    response = check_in(client, staff)

    assert response.json()["code"] == "ALREADY_CHECKED_IN"


def test_after_14_hours_the_session_is_incomplete_and_a_new_check_in_works(
    client: TestClient, db: Session, staff: Staff, at: SetTime
) -> None:
    check_in(client, staff)
    at(11, 8)  # exactly 14 hours

    response = check_in(client, staff)

    assert response.status_code == 201, response.text
    old, new = sessions(db)
    assert (old.status, old.check_out_at, new.status) == ("incomplete", None, "open")
    assert count(db, Notification, Notification.type == "missed_checkout") == 1


def test_checkout_after_14_hours_is_refused_and_marks_the_day(
    client: TestClient, db: Session, staff: Staff, at: SetTime
) -> None:
    check_in(client, staff)
    at(11, 8, 1)

    first = check_out(client, staff)
    second = check_out(client, staff)

    assert first.json()["code"] == second.json()["code"] == "NO_OPEN_SESSION"
    assert sessions(db)[0].status == "incomplete"
    assert count(db, Notification, Notification.type == "missed_checkout") == 1


def test_checkout_outside_the_radius_leaves_the_session_open(
    client: TestClient, db: Session, staff: Staff, at: SetTime
) -> None:
    check_in(client, staff)
    at(10, 23)

    refused = check_out(client, staff, metres=150)

    assert refused.json()["code"] == "OUTSIDE_RADIUS"
    assert (refused.json()["distance_m"], refused.json()["radius_m"]) == (150, 100)
    assert sessions(db)[0].status == "open"

    accepted = check_out(client, staff, metres=20)
    assert accepted.status_code == 200, accepted.text
    # 5 hours of an 8 hour shift.
    assert (accepted.json()["colour"], accepted.json()["short_minutes"]) == ("red", 180)
    assert sessions(db)[0].check_out_distance_m == 20


def test_on_a_cover_day_the_temporary_outlet_is_used(
    client: TestClient, db: Session, staff: Staff, at: SetTime
) -> None:
    far = add_outlet(client, staff.admin, name="Far outlet", latitude=13.5)
    client.post(
        f"/api/v1/admin/employees/{staff.id}/temporary-assignments",
        headers=staff.admin,
        json={"outlet_id": far["id"], "start_date": "2026-03-10", "end_date": "2026-03-10"},
    )

    assert check_in(client, staff).json()["code"] == "OUTSIDE_RADIUS"  # at home
    response = check_in(client, staff, latitude=13.5)

    assert response.status_code == 201, response.text
    assert response.json()["outlet_name"] == "Far outlet"
    assert sessions(db)[0].outlet_id == far["id"]
    at(10, 23)
    assert check_out(client, staff).json()["code"] == "OUTSIDE_RADIUS"
    assert check_out(client, staff, latitude=13.5).status_code == 200


def test_checking_in_on_approved_leave_returns_that_day(
    client: TestClient, db: Session, staff: Staff
) -> None:
    days = [date(2026, 3, 10), date(2026, 3, 11)]
    request = LeaveRequest(
        employee_id=staff.id,
        start_date=days[0],
        end_date=days[1],
        status=RequestStatus.APPROVED,
    )
    db.add(request)
    db.flush()
    db.add_all(
        LeaveDay(
            employee_id=staff.id,
            leave_date=day,
            leave_request_id=request.id,
            outlet_id=staff.outlet_id,
            is_paid=True,
        )
        for day in days
    )
    db.commit()

    assert check_in(client, staff).status_code == 201

    db.expire_all()
    assert list(db.scalars(select(LeaveDay.leave_date))) == [days[1]]
    assert count(db, AuditLog, AuditLog.action == "leave_day_returned") == 1
    assert count(db, Notification, Notification.type == "leave_day_returned") == 1


@pytest.mark.parametrize("reason", ["not joined yet", "outlet closed"])
def test_no_check_in_without_an_outlet_for_the_day(
    client: TestClient, db: Session, staff: Staff, at: SetTime, reason: str
) -> None:
    if reason == "not joined yet":
        at(1, 4, 0, month=1)  # still 31 December until 5 AM
    else:
        client.patch(
            f"/api/v1/admin/outlets/{staff.outlet_id}",
            headers=staff.admin,
            json={"is_active": False},
        )

    response = check_in(client, staff)

    assert response.status_code == 409
    assert response.json()["code"] == "NO_OUTLET_TODAY"


def test_a_change_made_during_the_upload_is_honoured_and_the_photo_removed(
    client: TestClient, db: Session, staff: Staff, photos: FakePhotos
) -> None:
    upload = photos.upload

    def upload_while_the_outlet_closes(data: bytes) -> str:
        db.execute(update(Outlet).values(is_active=False))
        db.commit()
        return upload(data)

    photos.upload = upload_while_the_outlet_closes

    response = check_in(client, staff)

    assert response.json()["code"] == "NO_OUTLET_TODAY"
    assert photos.deleted == list(photos.stored) != []
    assert sessions(db) == []


def test_a_failed_save_removes_the_photo(
    client: TestClient,
    db: Session,
    staff: Staff,
    photos: FakePhotos,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail(*args) -> None:
        raise RuntimeError("database trouble")

    monkeypatch.setattr(sync, "enqueue", fail)

    with pytest.raises(RuntimeError):
        check_in(client, staff)

    assert photos.deleted == list(photos.stored) != []
    assert sessions(db) == []


@pytest.mark.parametrize("path", [CHECK_IN, CHECK_OUT])
def test_only_an_active_employee_can_record_attendance(
    client: TestClient, db: Session, path: str
) -> None:
    admin = admin_headers(client, db)
    pending_employee(client, admin)
    pending = login(client, EMPLOYEE_PHONE)

    assert client.post(path).status_code == 401
    assert client.post(path, headers=admin).json()["code"] == "FORBIDDEN"
    assert client.post(path, headers=pending).json()["code"] == "ACCOUNT_NOT_ACTIVE"
