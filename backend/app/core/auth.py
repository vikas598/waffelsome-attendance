"""Who is calling, and what they may use. Account status is read on every request."""

from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.database import get_session
from app.core.errors import AppError
from app.core.security import read_token
from app.models import User
from app.models.enums import AccountStatus, UserRole

SessionDep = Annotated[Session, Depends(get_session)]

_bearer = HTTPBearer(auto_error=False)


def not_authenticated() -> AppError:
    return AppError("NOT_AUTHENTICATED", "Please log in again.", 401)


def user_from_token(session: Session, token: str, kind: str) -> User:
    claims = read_token(token, kind)
    if claims is None:
        raise not_authenticated()
    user_id, token_version = claims
    user = session.get(User, user_id)
    if user is None or user.token_version != token_version:
        raise not_authenticated()
    return user


def current_user(
    session: SessionDep,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> User:
    """Any logged-in account, whatever its status."""
    if credentials is None:
        raise not_authenticated()
    return user_from_token(session, credentials.credentials, "access")


CurrentUser = Annotated[User, Depends(current_user)]


def _require(user: User, role: UserRole) -> User:
    if user.must_change_password:
        raise AppError("PASSWORD_CHANGE_REQUIRED", "Change your password to continue.", 403)
    if user.role != role:
        raise AppError("FORBIDDEN", "You do not have access to this.", 403)
    if user.status != AccountStatus.ACTIVE:
        raise AppError("ACCOUNT_NOT_ACTIVE", "Your account is not active.", 403)
    return user


def require_admin(user: CurrentUser) -> User:
    return _require(user, UserRole.ADMIN)


def require_employee(user: CurrentUser) -> User:
    return _require(user, UserRole.EMPLOYEE)


AdminUser = Annotated[User, Depends(require_admin)]
ActiveEmployee = Annotated[User, Depends(require_employee)]
