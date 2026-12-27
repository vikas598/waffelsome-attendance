"""The queue for the Google Sheets copy, and the sender.

`enqueue` runs in the caller's transaction. A record has at most one waiting row; a later
change stamps that row again, so a change made while it is being sent is not lost.
"""

import logging
from collections import defaultdict
from collections.abc import Callable

from sqlalchemy import func, select, text, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import Notification, SheetSyncJob
from app.models.enums import SyncStatus
from app.services import audit, clock, notifications, sheet_rows
from app.services.sheet_rows import (
    ATTENDANCE_TAB,
    EMPLOYEES_TAB,
    LEAVE_TAB,
    MONTHLY_TAB,
    OUTLETS_TAB,
)
from app.services.sheets import Sheets, SheetsError

__all__ = [
    "ATTENDANCE_TAB",
    "EMPLOYEES_TAB",
    "LEAVE_TAB",
    "MONTHLY_TAB",
    "OUTLETS_TAB",
    "enqueue",
    "overview",
    "retry",
    "send_now",
    "send_pending",
]

MAX_ATTEMPTS = 5
BATCH_SIZE = 200
# How many times one change's sender goes back for rows queued while it was busy.
ROUNDS = 5
# Any number that nothing else locks.
_SENDER_LOCK = 8_531_907
FAILED_ALERT = "sheet_sync_failed"

logger = logging.getLogger(__name__)


def enqueue(session: Session, tab: str, record_key: int) -> None:
    """Mark a record for syncing, in the caller's transaction. One pending row per record."""
    session.execute(
        insert(SheetSyncJob)
        .values(tab=tab, record_key=str(record_key))
        .on_conflict_do_update(
            index_elements=["tab", "record_key"],
            index_where=text("status = 'pending'"),
            set_={"created_at": func.clock_timestamp()},
        )
    )


def _set(session: Session, *conditions, **values) -> int:
    statement = update(SheetSyncJob).where(*conditions).values(**values)
    return session.execute(statement.execution_options(synchronize_session=False)).rowcount


def _claim(session: Session, job) -> bool:
    """Lock the row, unless it was stamped again since it was read or is being stamped now.

    Never waiting for that lock means the sender cannot deadlock with a change being saved.
    """
    query = select(SheetSyncJob.id).where(
        SheetSyncJob.id == job.id, SheetSyncJob.created_at == job.created_at
    )
    return session.scalar(query.with_for_update(skip_locked=True)) is not None


def _mark_sent(session: Session, job) -> bool:
    if not _claim(session, job):
        return False
    now = clock.now()
    _set(
        session,
        SheetSyncJob.id == job.id,
        status=SyncStatus.SYNCED,
        attempts=job.attempts + 1,
        last_attempt_at=now,
        synced_at=now,
        last_error=None,
    )
    # What failed for this record earlier is in the Sheet now.
    _set(
        session,
        SheetSyncJob.tab == job.tab,
        SheetSyncJob.record_key == job.record_key,
        SheetSyncJob.status == SyncStatus.FAILED,
        status=SyncStatus.SYNCED,
        synced_at=now,
        last_error=None,
    )
    return True


def _mark_failed(session: Session, job, message: str) -> bool:
    """Count the try. True if that was the last one."""
    if not _claim(session, job):
        return False
    attempts = job.attempts + 1
    values = {"attempts": attempts, "last_attempt_at": clock.now(), "last_error": message[:500]}
    if attempts >= MAX_ATTEMPTS:
        values["status"] = SyncStatus.FAILED
    _set(session, SheetSyncJob.id == job.id, **values)
    return attempts >= MAX_ATTEMPTS


def _alert_admins(session: Session) -> None:
    """One alert until it is read, however many rows fail."""
    unread = session.scalar(
        select(Notification.id)
        .where(Notification.type == FAILED_ALERT, Notification.read_at.is_(None))
        .limit(1)
    )
    if unread is None:
        notifications.notify_admins(
            session,
            FAILED_ALERT,
            "Some changes could not be copied to the Google Sheet. See Settings, Sheet sync.",
            {},
        )


