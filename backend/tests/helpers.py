"""Test data. Every row made here is rolled back after the test."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.cli import create_admin
from app.models import AttendanceSession, User
from app.models.enums import SessionStatus
from app.services import attendance, clock
from app.services.photos import FOLDER, PROFILE_FOLDER
from app.services.sheets import SheetsError

PASSWORD = "waffle123"
ADMIN_PHONE = "+919000000001"
EMPLOYEE_PHONE = "+919000000002"

CHECK_IN = "/api/v1/me/attendance/check-in"
CHECK_OUT = "/api/v1/me/attendance/check-out"
JPEG = attendance.JPEG_START + b"made-up picture"
METRE = 1 / 111_195  # of latitude, in degrees

SetTime = Callable[..., None]


@dataclass
class Staff:
    admin: dict[str, str]
    headers: dict[str, str]
    id: int
    outlet_id: int


class FakePhotos:
    """Stands in for Cloudinary: keeps photos in memory."""

    def __init__(self) -> None:
        self.stored: dict[str, bytes] = {}
        # Kept apart from check-in photos, which other tests count.
        self.profiles: dict[str, bytes] = {}
        self.deleted: list[str] = []
        self.refuse_delete = False

    def upload(self, data: bytes, folder: str = FOLDER) -> str:
        store, kind = self.stored, "photo"
        if folder == PROFILE_FOLDER:
            store, kind = self.profiles, "profile"
        photo_id = f"test-{kind}-{len(store) + 1}"
        store[photo_id] = data
        return photo_id

    def delete(self, photo_id: str) -> bool:
        if self.refuse_delete:
            return False
        self.deleted.append(photo_id)
        return True

    def link(self, photo_id: str, expires_at: datetime) -> str:
        return f"https://photos.test/{photo_id}"


class FakeSheets:
    """Stands in for Google Sheets: tab -> record ID -> row."""

    def __init__(self) -> None:
        self.tabs: dict[str, dict[int, list]] = {}
        self.headers: dict[str, list[str]] = {}
        self.writes = 0
        self.down: str | None = None
        self.while_sending: Callable[[], None] | None = None

    def upsert(self, tab: str, header: list[str], rows: list[list]) -> None:
        if self.down:
            raise SheetsError(self.down)
        if self.while_sending:
            self.while_sending()
        self.writes += 1
        self.headers[tab] = header
        for row in rows:
            assert len(row) == len(header)
            self.tabs.setdefault(tab, {})[row[0]] = row

    def row(self, tab: str, record_id: int) -> dict:
        return dict(zip(self.headers[tab], self.tabs[tab][record_id], strict=True))


def send_registration(
    client: TestClient,
    *,
    full_name: str = "Test Employee",
    phone: str = EMPLOYEE_PHONE,
    password: str = PASSWORD,
    photo: bytes | None = JPEG,
):
    """The sign-up form, as the app sends it."""
    return client.post(
        "/api/v1/auth/register",
        data={"full_name": full_name, "phone": phone, "password": password},
        files=None if photo is None else {"photo": ("me.jpg", photo, "image/jpeg")},
    )


def register(client: TestClient, phone: str = EMPLOYEE_PHONE, name: str = "Test Employee") -> None:
    response = send_registration(client, phone=phone, full_name=name)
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


def pending_employee(client: TestClient, admin: dict[str, str], phone: str = EMPLOYEE_PHONE) -> int:
    register(client, phone=phone)
    pending = client.get("/api/v1/admin/employees?status=pending", headers=admin).json()
    return next(item["id"] for item in pending if item["phone"] == phone)


def approve(client: TestClient, admin: dict[str, str], employee_id: int, **changes: object):
    # The attendance day, as the app counts it: before 5 AM it is still yesterday.
    today = clock.attendance_date(datetime.now(UTC), "Asia/Kolkata", 5)
    body = {"joining_date": today.isoformat(), "monthly_salary": "15000", **changes}
    return client.post(
        f"/api/v1/admin/employees/{employee_id}/approve", headers=admin, json=body
    )


def active_employee(client: TestClient, admin: dict[str, str], **changes: object) -> int:
    """An approved employee, with a shift and an outlet made for them unless given."""
    if "outlet_id" not in changes:
        add_shift(client, admin)
        changes["outlet_id"] = add_outlet(client, admin)["id"]
    employee_id = pending_employee(client, admin)
    response = approve(client, admin, employee_id, **changes)
    assert response.status_code == 200, response.text
    return employee_id


def add_outlet(client: TestClient, admin: dict[str, str], **changes: object) -> dict:
    response = client.post("/api/v1/admin/outlets", headers=admin, json=outlet_body(**changes))
    assert response.status_code == 201, response.text
    return response.json()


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


def leave_preview(client: TestClient, headers: dict[str, str], start: str, end: str):
    return client.get(f"/api/v1/me/leaves/preview?start={start}&end={end}", headers=headers)


def request_leave(
    client: TestClient, headers: dict[str, str], start: str, end: str, reason: str | None = None
):
    body = {"start_date": start, "end_date": end, "reason": reason}
    return client.post("/api/v1/me/leaves", headers=headers, json=body)


def colleague(
    client: TestClient, admin: dict[str, str], outlet_id: int, phone: str
) -> tuple[int, dict[str, str]]:
    """Another approved employee at the outlet: their id and login."""
    employee_id = pending_employee(client, admin, phone=phone)
    response = approve(
        client, admin, employee_id, outlet_id=outlet_id, joining_date="2026-01-01"
    )
    assert response.status_code == 200, response.text
    return employee_id, login(client, phone)


def approve_leave(client: TestClient, admin: dict[str, str], request_id: int, **body: object):
    return client.post(f"/api/v1/admin/leaves/{request_id}/approve", headers=admin, json=body)


def work(
    db: Session,
    staff: Staff,
    on: list[date],
    *,
    hours: float = 8,
    outlet_id: int | None = None,
) -> None:
    """Completed days from 9 AM, put straight into the database."""
    for day in on:
        arrived = datetime(day.year, day.month, day.day, 9, tzinfo=ZoneInfo("Asia/Kolkata"))
        db.add(
            AttendanceSession(
                employee_id=staff.id,
                outlet_id=outlet_id or staff.outlet_id,
                attendance_date=day,
                status=SessionStatus.COMPLETED,
                check_in_at=arrived,
                check_out_at=arrived + timedelta(hours=hours),
                required_minutes=480,
                red_below_pct=75,
            )
        )
    db.commit()
