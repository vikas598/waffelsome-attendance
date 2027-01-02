"""The scheduled job. Running it again, or twice at once, repeats nothing."""

import logging
from collections.abc import Callable
from datetime import timedelta

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models import AppSettings, AttendanceSession
from app.models.enums import SessionStatus
from app.services import attendance, clock, face_photos, sync
from app.services.photos import PhotoStore
from app.services.sheets import Sheets

# What one run deletes at most; a backlog clears over the next runs.
PHOTOS_PER_RUN = 100

logger = logging.getLogger(__name__)


def purge_media(session: Session, photos: PhotoStore | None) -> tuple[int, int]:
    """Delete the photos and coordinates of days past the retention period.

    Distances stay. Returns how many days were cleared and how many could not be.
    """
    retention = session.get_one(AppSettings, 1).media_retention_days
    oldest_kept = clock.today(session) - timedelta(days=retention)
    records = session.scalars(
        select(AttendanceSession)
        .where(
            AttendanceSession.attendance_date < oldest_kept,
            AttendanceSession.status != SessionStatus.OPEN,
            or_(
                AttendanceSession.check_in_photo_id.is_not(None),
                AttendanceSession.check_in_lat.is_not(None),
                AttendanceSession.check_out_lat.is_not(None),
            ),
        )
        .order_by(AttendanceSession.attendance_date, AttendanceSession.id)
        .limit(PHOTOS_PER_RUN)
    ).all()
    cleared = failed = 0
    for record in records:
        photo_id = record.check_in_photo_id
        # The photo goes first: forgetting its id before that would leave it stored for good.
        if photo_id is not None and (photos is None or not photos.delete(photo_id)):
            failed += 1
            continue
        record.check_in_photo_id = None
        record.check_in_lat = record.check_in_lng = None
        record.check_out_lat = record.check_out_lng = None
        record.media_purged_at = clock.now()
        session.commit()
        cleared += 1
    return cleared, failed


def run(
    session: Session, *, photos: PhotoStore | None, sheets: Sheets | None
) -> dict[str, object]:
    """Do each step even if another breaks. `failed` names the ones that did not finish."""
    counts: dict[str, object] = {}
    failed: list[str] = []

    def step(name: str, work: Callable[[], dict[str, int]]) -> None:
        try:
            counts.update(work())
        except Exception as error:
            session.rollback()
            logger.error("Job step %s failed: %s", name, type(error).__name__)
            failed.append(name)

    def checkouts() -> dict[str, int]:
        return {"missed_checkouts": attendance.close_all_stale(session, clock.now())}

    def media() -> dict[str, int]:
        cleared, not_cleared = purge_media(session, photos)
        faces, faces_left = face_photos.purge(session, photos)
        cleared, not_cleared = cleared + faces, not_cleared + faces_left
        if not_cleared:
            failed.append("media")
        return {"media_deleted": cleared, "media_failed": not_cleared}

    def sheet() -> dict[str, int]:
        sent, not_sent = sync.send_pending(session, sheets)
        if not_sent:
            failed.append("sheet")
        return {"sheet_sent": sent, "sheet_failed": not_sent}

    step("missed_checkouts", checkouts)
    step("media", media)
    step("sheet", sheet)
    return {**counts, "failed": failed}
