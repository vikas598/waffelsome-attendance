"""Each account's photo. Private, like check-in photos, and changed only by its owner."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import User
from app.models.enums import AccountStatus
from app.services.photos import JPEG_START, MAX_PHOTO_BYTES, PROFILE_FOLDER, PhotoStore

LINK_LIFETIME = timedelta(hours=1)


def check(photo: bytes) -> None:
    if not photo.startswith(JPEG_START) or len(photo) > MAX_PHOTO_BYTES:
        raise AppError("INVALID_PHOTO", "Choose another photo. It must be under 5 MB.", 422)


def link(photos: PhotoStore | None, photo_id: str | None) -> str | None:
    """A link that works for an hour, or nothing if there is no photo to show."""
    if photos is None or photo_id is None:
        return None
    return photos.link(photo_id, datetime.now(UTC) + LINK_LIFETIME)


def replace(session: Session, photos: PhotoStore, user: User, photo: bytes) -> User:
    # Anyone can register, so an account adds nothing to storage until it is approved.
    if user.status != AccountStatus.ACTIVE:
        raise AppError("ACCOUNT_NOT_ACTIVE", "Your account is not active.", 403)
    check(photo)
    user_id = user.id
    # Gives the connection back: the upload is slow and the pool is small.
    session.commit()

    new_id = photos.upload(photo, PROFILE_FOLDER)
    try:
        # Locked and read again, so two uploads at once cannot leave a photo behind.
        current = session.scalar(
            select(User)
            .where(User.id == user_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        old_id = current.photo_id
        current.photo_id = new_id
        current.updated_at = datetime.now(UTC)
        session.commit()
    except Exception:
        session.rollback()
        photos.delete(new_id)
        raise
    if old_id is not None:
        photos.delete(old_id)
    return current
