"""Leave requests. `leave_days` holds one row for each approved day.

The paid days are the earliest approved dates of each calendar month, and are worked out again
after every change.
"""

from collections import Counter
from datetime import date, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import (
    AppSettings,
    AttendanceSession,
    EmployeeProfile,
    LeaveDay,
    LeaveRequest,
    User,
)
from app.models.enums import RequestStatus
from app.services import audit, clock, notifications, sync
from app.services.employees import lock_employee

# How far back leave and missed entries may be requested (docs/DECISIONS.md).
BACKDATE_DAYS = 7
MAX_REQUEST_DAYS = 31


def days_between(start: date, end: date) -> list[date]:
    return [start + timedelta(days=n) for n in range((end - start).days + 1)]


def _month(day: date) -> date:
    return day.replace(day=1)


def _allowance(session: Session) -> int:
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
    allowance = _allowance(session)
    for month in sorted({_month(day) for day in days}):
        for index, leave_day in enumerate(_approved_in_month(session, employee_id, month)):
            leave_day.is_paid = index < allowance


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
    return days


def split(session: Session, employee_id: int, days: list[date]) -> list[dict[str, Any]]:
    """Month by month, how many of these new days would be paid and how many would not.

    The unpaid figure is the number of extra unpaid days the request adds to the month.
    """
    allowance = _allowance(session)
    months = []
    for month, requested in sorted(Counter(_month(day) for day in days).items()):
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
    allowance = _allowance(session)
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
