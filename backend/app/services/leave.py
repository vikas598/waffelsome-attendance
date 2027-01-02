"""Leave requests. `leave_days` holds one row for each approved day.

The paid days are the earliest approved dates of each calendar month, and are worked out again
after every change.
"""

from collections import Counter, defaultdict
from datetime import date, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import (
    AppSettings,
    AuditLog,
    AttendanceSession,
    EmployeeProfile,
    LeaveDay,
    LeaveRequest,
    Outlet,
    User,
)
from app.models.enums import AccountStatus, RequestStatus
from app.services import audit, clock, month_lock, notifications, sync
from app.services.employees import lock_employee
from app.services.placement import outlet_for

# How far back leave and missed entries may be requested (docs/DECISIONS.md).
# Marks the audit entry of a new paid leave limit with the month it starts.
ALLOWANCE_FROM = "paid_leaves_from"
BACKDATE_DAYS = 7
MAX_REQUEST_DAYS = 31


def days_between(start: date, end: date) -> list[date]:
    return [start + timedelta(days=n) for n in range((end - start).days + 1)]


def _month(day: date) -> date:
    return day.replace(day=1)


def _allowance(session: Session, month: date) -> int:
    """The paid days of a month. A new limit starts with the month it is made in.

    Every change of the limit is in the audit log with that month, so an earlier month is
    worked out with the limit it had then.
    """
    changes = session.execute(
        select(AuditLog.before_data, AuditLog.after_data)
        .where(AuditLog.entity == "app_settings", AuditLog.after_data.has_key(ALLOWANCE_FROM))
        .order_by(AuditLog.id)
    )
    for before, after in changes:
        if month < date.fromisoformat(after[ALLOWANCE_FROM]):
            return before["paid_leaves_per_month"]
    return session.get_one(AppSettings, 1).paid_leaves_per_month


def _approved_in_month(session: Session, employee_id: int, month: date) -> list[LeaveDay]:
    after = (month + timedelta(days=31)).replace(day=1)
    return list(
        session.scalars(
            select(LeaveDay)
            .where(
                LeaveDay.employee_id == employee_id,
                LeaveDay.leave_date >= month,
                LeaveDay.leave_date < after,
            )
            .order_by(LeaveDay.leave_date)
        )
    )


def recalculate(session: Session, employee_id: int, days: list[date]) -> None:
    """Mark the earliest approved days of each month touched as paid. The caller commits."""
    session.flush()
    for month in sorted({_month(day) for day in days}):
        allowance = _allowance(session, month)
        for index, leave_day in enumerate(_approved_in_month(session, employee_id, month)):
            paid = index < allowance
            if leave_day.is_paid != paid:
                leave_day.is_paid = paid
                sync.enqueue(session, sync.LEAVE_TAB, leave_day.leave_request_id)


def recalculate_from(session: Session, month: date) -> None:
    """Split every approved day from this month on again. The caller commits."""
    days = defaultdict(list)
    for employee_id, day in session.execute(
        select(LeaveDay.employee_id, LeaveDay.leave_date).where(LeaveDay.leave_date >= month)
    ):
        days[employee_id].append(day)
    for employee_id, theirs in days.items():
        recalculate(session, employee_id, theirs)


def worked_days(session: Session, employee_id: int, days: list[date]) -> set[date]:
    return set(
        session.scalars(
            select(AttendanceSession.attendance_date).where(
                AttendanceSession.employee_id == employee_id,
                AttendanceSession.attendance_date.in_(days),
            )
        )
    )


def _overlap() -> AppError:
    return AppError("LEAVE_OVERLAP", "You already have a request for some of those dates.", 409)


