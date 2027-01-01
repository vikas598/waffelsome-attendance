"""Employee accounts: approval, status, password reset and details."""

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import Integer, cast, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.security import hash_password
from app.models import (
    AppSettings,
    AttendanceSession,
    EmployeeProfile,
    EmployeeShiftPolicy,
    Outlet,
    OutletAssignment,
    Salary,
    ShiftPolicy,
    User,
)
from app.models.enums import AccountStatus, UserRole
from app.services import (
    audit,
    clock,
    face_photos,
    month_lock,
    notifications,
    outlets,
    placement,
    profile_photos,
    shift_policies,
    sync,
)
from app.services.auth import ensure_phone_free, phone_in_use
from app.services.photos import PhotoStore

CODE_PREFIX = "WF"

# action: (statuses it may start from, resulting status, audit action)
STATUS_CHANGES = {
    "suspend": ((AccountStatus.ACTIVE,), AccountStatus.SUSPENDED, "employee_suspended"),
    "reactivate": (
        (AccountStatus.SUSPENDED, AccountStatus.DEACTIVATED),
        AccountStatus.ACTIVE,
        "employee_reactivated",
    ),
    "deactivate": (
        (AccountStatus.ACTIVE, AccountStatus.SUSPENDED),
        AccountStatus.DEACTIVATED,
        "employee_deactivated",
    ),
}


def wrong_status(message: str) -> AppError:
    return AppError("INVALID_STATUS_CHANGE", message, 409)


def lock_employee(session: Session, user_id: int) -> User:
    """The employee's account, locked so two admins cannot change it at once."""
    user = session.scalar(
        select(User)
        .where(User.id == user_id, User.role == UserRole.EMPLOYEE)
        .with_for_update()
    )
    if user is None:
        raise AppError("NOT_FOUND", "That employee does not exist.", 404)
    return user


def _item(
    user: User,
    profile: EmployeeProfile | None,
    home: tuple[int, str] | None,
    photos: PhotoStore | None,
) -> dict[str, Any]:
    return {
        "id": user.id,
        "full_name": user.full_name,
        "phone": user.phone,
        "status": user.status,
        "employee_code": profile.employee_code if profile else None,
        "joining_date": profile.joining_date if profile else None,
        "outlet_id": home[0] if home else None,
        "outlet_name": home[1] if home else None,
        "photo_url": profile_photos.link(photos, user.photo_id),
    }


def list_all(
    session: Session,
    *,
    status: AccountStatus | None = None,
    outlet_id: int | None = None,
    photos: PhotoStore | None = None,
) -> list[dict[str, Any]]:
    query = (
        select(User, EmployeeProfile)
        .outerjoin(EmployeeProfile, EmployeeProfile.user_id == User.id)
        .where(User.role == UserRole.EMPLOYEE)
        .order_by(func.lower(User.full_name), User.id)
    )
    if status is not None:
        query = query.where(User.status == status)
    homes = placement.home_outlets(session, clock.today(session))
    items = [
        _item(user, profile, homes.get(user.id), photos)
        for user, profile in session.execute(query)
    ]
    if outlet_id is not None:
        items = [item for item in items if item["outlet_id"] == outlet_id]
    return items


def detail(session: Session, user_id: int, photos: PhotoStore | None) -> dict[str, Any]:
    user = session.get(User, user_id)
    if user is None or user.role != UserRole.EMPLOYEE:
        raise AppError("NOT_FOUND", "That employee does not exist.", 404)
    profile = session.get(EmployeeProfile, user_id)
    today = clock.today(session)

    assignments = session.execute(
        select(OutletAssignment, Outlet.name)
        .join(Outlet, Outlet.id == OutletAssignment.outlet_id)
        .where(OutletAssignment.employee_id == user_id)
        .order_by(OutletAssignment.start_date.desc(), OutletAssignment.id.desc())
    )
    overrides = session.execute(
        select(EmployeeShiftPolicy, ShiftPolicy.name)
        .join(ShiftPolicy, ShiftPolicy.id == EmployeeShiftPolicy.shift_policy_id)
        .where(EmployeeShiftPolicy.employee_id == user_id)
        .order_by(EmployeeShiftPolicy.start_date.desc())
    )
    salaries = session.scalars(
        select(Salary).where(Salary.employee_id == user_id).order_by(Salary.effective_from.desc())
    )
    return {
        **_item(user, profile, placement.home_outlets(session, today).get(user_id), photos),
        "any_outlet": profile.any_outlet if profile else False,
        "left_on": profile.left_on if profile else None,
        "today": today,
        "assignments": [
            {
                "id": row.id,
                "outlet_id": row.outlet_id,
                "outlet_name": name,
                "is_temporary": row.is_temporary,
                "start_date": row.start_date,
                "end_date": row.end_date,
            }
            for row, name in assignments
        ],
        "shift_overrides": [
            {
                "shift_policy_id": row.shift_policy_id,
                "name": name,
                "start_date": row.start_date,
                "end_date": row.end_date,
            }
            for row, name in overrides
        ],
        "salaries": [
            {
                "monthly_amount": row.monthly_amount,
                "effective_from": row.effective_from,
                "reason": row.reason,
            }
            for row in salaries
        ],
    }


