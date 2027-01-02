"""Settings, the Sheet queue and the audit log. It is 6 PM on 10 March 2026."""

from datetime import date

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.main import app
from app.models import AuditLog, LeaveDay, SheetSyncJob
from app.models.enums import SyncStatus
from app.services import leave, sync
from app.services.sheets import get_sheets
from tests.helpers import FakeSheets, SetTime, Staff, approve_leave, request_leave

SETTINGS = "/api/v1/admin/settings"
SYNC = "/api/v1/admin/sync-jobs"
AUDIT = "/api/v1/admin/audit-logs"


def change(client: TestClient, staff: Staff, **values: object):
    return client.patch(SETTINGS, headers=staff.admin, json=values)


def leave_of(client: TestClient, staff: Staff, start: str, end: str) -> None:
    created = request_leave(client, staff.headers, start, end)
    assert created.status_code == 201, created.text
    assert approve_leave(client, staff.admin, created.json()["id"]).status_code == 200


def paid(db: Session, month: int) -> int:
    days = db.scalars(select(LeaveDay).execution_options(populate_existing=True))
    return sum(day.is_paid for day in days if day.leave_date.month == month)


def test_the_limits_start_as_the_srs_gives_them(client: TestClient, staff: Staff) -> None:
    assert client.get(SETTINGS, headers=staff.admin).json() == {
        "checkout_cutoff_hours": 14,
        "paid_leaves_per_month": 4,
        "max_leaves_per_outlet": 2,
        "payroll_divisor": 26,
        "media_retention_days": 45,
        "face_match_pct": 80,
    }


def test_a_change_is_saved_and_logged_once(client: TestClient, db: Session, staff: Staff) -> None:
    assert change(client, staff, payroll_divisor=30).json()["payroll_divisor"] == 30
    assert change(client, staff, payroll_divisor=30).status_code == 200

    (entry,) = db.scalars(select(AuditLog).where(AuditLog.action == "settings_updated")).all()
    assert (entry.before_data, entry.after_data) == ({"payroll_divisor": 26}, {"payroll_divisor": 30})


def test_limits_outside_their_range_are_refused(client: TestClient, staff: Staff) -> None:
    for values in (
        {"checkout_cutoff_hours": 0},
        {"checkout_cutoff_hours": 24},
        {"paid_leaves_per_month": -1},
        {"payroll_divisor": 0},
        {"media_retention_days": 0},
        {"day_start_hour": 3},
    ):
        assert change(client, staff, **values).status_code == 422, values


def test_a_new_paid_leave_limit_starts_this_month(
    client: TestClient, db: Session, staff: Staff, at: SetTime
) -> None:
    at(2, 12, month=2)
    leave_of(client, staff, "2026-02-02", "2026-02-07")  # six days: 4 paid
    at(10, 18)
    leave_of(client, staff, "2026-03-12", "2026-03-17")
    assert (paid(db, 2), paid(db, 3)) == (4, 4)

    assert change(client, staff, paid_leaves_per_month=5).status_code == 200

    assert (paid(db, 2), paid(db, 3)) == (4, 5)
    preview = leave.split(db, staff.id, [date(2026, 4, 1)])
    assert preview[0]["allowance"] == 5

    # Splitting February again later still uses the limit it had then.
    change(client, staff, paid_leaves_per_month=1)
    leave.recalculate(db, staff.id, [date(2026, 2, 2)])
    db.commit()
    assert (paid(db, 2), paid(db, 3)) == (4, 1)


def test_the_queue_shows_failures_and_retries_them(
    client: TestClient, db: Session, staff: Staff
) -> None:
    sheets = FakeSheets()
    sheets.down = "Google answered 403: The caller does not have permission"
    for _ in range(sync.MAX_ATTEMPTS):
        sync.send_pending(db, sheets)

    before = client.get(SYNC, headers=staff.admin).json()
    assert before["connected"] is False and before["waiting"] == 0
    assert before["failed"] == len(before["jobs"]) > 0
    assert before["jobs"][0]["last_error"] == sheets.down

    app.dependency_overrides[get_sheets] = lambda: sheets
    sheets.down = None
    job = before["jobs"][0]
    response = client.post(f"{SYNC}/{job['id']}/retry", headers=staff.admin)

    assert response.status_code == 200, response.text
    after = client.get(SYNC, headers=staff.admin).json()
    assert after["connected"] is True and after["failed"] == before["failed"] - 1
    assert int(job["record_key"]) in sheets.tabs[job["tab"]]
    assert "sync_retried" in db.scalars(select(AuditLog.action)).all()


def test_only_a_failed_row_can_be_retried(client: TestClient, db: Session, staff: Staff) -> None:
    job_id = db.scalar(
        select(SheetSyncJob.id).where(SheetSyncJob.status == SyncStatus.PENDING).limit(1)
    )

    waiting = client.post(f"{SYNC}/{job_id}/retry", headers=staff.admin)
    missing = client.post(f"{SYNC}/999999/retry", headers=staff.admin)

    assert (waiting.status_code, waiting.json()["code"]) == (409, "SYNC_NOT_FAILED")
    assert missing.status_code == 404


def test_the_audit_log_can_be_filtered(client: TestClient, staff: Staff) -> None:
    change(client, staff, max_leaves_per_outlet=3)

    def get(query: str = "") -> dict:
        return client.get(f"{AUDIT}{query}", headers=staff.admin).json()

    everything = get()
    admin = everything["actors"][0]
    assert everything["items"][0]["action"] == "settings_updated"
    assert everything["items"][0]["actor_name"] == "Test Admin"
    assert {"employee_approved", "settings_updated"} <= set(everything["actions"])

    assert get("?action=settings_updated")["total"] == 1
    # The first admin was made from the command line, so that entry names no one.
    theirs = [item for item in everything["items"] if item["actor_name"] == admin["name"]]
    assert 0 < get(f"?actor_id={admin['id']}")["total"] == len(theirs) < everything["total"]
    assert get(f"?actor_id={staff.id}")["total"] == 0
    # The entries carry the database's own time, so the dates are far either side of it.
    assert get("?from=2099-01-01")["total"] == 0
    assert get("?to=2000-01-01")["total"] == 0
    assert get("?from=2000-01-01&to=2099-01-01")["total"] == everything["total"]
    assert get("?page=2")["items"] == []