def _requested_days(session: Session, employee_id: int, start: date, end: date) -> list[date]:
    """The days of a new request, or the reason it cannot be made."""
    if end < start:
        raise AppError("INVALID_DATE", "The end date is before the start date.", 422)
    earliest = max(
        clock.today(session) - timedelta(days=BACKDATE_DAYS),
        session.get_one(EmployeeProfile, employee_id).joining_date,
    )
    if start < earliest:
        raise AppError("INVALID_DATE", f"Choose {earliest:%d %b %Y} or a later date.", 422)
    if (end - start).days >= MAX_REQUEST_DAYS:
        raise AppError(
            "INVALID_DATE", f"One request can cover at most {MAX_REQUEST_DAYS} days.", 422
        )
    days = days_between(start, end)
    worked = worked_days(session, employee_id, days)
    if worked:
        raise AppError(
            "INVALID_DATE", f"You already worked on {min(worked):%d %b %Y}.", 422
        )
    overlapping = session.scalar(
        select(LeaveRequest.id)
        .where(
            LeaveRequest.employee_id == employee_id,
            LeaveRequest.status.in_((RequestStatus.PENDING, RequestStatus.APPROVED)),
            LeaveRequest.start_date <= end,
            LeaveRequest.end_date >= start,
        )
        .limit(1)
    )
    if overlapping is not None:
        raise _overlap()
    month_lock.ensure_open(session, days)
    return days


def split(session: Session, employee_id: int, days: list[date]) -> list[dict[str, Any]]:
    """Month by month, how many of these new days would be paid and how many would not.

    The unpaid figure is the number of extra unpaid days the request adds to the month.
    """
    months = []
    for month, requested in sorted(Counter(_month(day) for day in days).items()):
        allowance = _allowance(session, month)
        approved = len(_approved_in_month(session, employee_id, month))
        unpaid = max(approved + requested - allowance, 0) - max(approved - allowance, 0)
        months.append(
            {
                "month": month,
                "allowance": allowance,
                "already_approved": approved,
                "requested": requested,
                "paid": requested - unpaid,
                "unpaid": unpaid,
            }
        )
    return months


def preview(session: Session, employee_id: int, start: date, end: date) -> dict[str, Any]:
    days = _requested_days(session, employee_id, start, end)
    months = split(session, employee_id, days)
    return {
        "days": len(days),
        "paid": sum(month["paid"] for month in months),
        "unpaid": sum(month["unpaid"] for month in months),
        "months": months,
    }


def view(session: Session, request: LeaveRequest) -> dict[str, Any]:
    """One request as the employee sees it."""
    today = clock.today(session)
    days = session.scalars(
        select(LeaveDay)
        .where(LeaveDay.leave_request_id == request.id)
        .order_by(LeaveDay.leave_date)
    )
    return {
        "id": request.id,
        "start_date": request.start_date,
        "end_date": request.end_date,
        "reason": request.reason,
        "status": request.status,
        "admin_note": request.admin_note,
        "created_at": request.created_at,
        "days": [{"date": day.leave_date, "is_paid": day.is_paid} for day in days],
        "can_cancel": request.status == RequestStatus.PENDING
        or (request.status == RequestStatus.APPROVED and request.start_date > today),
    }


def overview(session: Session, employee_id: int) -> dict[str, Any]:
    """This month's balance and every request, newest first."""
    month = _month(clock.today(session))
    allowance = _allowance(session, month)
    used = len(_approved_in_month(session, employee_id, month))
    requests = session.scalars(
        select(LeaveRequest)
        .where(LeaveRequest.employee_id == employee_id)
        .order_by(LeaveRequest.start_date.desc(), LeaveRequest.id.desc())
    )
    return {
        "balance": {
            "month": month,
            "allowance": allowance,
            "used": used,
            "paid_left": max(allowance - used, 0),
        },
        "requests": [view(session, request) for request in requests],
    }


def _dates_text(start: date, end: date) -> str:
    return f"{start:%d %b %Y}" if start == end else f"{start:%d %b} to {end:%d %b %Y}"


def submit(
    session: Session, *, employee_id: int, start: date, end: date, reason: str | None
) -> LeaveRequest:
    user = session.scalar(select(User).where(User.id == employee_id).with_for_update())
    _requested_days(session, employee_id, start, end)
    request = LeaveRequest(employee_id=employee_id, start_date=start, end_date=end, reason=reason)
    session.add(request)
    try:
        session.flush()
    except IntegrityError:
        session.rollback()
        raise _overlap() from None
    message = f"{user.full_name} asked for leave, {_dates_text(start, end)}."
    notifications.notify_admins(
        session,
        "leave_requested",
        f"{message} Reason: {reason}" if reason else message,
        {"leave_request_id": request.id, "employee_id": employee_id},
    )
    sync.enqueue(session, sync.LEAVE_TAB, request.id)
    session.commit()
    session.refresh(request)
    return request


