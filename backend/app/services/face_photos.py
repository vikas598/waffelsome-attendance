"""The photo each employee's check-ins are to be compared with.

Kept apart from the profile photo, which its owner can change at any time. This one counts only
after an admin approves it, and only an admin can have it replaced.
"""

from typing import Any, Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import EmployeeProfile, FacePhoto, User
from app.models.enums import AccountStatus, RequestStatus
from app.services import audit, clock, notifications, profile_photos
from app.services.photos import FACE_FOLDER, PhotoStore

# The wording in frontend/src/employee/FacePhotoPage.tsx. Raise both when its meaning changes.
CONSENT_VERSION = 1
LIVE = (RequestStatus.PENDING, RequestStatus.APPROVED)
ENDED = (RequestStatus.REJECTED, RequestStatus.CANCELLED)
# What one run of the job deletes at most.
PER_RUN = 100

Show = Literal["pending", "approved", "missing"]


def _lock_user(session: Session, user_id: int) -> User:
    """Makes a new photo, a decision and a change of status take turns."""
    return session.scalars(
        select(User)
        .where(User.id == user_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).one()


def _live(session: Session, employee_id: int) -> FacePhoto | None:
    return session.scalar(
        select(FacePhoto)
        .where(FacePhoto.employee_id == employee_id, FacePhoto.status.in_(LIVE))
        .execution_options(populate_existing=True)
    )


def _ensure_may_send(user: User, live: FacePhoto | None) -> None:
    if user.status != AccountStatus.ACTIVE:
        raise AppError("ACCOUNT_NOT_ACTIVE", "Your account is not active.", 403)
    if live is not None and live.status == RequestStatus.APPROVED:
        raise AppError(
            "FACE_PHOTO_APPROVED",
            "Your face photo is already approved. Ask your admin if it needs to change.",
            409,
        )


def delete_stored(session: Session, photos: PhotoStore | None, row: FacePhoto | None) -> bool:
    """Delete the photo of a row that has ended. If it fails, the job tries again."""
    if row is None or row.photo_id is None:
        return True
    if photos is None or not photos.delete(row.photo_id):
        return False
    row.photo_id = None
    session.commit()
    return True


def mine(session: Session, photos: PhotoStore | None, employee_id: int) -> dict[str, Any]:
    row = session.scalar(
        select(FacePhoto)
        .where(FacePhoto.employee_id == employee_id)
        .order_by(FacePhoto.id.desc())
        .limit(1)
    )
    if row is None or row.status == RequestStatus.CANCELLED:
        return {"status": None, "photo_url": None, "admin_note": None}
    return {
        "status": row.status,
        "photo_url": profile_photos.link(photos, row.photo_id) if row.status in LIVE else None,
        "admin_note": row.admin_note,
    }


def send(
    session: Session, photos: PhotoStore, user: User, photo: bytes, consent_version: int
) -> None:
    if consent_version != CONSENT_VERSION:
        raise AppError(
            "CONSENT_REQUIRED",
            "The notice has changed. Update or reopen the app, then read and accept it.",
            422,
        )
    profile_photos.check(photo)
    # Refuse before uploading anything.
    _ensure_may_send(user, _live(session, user.id))
    user_id = user.id
    # Gives the connection back: the upload is slow and the pool is small.
    session.commit()

    new_id = photos.upload(photo, FACE_FOLDER)
    try:
        current = _lock_user(session, user_id)
        old = _live(session, user_id)
        _ensure_may_send(current, old)
        if old is not None:
            old.status = RequestStatus.CANCELLED
            session.flush()  # only one may be live at a time
        session.add(
            FacePhoto(
                employee_id=user_id,
                photo_id=new_id,
                consent_version=consent_version,
                consented_at=clock.now(),
            )
        )
        if old is None:
            notifications.notify_admins(
                session,
                "face_photo",
                f"{current.full_name} sent a face photo for you to approve.",
                {"employee_id": user_id},
            )
        session.commit()
    except Exception:
        session.rollback()
        photos.delete(new_id)
        raise
    delete_stored(session, photos, old)


def admin_list(session: Session, photos: PhotoStore | None, show: Show) -> list[dict[str, Any]]:
    """Photos waiting or in use, or the active employees who have neither."""
    query = (
        select(User, EmployeeProfile.employee_code, FacePhoto)
        .join(EmployeeProfile, EmployeeProfile.user_id == User.id)
        .outerjoin(
            FacePhoto, (FacePhoto.employee_id == User.id) & FacePhoto.status.in_(LIVE)
        )
    )
    if show == "missing":
        query = query.where(FacePhoto.id.is_(None), User.status == AccountStatus.ACTIVE).order_by(
            User.full_name, User.id
        )
    else:
        query = query.where(FacePhoto.status == RequestStatus(show)).order_by(FacePhoto.id)
    return [
        {
            "id": row.id if row else None,
            "employee_id": user.id,
            "employee_name": user.full_name,
            "employee_code": code,
            "photo_url": profile_photos.link(photos, row.photo_id) if row else None,
            "sent_at": row.created_at if row else None,
            "decided_at": row.decided_at if row else None,
        }
        for user, code, row in session.execute(query)
    ]


def _decide(
    session: Session,
    *,
    actor_id: int,
    face_id: int,
    from_statuses: tuple[RequestStatus, ...],
    to: RequestStatus,
    reason: str | None,
    message: str,
) -> FacePhoto:
    employee_id = session.scalar(select(FacePhoto.employee_id).where(FacePhoto.id == face_id))
    if employee_id is None:
        raise AppError("NOT_FOUND", "That face photo does not exist.", 404)
    _lock_user(session, employee_id)
    row = session.get_one(FacePhoto, face_id, populate_existing=True)
    if row.status not in from_statuses:
        raise AppError(
            "REQUEST_NOT_PENDING",
            "That photo was already decided or replaced. Reload to see the latest.",
            409,
        )
    before = row.status
    row.status = to
    row.decided_by = actor_id
    row.decided_at = clock.now()
    row.admin_note = reason
    audit.record(
        session,
        actor_id=actor_id,
        action=f"face_photo_{to}",
        entity="employee",
        entity_id=employee_id,
        before={"face_photo": before},
        after={"face_photo": to},
        reason=reason,
    )
    notifications.notify_user(session, employee_id, "face_photo", message, {})
    session.commit()
    return row


def approve(session: Session, *, actor_id: int, face_id: int) -> None:
    _decide(
        session,
        actor_id=actor_id,
        face_id=face_id,
        from_statuses=(RequestStatus.PENDING,),
        to=RequestStatus.APPROVED,
        reason=None,
        message="Your face photo was approved.",
    )


def reject(
    session: Session, photos: PhotoStore | None, *, actor_id: int, face_id: int, reason: str
) -> None:
    """Ask for a new photo, whether this one was waiting or in use."""
    row = _decide(
        session,
        actor_id=actor_id,
        face_id=face_id,
        from_statuses=LIVE,
        to=RequestStatus.REJECTED,
        reason=reason,
        message=f"Please take a new face photo from your Profile. Reason: {reason}",
    )
    delete_stored(session, photos, row)


def end(session: Session, employee_id: int) -> FacePhoto | None:
    """Stop using a leaver's photo, in the caller's transaction. Delete it after the commit."""
    row = _live(session, employee_id)
    if row is not None:
        row.status = RequestStatus.CANCELLED
    return row


def purge(session: Session, photos: PhotoStore | None) -> tuple[int, int]:
    """Try again the photos that could not be deleted. Returns how many went and how many did not."""
    rows = session.scalars(
        select(FacePhoto)
        .where(FacePhoto.status.in_(ENDED), FacePhoto.photo_id.is_not(None))
        .order_by(FacePhoto.id)
        .limit(PER_RUN)
    ).all()
    results = [delete_stored(session, photos, row) for row in rows]
    return results.count(True), results.count(False)
