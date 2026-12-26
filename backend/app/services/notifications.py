from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Notification, User
from app.models.enums import AccountStatus, UserRole


def notify_admins(session: Session, kind: str, message: str, data: dict[str, Any]) -> None:
    """Add one alert per active admin to the caller's transaction."""
    admin_ids = session.scalars(
        select(User.id).where(User.role == UserRole.ADMIN, User.status == AccountStatus.ACTIVE)
    )
    session.add_all(
        Notification(recipient_id=admin_id, type=kind, message=message, data=data)
        for admin_id in admin_ids
    )