def get_locked(session: Session, request_id: int) -> tuple[LeaveRequest, User]:
    """A request read again after locking its employee, so two people cannot decide it."""
    request = session.get(LeaveRequest, request_id)
    if request is None:
        raise AppError("NOT_FOUND", "That leave request does not exist.", 404)
    user = lock_employee(session, request.employee_id)
    session.refresh(request)
    return request, user


def cancel(session: Session, *, employee_id: int, request_id: int) -> LeaveRequest:
    request, user = get_locked(session, request_id)
    if request.employee_id != employee_id:
        raise AppError("NOT_FOUND", "That leave request does not exist.", 404)

    if request.status == RequestStatus.APPROVED:
        if request.start_date <= clock.today(session):
            raise AppError("INVALID_DATE", "Leave that has started cannot be cancelled.", 422)
        approved = list(
            session.scalars(select(LeaveDay).where(LeaveDay.leave_request_id == request.id))
        )
        for leave_day in approved:
            session.delete(leave_day)
        recalculate(session, employee_id, [leave_day.leave_date for leave_day in approved])
        audit.record(
            session,
            actor_id=employee_id,
            action="leave_cancelled",
            entity="leave_request",
            entity_id=request.id,
            before={"status": RequestStatus.APPROVED},
            after={"status": RequestStatus.CANCELLED},
        )
        notifications.notify_admins(
            session,
            "leave_cancelled",
            f"{user.full_name} cancelled approved leave, "
            f"{_dates_text(request.start_date, request.end_date)}.",
            {"leave_request_id": request.id, "employee_id": employee_id},
        )
    elif request.status != RequestStatus.PENDING:
        raise AppError("REQUEST_NOT_PENDING", "That request cannot be cancelled.", 409)

    request.status = RequestStatus.CANCELLED
    sync.enqueue(session, sync.LEAVE_TAB, request.id)
    session.commit()
    return request


def _lock_outlets(session: Session, outlet_ids: set[int]) -> None:
    """Hold the outlets while counting, always in the same order."""
    session.execute(
        select(Outlet.id)
        .where(Outlet.id.in_(outlet_ids))
        .order_by(Outlet.id)
        # Makes approvals take turns without holding up check-ins at the outlet.
        .with_for_update(key_share=True)
    )


def _others_on_leave(
    session: Session, employee_id: int, placed: dict[date, Outlet]
) -> dict[date, int]:
    """How many other active employees are on leave at this one's outlet on each day.

    Suspended and deactivated staff do not take a place.
    """
    rows = session.execute(
        select(LeaveDay.leave_date, LeaveDay.outlet_id, func.count())
        .join(User, User.id == LeaveDay.employee_id)
        .where(
            LeaveDay.leave_date.in_(list(placed)),
            LeaveDay.employee_id != employee_id,
            User.status == AccountStatus.ACTIVE,
        )
        .group_by(LeaveDay.leave_date, LeaveDay.outlet_id)
    )
    counts = dict.fromkeys(placed, 0)
    for day, outlet_id, total in rows:
        if placed[day].id == outlet_id:
            counts[day] = total
    return counts


def _limit(session: Session) -> int:
    return session.get_one(AppSettings, 1).max_leaves_per_outlet


def _decided() -> AppError:
    return AppError("REQUEST_NOT_PENDING", "That request has already been decided.", 409)


