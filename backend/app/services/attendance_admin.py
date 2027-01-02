"""What admins see of attendance. Read only: times change through missed entry requests."""

from datetime import date, timedelta
from typing import Any

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import (
    AppSettings,
    AttendanceCorrection,
    AttendanceSession,
    EmployeeProfile,
    FacePhoto,
    Outlet,
    User,
)
from app.models.enums import FaceResult, RequestStatus, SessionStatus
from app.services import attendance, clock
from app.services.photos import PhotoStore

PAGE_SIZE = 100
MAX_RANGE_DAYS = 31
PHOTO_LINK_LIFETIME = timedelta(minutes=5)


def records(
    session: Session,
    *,
    start: date | None,
    end: date | None,
    outlet_id: int | None,
    employee_id: int | None,
    status: SessionStatus | None,
    face: str | None,
    page: int,
) -> dict[str, Any]:
    """Days with a check-in, newest first. With no dates, the current attendance day."""
    today = clock.today(session)
    start = start or end or today
    end = end or start
    if not 0 <= (end - start).days < MAX_RANGE_DAYS:
        raise AppError(
            "INVALID_DATE",
            f"Choose a range of up to {MAX_RANGE_DAYS} days that ends on or after it starts.",
            422,
        )
    now = clock.now()
    # Held so that each row below reads them from the session, not the database.
    settings = session.get_one(AppSettings, 1)

    conditions = [AttendanceSession.attendance_date.between(start, end)]
    if outlet_id is not None:
        conditions.append(AttendanceSession.outlet_id == outlet_id)
    if employee_id is not None:
        conditions.append(AttendanceSession.employee_id == employee_id)
    if status is not None:
        # An open session past the cutoff is incomplete, whether or not the job has marked it.
        limit = now - timedelta(hours=settings.checkout_cutoff_hours)
        is_open = AttendanceSession.status == SessionStatus.OPEN
        if status == SessionStatus.OPEN:
            conditions.append(and_(is_open, AttendanceSession.check_in_at > limit))
        elif status == SessionStatus.INCOMPLETE:
            conditions.append(
                or_(
                    AttendanceSession.status == SessionStatus.INCOMPLETE,
                    and_(is_open, AttendanceSession.check_in_at <= limit),
                )
            )
        else:
            conditions.append(AttendanceSession.status == status)

    if face == "to_review":
        conditions.append(AttendanceSession.face_result == FaceResult.NOT_MATCHED)
        conditions.append(AttendanceSession.face_same_person.is_(None))
    elif face is not None:
        conditions.append(AttendanceSession.face_result == FaceResult(face))

    found = session.execute(
        select(AttendanceSession, User.full_name, EmployeeProfile.employee_code)
        .join(User, User.id == AttendanceSession.employee_id)
        .join(EmployeeProfile, EmployeeProfile.user_id == AttendanceSession.employee_id)
        .where(*conditions)
        .order_by(
            AttendanceSession.attendance_date.desc(), User.full_name, AttendanceSession.id
        )
        .offset((page - 1) * PAGE_SIZE)
        .limit(PAGE_SIZE + 1)  # one extra says whether there is another page
    ).all()
    shown = found[:PAGE_SIZE]
    outlets = session.scalars(
        select(Outlet).where(
            Outlet.id.in_(
                {record.outlet_id for record, _, _ in shown}
                | {record.check_out_outlet_id for record, _, _ in shown if record.check_out_outlet_id}
            )
        )
    ).all()
    corrections = _approved_corrections(session, [record.id for record, _, _ in shown])

    reviewers = {
        user.id: user.full_name
        for user in session.scalars(
            select(User).where(User.id.in_({record.face_reviewed_by for record, _, _ in shown}))
        )
    }

    rows = [
        {
            **attendance.day_view(session, record, now),
            "id": record.id,
            "employee_id": record.employee_id,
            "employee_name": name,
            "employee_code": code,
            "source": record.source,
            "check_in_distance_m": record.check_in_distance_m,
            "check_out_distance_m": record.check_out_distance_m,
            "has_photo": record.check_in_photo_id is not None,
            "face": _face_view(record, reviewers),
            "corrections": corrections.get(record.id, []),
        }
        for record, name, code in shown
    ]
    del outlets  # only needed while the rows were built
    return {
        "timezone": settings.timezone,
        "start": start,
        "end": end,
        "rows": rows,
        "has_more": len(found) > PAGE_SIZE,
    }


def _face_view(record: AttendanceSession, reviewers: dict[int, str]) -> dict[str, Any] | None:
    if record.face_result is None:
        return None
    return {
        "result": record.face_result,
        "similarity": record.face_similarity,
        "compared_with_photo": record.face_photo_id is not None,
        "same_person": record.face_same_person,
        "reviewed_by": reviewers.get(record.face_reviewed_by),
        "reviewed_at": record.face_reviewed_at,
    }


def _approved_corrections(
    session: Session, session_ids: list[int]
) -> dict[int, list[dict[str, Any]]]:
    """The approved missed entry requests behind each day, oldest first."""
    found = session.execute(
        select(AttendanceCorrection, User.full_name)
        .join(User, User.id == AttendanceCorrection.decided_by)
        .where(
            AttendanceCorrection.session_id.in_(session_ids),
            AttendanceCorrection.status == RequestStatus.APPROVED,
        )
        .order_by(AttendanceCorrection.decided_at, AttendanceCorrection.id)
    )
    by_session: dict[int, list[dict[str, Any]]] = {}
    for request, approver in found:
        by_session.setdefault(request.session_id, []).append(
            {
                "type": request.type,
                "reason": request.reason,
                "approved_by": approver,
                "approved_at": request.decided_at,
            }
        )
    return by_session


def photo_link(session: Session, photos: PhotoStore, session_id: int) -> dict[str, Any]:
    record = session.get(AttendanceSession, session_id)
    if record is None or record.check_in_photo_id is None:
        raise AppError("NOT_FOUND", "There is no photo for that day.", 404)
    expires_at = clock.now() + PHOTO_LINK_LIFETIME
    face = session.get(FacePhoto, record.face_photo_id) if record.face_photo_id else None
    return {
        "url": photos.link(record.check_in_photo_id, expires_at),
        "face_photo_url": (
            photos.link(face.photo_id, expires_at) if face and face.photo_id else None
        ),
        "expires_at": expires_at,
    }
