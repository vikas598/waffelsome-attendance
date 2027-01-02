from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import Notification, User
from app.models.enums import AccountStatus, UserRole
from app.services import clock


def notify_admins(session: Session, kind: str, message: str, data: dict[str, Any]) -> None:
    """Add one alert per active admin to the caller's transaction."""
    admin_ids = session.scalars(
        select(User.id).where(User.role == UserRole.ADMIN, User.status == AccountStatus.ACTIVE)
    )
    session.add_all(
        Notification(recipient_id=admin_id, type=kind, message=message, data=data)
        for admin_id in admin_ids
    )


def notify_user(
    session: Session, recipient_id: int, kind: str, message: str, data: dict[str, Any]
) -> None:
    """Add an alert for one person to the caller's transaction."""
    session.add(Notification(recipient_id=recipient_id, type=kind, message=message, data=data))


def inbox(session: Session, recipient_id: int) -> list[Notification]:
    """One person's latest unread alerts, newest first. Reading one takes it off the list."""
    return list(
        session.scalars(
            select(Notification)
            .where(Notification.recipient_id == recipient_id, Notification.read_at.is_(None))
            .order_by(Notification.created_at.desc(), Notification.id.desc())
            .limit(50)
        )
    )


def mark_read(session: Session, recipient_id: int, alert_id: int) -> Notification:
    alert = session.get(Notification, alert_id)
    if alert is None or alert.recipient_id != recipient_id:
        raise AppError("NOT_FOUND", "That alert does not exist.", 404)
    if alert.read_at is None:
        alert.read_at = clock.now()
        session.commit()
    return alert