def approve(
    session: Session,
    *,
    actor_id: int,
    request_id: int,
    override_reason: str | None,
    note: str | None,
) -> LeaveRequest:
    request, user = get_locked(session, request_id)
    if request.status != RequestStatus.PENDING:
        raise _decided()
    if user.status != AccountStatus.ACTIVE:
        raise AppError(
            "INVALID_STATUS_CHANGE", "Only an active employee's leave can be approved.", 409
        )
    requested = days_between(request.start_date, request.end_date)
    # A day they came to work is not leave.
    worked = worked_days(session, user.id, requested)
    days = [day for day in requested if day not in worked]
    if not days:
        raise AppError(
            "INVALID_DATE", "They worked on every day of this request. Reject it instead.", 422
        )
    month_lock.ensure_open(session, days)
    placed = {}
    for day in days:
        outlet = outlet_for(session, user.id, day)
        if outlet is None:
            raise AppError("NO_OUTLET_TODAY", f"They have no outlet on {day:%d %b %Y}.", 409)
        placed[day] = outlet

    _lock_outlets(session, {outlet.id for outlet in placed.values()})
    limit = _limit(session)
    full = [day for day, total in _others_on_leave(session, user.id, placed).items() if total >= limit]
    if full and not override_reason:
        raise AppError(
            "OUTLET_LEAVE_LIMIT",
            f"{limit} people are already on leave at the outlet on some of these days. "
            "Give a reason to approve anyway.",
            409,
            full_dates=[
                {"date": day.isoformat(), "outlet_name": placed[day].name} for day in full
            ],
        )

    session.add_all(
        LeaveDay(
            employee_id=user.id,
            leave_date=day,
            leave_request_id=request.id,
            outlet_id=placed[day].id,
            is_paid=False,
        )
        for day in days
    )
    recalculate(session, user.id, days)
    request.status = RequestStatus.APPROVED
    request.decided_by = actor_id
    request.decided_at = clock.now()
    request.admin_note = note
    # A reason given when nothing was full overrides nothing.
    request.override_reason = override_reason if full else None
    _decision(session, actor_id, request, "approved", reason=request.override_reason)
    return request


def reject(session: Session, *, actor_id: int, request_id: int, note: str | None) -> LeaveRequest:
    request, _ = get_locked(session, request_id)
    if request.status != RequestStatus.PENDING:
        raise _decided()
    request.status = RequestStatus.REJECTED
    request.decided_by = actor_id
    request.decided_at = clock.now()
    request.admin_note = note
    _decision(session, actor_id, request, "rejected", reason=note)
    return request


def _decision(
    session: Session, actor_id: int, request: LeaveRequest, outcome: str, *, reason: str | None
) -> None:
    """The audit entry, alert and sheet row that go with a decision, then commit."""
    audit.record(
        session,
        actor_id=actor_id,
        action=f"leave_{outcome}",
        entity="leave_request",
        entity_id=request.id,
        before={"status": RequestStatus.PENDING},
        after={"status": request.status, "employee_id": request.employee_id},
        reason=reason,
    )
    dates = _dates_text(request.start_date, request.end_date)
    note = f" Note: {request.admin_note}" if request.admin_note else ""
    notifications.notify_user(
        session,
        request.employee_id,
        f"leave_{outcome}",
        f"Your leave, {dates}, was {outcome}.{note}",
        {"leave_request_id": request.id},
    )
    sync.enqueue(session, sync.LEAVE_TAB, request.id)
    session.commit()


