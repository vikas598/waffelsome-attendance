"""Registration, login with its attempt limit, and password changes."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import case, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.security import hash_password, verify_password
from app.models import EmployeeProfile, User
from app.models.enums import AccountStatus, UserRole
from app.services.notifications import notify_admins

MAX_FAILED_LOGINS = 5
# For everyone together, since anyone can register. All staff could still join on one day.
MAX_REGISTRATIONS_PER_HOUR = 40
LOCK_DURATION = timedelta(minutes=15)

# A phone number can belong to only one account in these states.
LIVE_STATUSES = (AccountStatus.PENDING, AccountStatus.ACTIVE, AccountStatus.SUSPENDED)


def phone_in_use() -> AppError:
    return AppError("PHONE_IN_USE", "An account already uses this phone number.", 409)


def ensure_phone_free(session: Session, phone: str, *, except_user_id: int | None = None) -> None:
    query = select(User.id).where(User.phone == phone, User.status.in_(LIVE_STATUSES))
    if except_user_id is not None:
        query = query.where(User.id != except_user_id)
    if session.scalar(query) is not None:
        raise phone_in_use()


def add_user(session: Session, user: User) -> User:
    """Insert an account, turning a lost race for the phone number into PHONE_IN_USE."""
    ensure_phone_free(session, user.phone)
    session.add(user)
    try:
        session.flush()
    except IntegrityError:
        session.rollback()
        raise phone_in_use() from None
    return user


def _ensure_not_flooded(session: Session) -> None:
    recent = session.scalar(
        select(func.count())
        .select_from(User)
        .where(
            User.role == UserRole.EMPLOYEE,
            User.created_at > datetime.now(UTC) - timedelta(hours=1),
        )
    )
    if recent >= MAX_REGISTRATIONS_PER_HOUR:
        raise AppError(
            "TOO_MANY_REGISTRATIONS",
            "Too many people are registering right now. Try again in an hour.",
            429,
        )


def register(session: Session, *, full_name: str, phone: str, password: str) -> User:
    _ensure_not_flooded(session)
    user = add_user(
        session,
        User(full_name=full_name, phone=phone, password_hash=hash_password(password)),
    )
    notify_admins(
        session,
        "registration_pending",
        f"{full_name} is waiting for approval.",
        {"user_id": user.id},
    )
    session.commit()
    return user


def _locked(locked_until: datetime, now: datetime) -> AppError:
    return AppError(
        "ACCOUNT_LOCKED",
        "Too many wrong passwords. Try again in 15 minutes.",
        429,
        retry_after_seconds=max(1, int((locked_until - now).total_seconds())),
    )


def login(session: Session, *, phone: str, password: str) -> User:
    # Old rejected or deactivated rows may share the number, so prefer the live one.
    user = session.scalar(
        select(User)
        .where(User.phone == phone)
        .order_by(case((User.status.in_(LIVE_STATUSES), 0), else_=1), User.id.desc())
        .limit(1)
        .with_for_update()
    )
    now = datetime.now(UTC)
    if user is not None and user.locked_until is not None and user.locked_until > now:
        raise _locked(user.locked_until, now)

    if not verify_password(user.password_hash if user else None, password):
        if user is not None:
            user.failed_login_count += 1
            locked = user.failed_login_count >= MAX_FAILED_LOGINS
            if locked:
                user.locked_until = now + LOCK_DURATION
                user.failed_login_count = 0  # a fresh five attempts once the lock ends
            session.commit()
            if locked:
                raise _locked(user.locked_until, now)
        raise AppError("INVALID_CREDENTIALS", "Wrong phone number or password.", 401)

    user.failed_login_count = 0
    user.locked_until = None
    session.commit()
    return user


def sign_out(session: Session, user: User) -> None:
    """Ends every session of the account, so a copied token is worth nothing."""
    user.token_version += 1
    session.commit()


def change_password(session: Session, user: User, *, current: str, new: str) -> None:
    if not verify_password(user.password_hash, current):
        raise AppError("INVALID_CREDENTIALS", "The current password is wrong.", 422)
    if new == current:
        raise AppError("INVALID_CREDENTIALS", "Choose a password you have not just used.", 422)
    user.password_hash = hash_password(new)
    user.must_change_password = False
    user.token_version += 1  # logs out every other device
    user.updated_at = datetime.now(UTC)
    session.commit()


def employee_code_of(session: Session, user_id: int) -> str | None:
    return session.scalar(
        select(EmployeeProfile.employee_code).where(EmployeeProfile.user_id == user_id)
    )
