"""Queue for the Google Sheets copy. Rows are sent in Phase 7."""

from sqlalchemy import text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import SheetSyncJob

EMPLOYEES_TAB = "Employees"
OUTLETS_TAB = "Outlets"
ATTENDANCE_TAB = "Daily Attendance"
LEAVE_TAB = "Leave Requests"
MONTHLY_TAB = "Monthly Summary"


def enqueue(session: Session, tab: str, record_key: int) -> None:
    """Mark a record for syncing, in the caller's transaction. One pending row per record."""
    session.execute(
        insert(SheetSyncJob)
        .values(tab=tab, record_key=str(record_key))
        .on_conflict_do_nothing(
            index_elements=["tab", "record_key"], index_where=text("status = 'pending'")
        )
    )