def send_pending(
    session: Session, sheets: Sheets | None, *, retry: bool = True, limit: int = BATCH_SIZE
) -> tuple[int, int]:
    """Send waiting rows and commit. Returns how many were sent and how many failed.

    With retry off only rows never tried are sent, so a burst of changes while Google is down
    does not use up a row's tries.
    """
    if sheets is None:
        return 0, 0
    # One sender at a time, or two could append the same record. Released at commit.
    if not session.scalar(select(func.pg_try_advisory_xact_lock(_SENDER_LOCK))):
        session.commit()
        return 0, 0

    conditions = [SheetSyncJob.status == SyncStatus.PENDING]
    if not retry:
        conditions.append(SheetSyncJob.attempts == 0)
    jobs = session.execute(
        select(
            SheetSyncJob.id,
            SheetSyncJob.tab,
            SheetSyncJob.record_key,
            SheetSyncJob.created_at,
            SheetSyncJob.attempts,
        )
        .where(*conditions)
        .order_by(SheetSyncJob.created_at, SheetSyncJob.id)
        .limit(limit)
    ).all()
    by_tab = defaultdict(list)
    for job in jobs:
        by_tab[job.tab].append(job)

    sent = failed = 0
    gave_up = False
    for tab, group in by_tab.items():
        header, rows = sheet_rows.build(session, tab, [int(job.record_key) for job in group])
        try:
            if rows:
                sheets.upsert(tab, header, rows)
        except Exception as error:
            if isinstance(error, SheetsError):
                message = str(error)
            else:
                message = f"Could not be sent ({type(error).__name__})."
            logger.warning("Sheet tab %s was not written: %s", tab, type(error).__name__)
            for job in group:
                gave_up = _mark_failed(session, job, message) or gave_up
            failed += len(group)
        else:
            sent += sum(_mark_sent(session, job) for job in group)
    if gave_up:
        _alert_admins(session)
    session.commit()
    return sent, failed


def send_now(new_session: Callable[[], Session], sheets: Sheets) -> None:
    """Send what has never been tried, after a change. Failures are left for the job."""
    try:
        with new_session() as session:
            for _ in range(ROUNDS):
                sent, failed = send_pending(session, sheets, retry=False)
                if failed or not sent:
                    break
    except Exception as error:
        logger.warning("Sheet sync did not run: %s", type(error).__name__)


def overview(session: Session, *, connected: bool) -> dict:
    """What is waiting and what has been given up, the failures first."""
    counts = dict(
        session.execute(
            select(SheetSyncJob.status, func.count()).group_by(SheetSyncJob.status)
        ).all()
    )
    jobs = session.scalars(
        select(SheetSyncJob)
        .where(SheetSyncJob.status != SyncStatus.SYNCED)
        .order_by(SheetSyncJob.status.desc(), SheetSyncJob.created_at.desc())
        .limit(100)
    )
    return {
        "connected": connected,
        "waiting": counts.get(SyncStatus.PENDING, 0),
        "failed": counts.get(SyncStatus.FAILED, 0),
        "jobs": list(jobs),
    }


def retry(session: Session, *, actor_id: int, job_id: int) -> None:
    """Queue a given-up row again with all its tries."""
    job = session.get(SheetSyncJob, job_id, with_for_update=True)
    if job is None:
        raise AppError("NOT_FOUND", "That row does not exist.", 404)
    if job.status != SyncStatus.FAILED:
        raise AppError("SYNC_NOT_FAILED", "That row has not failed.", 409)
    enqueue(session, job.tab, int(job.record_key))
    _set(
        session,
        SheetSyncJob.tab == job.tab,
        SheetSyncJob.record_key == job.record_key,
        SheetSyncJob.status == SyncStatus.PENDING,
        attempts=0,
        last_error=None,
    )
    audit.record(
        session,
        actor_id=actor_id,
        action="sync_retried",
        entity="sheet_sync_job",
        entity_id=job.id,
        after={"tab": job.tab, "record_key": job.record_key},
    )
    session.delete(job)
    session.commit()
