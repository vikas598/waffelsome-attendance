"""Sending the queue to the Google Sheet. It is 6 PM on 10 March 2026."""

from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

from app.main import app
from app.models import (
    AttendanceSession,
    LeaveRequest,
    MonthlySummary,
    Notification,
    SheetSyncJob,
    User,
)
from app.models.enums import SyncStatus, UserRole
from app.services import finalize, sync
from app.services.sheets import get_sheets
from tests.helpers import (
    FakeSheets,
    SetTime,
    Staff,
    approve_leave,
    check_in,
    check_out,
    request_leave,
    work,
)

FEBRUARY = date(2026, 2, 1)


@pytest.fixture
def sheets() -> FakeSheets:
    return FakeSheets()


def jobs(db: Session, *conditions) -> list[SheetSyncJob]:
    query = select(SheetSyncJob).where(*conditions).order_by(SheetSyncJob.id)
    return list(db.scalars(query.execution_options(populate_existing=True)))


def waiting(db: Session) -> list[SheetSyncJob]:
    return jobs(db, SheetSyncJob.status == SyncStatus.PENDING)


def alerts(db: Session) -> list[Notification]:
    return list(db.scalars(select(Notification).where(Notification.type == sync.FAILED_ALERT)))


def test_every_tab_is_written_and_a_second_run_sends_nothing(
    client: TestClient, db: Session, staff: Staff, sheets: FakeSheets, at: SetTime
) -> None:
    assert check_in(client, staff).status_code == 201
    at(10, 23, 30)
    assert check_out(client, staff).status_code == 200
    leave = request_leave(client, staff.headers, "2026-03-12", "2026-03-13", "Fever")
    assert approve_leave(client, staff.admin, leave.json()["id"]).status_code == 200
    work(db, staff, [date(2026, 2, n) for n in range(1, 29)])
    admin_id = db.scalar(select(User.id).where(User.role == UserRole.ADMIN))
    finalize.finalize(db, actor_id=admin_id, month=FEBRUARY)

    queued = len(waiting(db))
    assert sync.send_pending(db, sheets) == (queued, 0)
    assert waiting(db) == []
    assert set(sheets.tabs) == {
        "Employees",
        "Outlets",
        "Daily Attendance",
        "Leave Requests",
        "Monthly Summary",
    }

    employee = sheets.row("Employees", staff.id)
    assert (employee["Code"], employee["Status"], employee["Home outlet"]) == (
        "WF001",
        "Active",
        "Test outlet",
    )
    session_id = db.scalar(
        select(AttendanceSession.id).where(AttendanceSession.attendance_date == date(2026, 3, 10))
    )
    day = sheets.row("Daily Attendance", session_id)
    assert (day["In"], day["Out"]) == ("2026-03-10 18:00", "2026-03-10 23:30")
    assert (day["Worked hours"], day["Required hours"], day["Status"]) == (5.5, 8, "Completed")
    request = sheets.row("Leave Requests", db.scalar(select(LeaveRequest.id)))
    assert (request["Paid days"], request["Unpaid days"], request["Status"]) == (2, 0, "Approved")
    month = sheets.row("Monthly Summary", db.scalar(select(MonthlySummary.id)))
    assert (month["Month"], month["State"], month["Monthly salary"], month["Payable"]) == (
        "2026-02",
        "Finalized",
        15000,
        15000,
    )

    # Nothing private leaves the app, and salary is only in the monthly summary.
    cells = {
        (tab, str(cell)) for tab, rows in sheets.tabs.items() for row in rows.values() for cell in row
    }
    for _, cell in cells:
        for private in ("12.5", "77.5", "test-photo", "Fever"):
            assert private not in cell
    assert {tab for tab, cell in cells if cell.startswith("15000")} == {"Monthly Summary"}

    writes = sheets.writes
    assert sync.send_pending(db, sheets) == (0, 0)
    assert sheets.writes == writes


def test_an_empty_value_is_written_so_the_cell_is_cleared(
    db: Session, staff: Staff, sheets: FakeSheets
) -> None:
    sync.send_pending(db, sheets)

    assert sheets.row("Employees", staff.id)["Last working day"] == ""


def test_a_change_to_a_waiting_record_keeps_one_row(db: Session, staff: Staff) -> None:
    before = {job.id: job.created_at for job in waiting(db)}

    sync.enqueue(db, sync.EMPLOYEES_TAB, staff.id)

    after = {job.id: job.created_at for job in waiting(db)}
    assert after.keys() == before.keys()
    assert [key for key in after if after[key] > before[key]] == [
        job.id for job in waiting(db) if job.tab == sync.EMPLOYEES_TAB
    ]


