from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.auth import CurrentUser, SessionDep
from app.core.errors import AppError
from app.models import User
from app.schemas.notifications import AlertOut
from app.services import notifications

router = APIRouter(prefix="/notifications", tags=["alerts"])


def signed_in(user: CurrentUser) -> User:
    """Either role, whatever the account status, once any temporary password is replaced."""
    if user.must_change_password:
        raise AppError("PASSWORD_CHANGE_REQUIRED", "Change your password to continue.", 403)
    return user


Recipient = Annotated[User, Depends(signed_in)]


@router.get("")
def list_alerts(user: Recipient, session: SessionDep) -> list[AlertOut]:
    return notifications.inbox(session, user.id)


@router.post("/{alert_id}/read")
def read_alert(alert_id: int, user: Recipient, session: SessionDep) -> AlertOut:
    return notifications.mark_read(session, user.id, alert_id)
