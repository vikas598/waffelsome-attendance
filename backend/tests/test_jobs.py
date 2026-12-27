"""The scheduled job. It is 6 PM on 10 March 2026 unless a test moves the clock."""

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.main import app
from app.models import AttendanceSession, Notification, SheetSyncJob
from app.models.enums import SessionStatus, SyncStatus
from app.services import sync
from app.services.sheets import get_sheets
from tests.helpers import FakePhotos, FakeSheets, SetTime, Staff, check_in

JOBS = "/api/v1/internal/jobs/run"
SECRET = "test-job-secret-that-is-long-enough"
TODAY = date(2026, 3, 10)


@pytest.fixture(autouse=True)
def secret(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("JOBS_SECRET", SECRET)
    get_settings.cache_clear()
    yield
    monkeypatch.undo()
    get_settings.cache_clear()


def run(client: TestClient, secret: str = SECRET):
    return client.post(JOBS, headers={"X-Jobs-Secret": secret})


def old_day(db: Session, staff: Staff, days_ago: int, photo: str | None) -> int:
    """A completed day with everything that gets deleted."""
    day = TODAY - timedelta(days=days_ago)
    arrived = datetime(day.year, day.month, day.day, 9, tzinfo=ZoneInfo("Asia/Kolkata"))
    record = AttendanceSession(
        employee_id=staff.id,
        outlet_id=staff.outlet_id,
        attendance_date=day,
        status=SessionStatus.COMPLETED,
        check_in_at=arrived,
        check_out_at=arrived + timedelta(hours=8),
        check_in_lat=12.5,
        check_in_lng=77.5,
        check_in_distance_m=3,
        check_in_photo_id=photo,
        check_out_lat=12.5,
        check_out_lng=77.5,
        check_out_distance_m=4,
        required_minutes=480,
        red_below_pct=75,
    )
    db.add(record)
    db.commit()
    return record.id


def stored(db: Session, record_id: int) -> AttendanceSession:
    return db.get_one(AttendanceSession, record_id, populate_existing=True)


def media(record: AttendanceSession) -> list:
    return [
        record.check_in_photo_id,
        record.check_in_lat,
        record.check_in_lng,
        record.check_out_lat,
        record.check_out_lng,
    ]


@pytest.mark.parametrize("given", ["", "wrong-secret-that-is-also-long-enough-yes"])
def test_the_job_needs_its_secret(client: TestClient, staff: Staff, given: str) -> None:
    response = run(client, given)

    assert (response.status_code, response.json()["code"]) == (401, "NOT_AUTHENTICATED")


@pytest.mark.parametrize("configured", ["", "short"])
def test_without_a_proper_secret_set_the_job_stays_locked(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, configured: str
) -> None:
    monkeypatch.setenv("JOBS_SECRET", configured)
    get_settings.cache_clear()

    assert run(client, configured).status_code == 401


def test_running_twice_closes_and_alerts_and_sends_once(
    client: TestClient, db: Session, staff: Staff, at: SetTime
) -> None:
    sheets = FakeSheets()
    assert check_in(client, staff).status_code == 201
    app.dependency_overrides[get_sheets] = lambda: sheets
    at(11, 9)

    first = run(client)

    assert first.status_code == 200, first.text
    assert first.json()["missed_checkouts"] == 1
    assert first.json()["sheet_sent"] > 0 and first.json()["failed"] == []
    (day,) = sheets.tabs["Daily Attendance"].values()
    assert "Incomplete" in day

    second = run(client)

    assert second.json() == {
        "missed_checkouts": 0,
        "media_deleted": 0,
        "media_failed": 0,
        "sheet_sent": 0,
        "sheet_failed": 0,
        "failed": [],
    }
    alerts = db.scalars(select(Notification).where(Notification.type == "missed_checkout")).all()
    assert len(alerts) == 1
    assert len(sheets.tabs["Daily Attendance"]) == 1


def test_media_goes_after_45_days_and_distances_stay(
    client: TestClient, db: Session, staff: Staff, photos: FakePhotos
) -> None:
    kept = old_day(db, staff, 45, "kept-photo")
    gone = old_day(db, staff, 46, "old-photo")
    no_photo = old_day(db, staff, 47, None)

    assert run(client).json()["media_deleted"] == 2

    assert photos.deleted == ["old-photo"]
    assert media(stored(db, kept))[0] == "kept-photo"
    for record_id in (gone, no_photo):
        record = stored(db, record_id)
        assert media(record) == [None] * 5 and record.media_purged_at is not None
        assert (record.check_in_distance_m, record.check_out_distance_m) == (3, 4)
    assert run(client).json()["media_deleted"] == 0


def test_a_photo_that_cannot_be_deleted_is_tried_again(
    client: TestClient, db: Session, staff: Staff, photos: FakePhotos
) -> None:
    record_id = old_day(db, staff, 60, "stuck-photo")
    photos.refuse_delete = True

    response = run(client)

    assert (response.status_code, response.json()["code"]) == (500, "JOB_FAILED")
    assert response.json()["failed"] == ["media"]
    assert stored(db, record_id).check_in_photo_id == "stuck-photo"

    photos.refuse_delete = False
    assert run(client).json()["media_deleted"] == 1


def test_a_sheet_failure_still_lets_the_other_steps_run(
    client: TestClient, db: Session, staff: Staff, at: SetTime
) -> None:
    sheets = FakeSheets()
    sheets.down = "Google answered 503: unavailable"
    record_id = old_day(db, staff, 60, "old-photo")
    assert check_in(client, staff).status_code == 201
    app.dependency_overrides[get_sheets] = lambda: sheets
    at(11, 9)

    response = run(client)

    assert response.status_code == 500 and response.json()["failed"] == ["sheet"]
    assert response.json()["missed_checkouts"] == 1
    assert stored(db, record_id).check_in_photo_id is None
    pending = db.scalars(
        select(SheetSyncJob.tab).where(SheetSyncJob.status == SyncStatus.PENDING)
    ).all()
    assert sync.ATTENDANCE_TAB in pending