def test_a_change_made_while_sending_is_sent_again(
    db: Session, staff: Staff, sheets: FakeSheets
) -> None:
    def change() -> None:
        sheets.while_sending = None
        sync.enqueue(db, sync.EMPLOYEES_TAB, staff.id)

    sheets.while_sending = change
    sync.send_pending(db, sheets)

    (again,) = waiting(db)
    assert (again.tab, again.attempts) == (sync.EMPLOYEES_TAB, 0)
    assert sync.send_pending(db, sheets) == (1, 0)


def test_without_a_sheet_rows_wait_and_no_try_is_counted(db: Session, staff: Staff) -> None:
    queued = len(waiting(db))

    assert sync.send_pending(db, None) == (0, 0)

    assert [job.attempts for job in waiting(db)] == [0] * queued


def test_after_five_failures_a_row_is_given_up_and_admins_are_told_once(
    db: Session, staff: Staff, sheets: FakeSheets
) -> None:
    sheets.down = "Google answered 503: unavailable"
    queued = len(waiting(db))

    for _ in range(4):
        assert sync.send_pending(db, sheets) == (0, queued)
    assert len(waiting(db)) == queued and alerts(db) == []

    sync.send_pending(db, sheets)

    failed = jobs(db, SheetSyncJob.status == SyncStatus.FAILED)
    assert len(failed) == queued
    assert {(job.attempts, job.last_error) for job in failed} == {(5, sheets.down)}
    assert len(alerts(db)) == 1

    # A later change that also fails does not pile up a second unread alert.
    sync.enqueue(db, sync.EMPLOYEES_TAB, staff.id)
    for _ in range(5):
        sync.send_pending(db, sheets)
    assert len(alerts(db)) == 1

    # Once it works again, the newer row also clears the older failure of that record.
    sheets.down = None
    sync.enqueue(db, sync.EMPLOYEES_TAB, staff.id)
    assert sync.send_pending(db, sheets) == (1, 0)
    assert jobs(db, SheetSyncJob.tab == sync.EMPLOYEES_TAB, SheetSyncJob.status != "synced") == []


def test_sending_after_a_change_does_not_retry_old_failures(
    db: Session, staff: Staff, sheets: FakeSheets
) -> None:
    sheets.down = "Google answered 503: unavailable"
    sync.send_pending(db, sheets)
    sheets.down = None

    assert sync.send_pending(db, sheets, retry=False) == (0, 0)


def test_only_one_sender_runs_at_a_time(
    db: Session, staff: Staff, sheets: FakeSheets, engine: Engine
) -> None:
    queued = len(waiting(db))
    with engine.connect() as other:
        assert other.scalar(select(func.pg_try_advisory_xact_lock(sync._SENDER_LOCK)))
        assert sync.send_pending(db, sheets) == (0, 0)
        assert sheets.writes == 0

    assert sync.send_pending(db, sheets) == (queued, 0)


@pytest.fixture
def connected(client: TestClient, staff: Staff, sheets: FakeSheets) -> FakeSheets:
    """The app is connected to the Sheet from here on. The `client` fixture undoes this."""
    app.dependency_overrides[get_sheets] = lambda: sheets
    return sheets


def test_a_change_is_sent_straight_after_it_is_made(
    client: TestClient, db: Session, staff: Staff, connected: FakeSheets
) -> None:
    assert check_in(client, staff).status_code == 201

    assert len(connected.tabs["Daily Attendance"]) == 1
    assert waiting(db) == []


def test_a_sheet_that_is_down_does_not_stop_a_check_in(
    client: TestClient, db: Session, staff: Staff, connected: FakeSheets
) -> None:
    connected.down = "Google answered 503: unavailable"

    assert check_in(client, staff).status_code == 201

    assert {job.attempts for job in waiting(db)} == {1}
    # The next change does not use up another try on them.
    assert request_leave(client, staff.headers, "2026-03-12", "2026-03-12").status_code == 201
    assert sorted((job.tab, job.attempts) for job in waiting(db))[-1] == ("Outlets", 1)


def test_reading_and_refused_changes_send_nothing(
    client: TestClient, db: Session, staff: Staff, connected: FakeSheets
) -> None:
    assert client.get("/api/v1/me/today", headers=staff.headers).status_code == 200
    assert check_in(client, staff, metres=500).status_code != 201

    assert connected.writes == 0
