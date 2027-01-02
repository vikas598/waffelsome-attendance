"""Is the person checking in the one in the approved face photo?

A mismatch can be tried again twice. After that the check-in is accepted and the admins are told,
so a wrong answer never stops anyone starting work. Each outlet has it off, on, or recorded only:
then the first answer is kept for the admins and the employee notices nothing.
"""

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import AppSettings, AttendanceSession, FacePhoto, FaceTries, Outlet, User
from app.models.enums import FaceCheckMode, FaceResult, RequestStatus
from app.services import audit, clock
from app.services.face_match import Comparison, FaceMatcher
from app.services.photos import PhotoStore

TRIES = 3
# Retakes cost no minutes. Past this, someone else may have made the first try for them.
RETAKES_LAST = timedelta(minutes=10)


@dataclass(frozen=True)
class Check:
    # Null when faces are not checked at the outlet, or Amazon is not set up.
    result: FaceResult | None
    similarity: float | None
    face_photo_id: int | None
    check_in_at: datetime


def _advice(seen: Comparison) -> str:
    if seen.faces == 0:
        return "We could not see your face. Face the light and hold the phone at eye level."
    if seen.faces > 1:
        return "Only you should be in the photo. Move away from other people and pictures."
    return "We could not match your face. Face the light and take off any cap, mask or glasses."


def _add_try(session: Session, employee_id: int, day: date, now: datetime) -> int:
    # Two taps at once take turns, so the count is right.
    session.execute(select(User.id).where(User.id == employee_id).with_for_update())
    row = session.get(FaceTries, (employee_id, day), populate_existing=True)
    if row is None:
        row = FaceTries(employee_id=employee_id, attendance_date=day, tries=0, first_at=now)
        session.add(row)
    row.tries += 1
    tries = row.tries
    session.commit()
    return tries


def check(
    session: Session,
    photos: PhotoStore,
    matcher: FaceMatcher | None,
    mode: FaceCheckMode,
    *,
    employee_id: int,
    day: date,
    now: datetime,
    photo: bytes,
) -> Check:
    """The result to keep with the check-in, or an error asking for another photo.

    Commits, so that no connection is held while Amazon answers.
    """
    if matcher is None or mode == FaceCheckMode.OFF:
        return Check(None, None, None, now)
    face = session.scalar(
        select(FacePhoto).where(
            FacePhoto.employee_id == employee_id, FacePhoto.status == RequestStatus.APPROVED
        )
    )
    face_id, stored_id = (face.id, face.photo_id) if face else (None, None)
    limit = session.get_one(AppSettings, 1).face_match_pct
    session.commit()

    approved = photos.read(stored_id) if stored_id else None
    seen = matcher.compare(approved, photo) if approved else None
    similarity = seen.similarity if seen and seen.faces == 1 else None
    if seen is None:
        result = FaceResult.NOT_CHECKED
    elif similarity is not None and similarity >= limit:
        result = FaceResult.MATCHED
    else:
        result = FaceResult.NOT_MATCHED
    if mode == FaceCheckMode.RECORD:
        return Check(result, similarity, face_id, now)

    if result == FaceResult.NOT_MATCHED:
        left = TRIES - _add_try(session, employee_id, day, now)
        if left > 0:
            times = "1 more time" if left == 1 else f"{left} more times"
            raise AppError(
                "FACE_NOT_MATCHED",
                f"{_advice(seen)} You can try {times}. After that you are checked in anyway "
                "and an admin looks at the photo.",
                422,
                tries_left=left,
            )

    tried = session.get(FaceTries, (employee_id, day), populate_existing=True)
    recent = tried is not None and now - tried.first_at <= RETAKES_LAST
    # min: of two taps at once, the later one can be the first counted.
    return Check(result, similarity, face_id, min(tried.first_at, now) if recent else now)


def review(session: Session, *, actor_id: int, session_id: int, same_person: bool) -> None:
    """Keep what an admin says after comparing the photos. Hours and salary stay as they are."""
    record = session.get(AttendanceSession, session_id, with_for_update=True)
    if record is None or record.face_photo_id is None:
        raise AppError("NOT_FOUND", "There is no face check for that day.", 404)
    before = record.face_same_person
    record.face_same_person = same_person
    record.face_reviewed_by = actor_id
    record.face_reviewed_at = clock.now()
    audit.record(
        session,
        actor_id=actor_id,
        action="face_reviewed",
        entity="attendance_session",
        entity_id=record.id,
        before={"same_person": before},
        after={
            "same_person": same_person,
            "employee_id": record.employee_id,
            "attendance_date": record.attendance_date,
        },
    )
    session.commit()


def results(session: Session, matcher: FaceMatcher | None) -> dict[str, Any]:
    """How the matching has done at each outlet, for as long as check-in photos are kept."""
    settings = session.get_one(AppSettings, 1)
    since = clock.today(session) - timedelta(days=settings.media_retention_days)
    day = AttendanceSession
    matched = day.face_result == FaceResult.MATCHED
    not_matched = day.face_result == FaceResult.NOT_MATCHED
    counts = {
        "matched": matched,
        "not_matched": not_matched,
        "not_checked": day.face_result == FaceResult.NOT_CHECKED,
        "to_review": and_(not_matched, day.face_same_person.is_(None)),
        "wrongly_matched": and_(matched, day.face_same_person.is_(False)),
        "wrongly_not_matched": and_(not_matched, day.face_same_person.is_(True)),
    }
    recent = and_(day.attendance_date >= since, day.face_result.is_not(None))
    rows = session.execute(
        select(
            Outlet.id,
            Outlet.name,
            Outlet.face_check,
            *(func.count(day.id).filter(which).label(name) for name, which in counts.items()),
        )
        .outerjoin(day, and_(day.outlet_id == Outlet.id, recent))
        .group_by(Outlet.id)
        .having(or_(func.count(day.id) > 0, Outlet.face_check != FaceCheckMode.OFF))
        .order_by(func.lower(Outlet.name))
    )
    lowest_same, highest_different = session.execute(
        select(
            func.min(day.face_similarity).filter(day.face_same_person.is_(True)),
            func.max(day.face_similarity).filter(day.face_same_person.is_(False)),
        ).where(recent)
    ).one()
    return {
        "connected": matcher is not None,
        "days": settings.media_retention_days,
        "match_pct": settings.face_match_pct,
        "lowest_same": lowest_same,
        "highest_different": highest_different,
        "outlets": [
            {
                "outlet_id": row.id,
                "outlet_name": row.name,
                "face_check": row.face_check,
                **{name: getattr(row, name) for name in counts},
            }
            for row in rows
        ],
    }