def _next_employee_code(session: Session) -> str:
    # Hold the single settings row so two approvals cannot take the same number.
    session.execute(select(AppSettings.id).where(AppSettings.id == 1).with_for_update())
    highest = session.scalar(
        select(
            func.max(
                cast(func.substr(EmployeeProfile.employee_code, len(CODE_PREFIX) + 1), Integer)
            )
        )
    )
    return f"{CODE_PREFIX}{(highest or 0) + 1:03d}"


def active_outlet(session: Session, outlet_id: int) -> Outlet:
    outlet = outlets.get(session, outlet_id)
    if not outlet.is_active:
        raise AppError("NO_ACTIVE_OUTLET", "That outlet is not active.", 409)
    return outlet


def approve(
    session: Session,
    *,
    actor_id: int,
    user_id: int,
    outlet_id: int,
    joining_date: date,
    monthly_salary: Decimal,
    shift_policy_id: int | None,
) -> None:
    user = lock_employee(session, user_id)
    if user.status != AccountStatus.PENDING:
        raise wrong_status("Only a pending account can be approved.")
    if session.scalar(select(Outlet.id).where(Outlet.is_active).limit(1)) is None:
        raise AppError("NO_ACTIVE_OUTLET", "Add an outlet before approving employees.", 409)
    outlet = active_outlet(session, outlet_id)

    if shift_policy_id is not None:
        shift_policies.get(session, shift_policy_id)
    elif outlet.shift_policy_id is None and shift_policies.default_policy(session) is None:
        raise AppError("NO_SHIFT_POLICY", "Add a shift policy before approving employees.", 409)

    code = _next_employee_code(session)
    # After the code, which already holds the settings row more strongly than this needs.
    month_lock.ensure_open_from(session, joining_date)
    session.add(
        EmployeeProfile(
            user_id=user.id,
            employee_code=code,
            joining_date=joining_date,
            approved_by=actor_id,
        )
    )
    session.flush()  # the rows below refer to the profile
    session.add(
        OutletAssignment(
            employee_id=user.id,
            outlet_id=outlet.id,
            start_date=joining_date,
            assigned_by=actor_id,
        )
    )
    if shift_policy_id is not None:
        session.add(
            EmployeeShiftPolicy(
                employee_id=user.id,
                shift_policy_id=shift_policy_id,
                start_date=joining_date,
                assigned_by=actor_id,
            )
        )
    session.add(
        Salary(
            employee_id=user.id,
            monthly_amount=monthly_salary,
            effective_from=joining_date,
            reason="Initial salary",
            set_by=actor_id,
        )
    )
    user.status = AccountStatus.ACTIVE
    user.updated_at = datetime.now(UTC)
    audit.record(
        session,
        actor_id=actor_id,
        action="employee_approved",
        entity="employee",
        entity_id=user.id,
        before={"status": AccountStatus.PENDING},
        after={
            "status": AccountStatus.ACTIVE,
            "employee_code": code,
            "outlet_id": outlet.id,
            "joining_date": joining_date,
            "monthly_salary": monthly_salary,
            "shift_policy_id": shift_policy_id,
        },
    )
    sync.enqueue(session, sync.EMPLOYEES_TAB, user.id)
    session.commit()


def reject(session: Session, *, actor_id: int, user_id: int, reason: str) -> None:
    user = lock_employee(session, user_id)
    if user.status != AccountStatus.PENDING:
        raise wrong_status("Only a pending account can be rejected.")
    user.status = AccountStatus.REJECTED
    user.updated_at = datetime.now(UTC)
    audit.record(
        session,
        actor_id=actor_id,
        action="employee_rejected",
        entity="employee",
        entity_id=user.id,
        before={"status": AccountStatus.PENDING},
        after={"status": AccountStatus.REJECTED},
        reason=reason,
    )
    session.commit()