def admin_view(session: Session, request: LeaveRequest) -> dict[str, Any]:
    """One request with what an admin needs to decide it."""
    name, code = session.execute(
        select(User.full_name, EmployeeProfile.employee_code)
        .join(EmployeeProfile, EmployeeProfile.user_id == User.id)
        .where(User.id == request.employee_id)
    ).one()
    limit = _limit(session)
    pending = request.status == RequestStatus.PENDING
    paid = unpaid = None

    if pending:
        requested = days_between(request.start_date, request.end_date)
        worked = worked_days(session, request.employee_id, requested)
        months = split(
            session, request.employee_id, [day for day in requested if day not in worked]
        )
        paid = sum(month["paid"] for month in months)
        unpaid = sum(month["unpaid"] for month in months)
        placed = {day: outlet_for(session, request.employee_id, day) for day in requested}
    else:
        worked = set()
        approved = session.execute(
            select(LeaveDay, Outlet)
            .join(Outlet, Outlet.id == LeaveDay.outlet_id)
            .where(LeaveDay.leave_request_id == request.id)
            .order_by(LeaveDay.leave_date)
        ).all()
        placed = {leave_day.leave_date: outlet for leave_day, outlet in approved}
        paid = sum(leave_day.is_paid for leave_day, _ in approved)
        unpaid = len(approved) - paid

    known = {day: outlet for day, outlet in placed.items() if outlet is not None}
    others = _others_on_leave(session, request.employee_id, known)
    return {
        "id": request.id,
        "employee_id": request.employee_id,
        "employee_name": name,
        "employee_code": code,
        "start_date": request.start_date,
        "end_date": request.end_date,
        "reason": request.reason,
        "status": request.status,
        "admin_note": request.admin_note,
        "override_reason": request.override_reason,
        "created_at": request.created_at,
        "paid": paid,
        "unpaid": unpaid,
        "limit": limit,
        "days": [
            {
                "date": day,
                "outlet_name": outlet.name if outlet else None,
                "others_on_leave": others.get(day, 0),
                "full": pending and day not in worked and others.get(day, 0) >= limit,
                "worked": day in worked,
            }
            for day, outlet in placed.items()
        ],
    }


def admin_list(session: Session, status: RequestStatus) -> list[dict[str, Any]]:
    """Pending requests oldest first; decided ones newest first."""
    order = (
        LeaveRequest.created_at
        if status == RequestStatus.PENDING
        else LeaveRequest.created_at.desc()
    )
    requests = session.scalars(
        select(LeaveRequest)
        .where(LeaveRequest.status == status)
        .order_by(order, LeaveRequest.id)
        .limit(100)
    )
    return [admin_view(session, request) for request in requests]


def move_days(session: Session, employee_id: int, from_date: date) -> list[str]:
    """After a transfer or cover, count approved leave where the employee now is.

    Returns a warning for each day that leaves an outlet over its limit. The caller commits.
    """
    session.flush()
    leave_days = session.scalars(
        select(LeaveDay)
        .where(LeaveDay.employee_id == employee_id, LeaveDay.leave_date >= from_date)
        .order_by(LeaveDay.leave_date)
    )
    moves = []
    for leave_day in leave_days:
        outlet = outlet_for(session, employee_id, leave_day.leave_date)
        if outlet is not None and outlet.id != leave_day.outlet_id:
            moves.append((leave_day, outlet))
    if not moves:
        return []

    _lock_outlets(
        session, {outlet.id for _, outlet in moves} | {day.outlet_id for day, _ in moves}
    )
    placed = {}
    for leave_day, outlet in moves:
        leave_day.outlet_id = outlet.id
        placed[leave_day.leave_date] = outlet
        sync.enqueue(session, sync.LEAVE_TAB, leave_day.leave_request_id)
    session.flush()

    if session.get_one(User, employee_id).status != AccountStatus.ACTIVE:
        return []
    limit = _limit(session)
    return [
        f"{placed[day].name} now has {total + 1} people on leave on {day:%d %b %Y}, "
        f"over the limit of {limit}."
        for day, total in _others_on_leave(session, employee_id, placed).items()
        if total >= limit
    ]


def return_day(session: Session, user: User, day: date, *, actor_id: int) -> None:
    """Someone on approved leave worked, so that day is not used up. The caller commits."""
    leave_day = session.get(LeaveDay, (user.id, day))
    if leave_day is None:
        return
    session.delete(leave_day)
    recalculate(session, user.id, [day])
    audit.record(
        session,
        actor_id=actor_id,
        action="leave_day_returned",
        entity="leave_request",
        entity_id=leave_day.leave_request_id,
        before={"employee_id": user.id, "leave_date": day, "is_paid": leave_day.is_paid},
    )
    notifications.notify_admins(
        session,
        "leave_day_returned",
        f"{user.full_name} worked on {day:%d %b %Y}, so that leave day was removed.",
        {
            "leave_request_id": leave_day.leave_request_id,
            "employee_id": user.id,
            "date": day.isoformat(),
        },
    )
    sync.enqueue(session, sync.LEAVE_TAB, leave_day.leave_request_id)