def _last_working_day(session: Session, profile: EmployeeProfile, chosen: date | None) -> date:
    """The last day a leaver is paid for: today unless the admin picks an earlier one."""
    # Someone deactivated before their joining date leaves on it.
    latest = max(clock.today(session), profile.joining_date)
    day = chosen or latest
    if not profile.joining_date <= day <= latest:
        raise AppError(
            "INVALID_DATE",
            f"Choose a day from {profile.joining_date:%d %b %Y} to {latest:%d %b %Y}.",
            422,
        )
    worked = session.scalar(
        select(func.max(AttendanceSession.attendance_date)).where(
            AttendanceSession.employee_id == profile.user_id
        )
    )
    if worked is not None and day < worked:
        raise AppError(
            "INVALID_DATE",
            f"They checked in on {worked:%d %b %Y}, so the last working day cannot be earlier.",
            422,
        )
    month_lock.ensure_open_from(session, day)
    return day


def set_status(
    session: Session,
    *,
    actor_id: int,
    user_id: int,
    action: str,
    reason: str | None,
    last_working_day: date | None = None,
    photos: PhotoStore | None = None,
) -> None:
    user = lock_employee(session, user_id)
    allowed_from, new_status, audit_action = STATUS_CHANGES[action]
    profile = session.get(EmployeeProfile, user_id)
    if profile is None or user.status not in allowed_from:
        raise wrong_status(f"A {user.status} account cannot be changed that way.")
    old_status = user.status

    if action == "reactivate" and old_status == AccountStatus.DEACTIVATED:
        ensure_phone_free(session, user.phone, except_user_id=user.id)
        if profile.left_on is not None:
            # Finalized months after they left were worked out without them.
            month_lock.ensure_open_from(session, profile.left_on + timedelta(days=1))
        profile.left_on = None
    face = None
    if action == "deactivate":
        profile.left_on = _last_working_day(session, profile, last_working_day)
        face = face_photos.end(session, user_id)

    user.status = new_status
    user.updated_at = datetime.now(UTC)
    audit.record(
        session,
        actor_id=actor_id,
        action=audit_action,
        entity="employee",
        entity_id=user.id,
        before={"status": old_status},
        after={"status": new_status, "left_on": profile.left_on},
        reason=reason,
    )
    sync.enqueue(session, sync.EMPLOYEES_TAB, user.id)
    session.commit()
    face_photos.delete_stored(session, photos, face)


def set_any_outlet(session: Session, *, actor_id: int, user_id: int, allowed: bool) -> None:
    """Let an employee check in and out at any active outlet, or only at their own."""
    # The lock makes this and a check-in take turns.
    user = lock_employee(session, user_id)
    profile = session.get(EmployeeProfile, user_id)
    if profile is None or user.status not in (AccountStatus.ACTIVE, AccountStatus.SUSPENDED):
        raise wrong_status(f"A {user.status} account cannot be changed that way.")
    if profile.any_outlet == allowed:
        session.commit()  # gives the lock back
        return
    profile.any_outlet = allowed
    audit.record(
        session,
        actor_id=actor_id,
        action="any_outlet_changed",
        entity="employee",
        entity_id=user.id,
        before={"any_outlet": not allowed},
        after={"any_outlet": allowed},
    )
    notifications.notify_user(
        session,
        user.id,
        "any_outlet_changed",
        "You can now check in and check out at any outlet."
        if allowed
        else "You can now check in only at your assigned outlet.",
        {"any_outlet": allowed},
    )
    session.commit()


def reset_password(
    session: Session, *, actor_id: int, user_id: int, temporary_password: str
) -> None:
    user = lock_employee(session, user_id)
    user.password_hash = hash_password(temporary_password)
    user.must_change_password = True
    user.failed_login_count = 0
    user.locked_until = None
    user.token_version += 1  # logs the employee out everywhere
    user.updated_at = datetime.now(UTC)
    audit.record(
        session,
        actor_id=actor_id,
        action="employee_password_reset",
        entity="employee",
        entity_id=user.id,
    )
    session.commit()


def edit(
    session: Session, *, actor_id: int, user_id: int, full_name: str | None, phone: str | None
) -> None:
    user = lock_employee(session, user_id)
    before = {"full_name": user.full_name, "phone": user.phone}
    if phone is not None and phone != user.phone:
        ensure_phone_free(session, phone, except_user_id=user.id)
        user.phone = phone
    if full_name is not None:
        user.full_name = full_name
    user.updated_at = datetime.now(UTC)
    try:
        session.flush()
    except IntegrityError:
        session.rollback()
        raise phone_in_use() from None
    audit.record(
        session,
        actor_id=actor_id,
        action="employee_updated",
        entity="employee",
        entity_id=user.id,
        before=before,
        after={"full_name": user.full_name, "phone": user.phone},
    )
    if session.get(EmployeeProfile, user_id) is not None:
        sync.enqueue(session, sync.EMPLOYEES_TAB, user.id)
    session.commit()
