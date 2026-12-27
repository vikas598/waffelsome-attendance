"""Requests to fill in a forgotten check-in or checkout. Nothing changes until approval.

Times are asked for as clock times in the company's time zone, so a phone set to another
zone cannot shift them. The server turns them into moments within the attendance day.
"""

from datetime import UTC, date, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import (
    AppSettings,
    AttendanceCorrection,
    AttendanceSession,
    EmployeeProfile,
    Outlet,
    ShiftPolicy,
    User,
)
from app.models.enums import CorrectionType, RequestStatus, SessionSource, SessionStatus
from app.services import attendance, audit, clock, leave, month_lock, notifications, sync
from app.services.employees import lock_employee
from app.services.placement import outlet_for


def _moment(settings: AppSettings, day: date, at: time) -> datetime:
    """The moment a clock time means within an attendance day, which starts in the morning."""
    on = day if at.hour >= settings.day_start_hour else day + timedelta(days=1)
    local = datetime.combine(on, at.replace(second=0, microsecond=0), ZoneInfo(settings.timezone))
    return local.astimezone(UTC)


def _moment_after(settings: AppSettings, start: datetime, at: time) -> datetime:
    """The first time the clock shows `at` after `start`, so within 24 hours of it."""
    zone = ZoneInfo(settings.timezone)
    local = start.astimezone(zone)
    end = datetime.combine(local.date(), at.replace(second=0, microsecond=0), zone)
    if end <= local:
        end += timedelta(days=1)
    return end.astimezone(UTC)


def _check_day(session: Session, employee_id: int, day: date) -> None:
    today = clock.today(session)
    earliest = max(
        today - timedelta(days=leave.BACKDATE_DAYS),
        session.get_one(EmployeeProfile, employee_id).joining_date,
    )
    if not earliest <= day <= today:
        raise AppError(
            "INVALID_DATE", f"Choose a day from {earliest:%d %b %Y} to today.", 422
        )


def _session_on(session: Session, employee_id: int, day: date) -> AttendanceSession | None:
    return session.scalar(
        select(AttendanceSession)
        .where(
            AttendanceSession.employee_id == employee_id,
            AttendanceSession.attendance_date == day,
        )
        .with_for_update()
    )


def _placement(session: Session, employee_id: int, day: date) -> tuple[Outlet, ShiftPolicy]:
    outlet = outlet_for(session, employee_id, day)
    if outlet is None:
        raise AppError("NO_OUTLET_TODAY", f"There is no outlet on {day:%d %b %Y}.", 409)
    shift = attendance.shift_for(session, employee_id, day, outlet)
    if shift is None:
        raise AppError("NO_SHIFT_POLICY", "No shift is set for that day.", 409)
    return outlet, shift


def _not_in_future(moment: datetime) -> None:
    if moment > clock.now():
        raise AppError("INVALID_DATE", "That time has not happened yet.", 422)


def submit(
    session: Session,
    *,
    employee_id: int,
    kind: CorrectionType,
    day: date,
    check_in: time | None,
    check_out: time | None,
    reason: str,
) -> AttendanceCorrection:
    user = session.scalar(select(User).where(User.id == employee_id).with_for_update())
    _check_day(session, employee_id, day)
    month_lock.ensure_open(session, [day])
    settings = session.get_one(AppSettings, 1)
    record = _session_on(session, employee_id, day)
    session_id = in_at = out_at = None

    if kind == CorrectionType.MISSED_CHECKIN:
        if record is not None:
            raise AppError(
                "ALREADY_CHECKED_IN",
                "You already have a check-in for that day. Ask for the missed checkout instead.",
                409,
            )
        if check_in is None:
            raise AppError("INVALID_DATE", "Enter the time you arrived.", 422)
        if check_out is None and day < clock.today(session):
            raise AppError("INVALID_DATE", "Enter the time you left too.", 422)
        _placement(session, employee_id, day)
        in_at = _moment(settings, day, check_in)
        _not_in_future(in_at)
        if check_out is not None:
            out_at = _moment_after(settings, in_at, check_out)
            _not_in_future(out_at)
    else:
        if record is None:
            raise AppError(
                "NO_OPEN_SESSION",
                "There is no check-in for that day. Ask for the missed check-in instead.",
                409,
            )
        if record.check_out_at is not None:
            raise AppError("NO_OPEN_SESSION", "That day already has a checkout.", 409)
        if check_out is None:
            raise AppError("INVALID_DATE", "Enter the time you left.", 422)
        session_id = record.id
        out_at = _moment_after(settings, record.check_in_at, check_out)
        _not_in_future(out_at)

    request = AttendanceCorrection(
        employee_id=employee_id,
        attendance_date=day,
        type=kind,
        session_id=session_id,
        requested_in_at=in_at,
        requested_out_at=out_at,
        reason=reason,
    )
    session.add(request)
    try:
        session.flush()
    except IntegrityError:
        session.rollback()
        raise AppError(
            "REQUEST_ALREADY_PENDING", "You already have a request waiting for that day.", 409
        ) from None
    notifications.notify_admins(
        session,
        "correction_requested",
        f"{user.full_name} reported a missed {_word(kind)} on {day:%d %b %Y}. Reason: {reason}",
        {"correction_id": request.id, "employee_id": employee_id},
    )
    session.commit()
    session.refresh(request)
    return request


def _word(kind: CorrectionType) -> str:
    return "check-in" if kind == CorrectionType.MISSED_CHECKIN else "checkout"


def view(request: AttendanceCorrection) -> dict[str, Any]:
    return {
        "id": request.id,
        "type": request.type,
        "attendance_date": request.attendance_date,
        "check_in_at": request.requested_in_at,
        "check_out_at": request.requested_out_at,
        "reason": request.reason,
        "status": request.status,
        "admin_note": request.admin_note,
        "created_at": request.created_at,
    }


def mine(session: Session, employee_id: int) -> list[dict[str, Any]]:
    requests = session.scalars(
        select(AttendanceCorrection)
        .where(AttendanceCorrection.employee_id == employee_id)
        .order_by(AttendanceCorrection.created_at.desc(), AttendanceCorrection.id.desc())
        .limit(50)
    )
    return [view(request) for request in requests]


def admin_view(session: Session, request: AttendanceCorrection) -> dict[str, Any]:
    name, code = session.execute(
        select(User.full_name, EmployeeProfile.employee_code)
        .join(EmployeeProfile, EmployeeProfile.user_id == User.id)
        .where(User.id == request.employee_id)
    ).one()
    record = session.scalar(
        select(AttendanceSession).where(
            AttendanceSession.employee_id == request.employee_id,
            AttendanceSession.attendance_date == request.attendance_date,
        )
    )
    return {
        **view(request),
        "employee_id": request.employee_id,
        "employee_name": name,
        "employee_code": code,
        "timezone": session.get_one(AppSettings, 1).timezone,
        # What the app recorded, to compare with what is asked for.
        "recorded_check_in_at": record.check_in_at if record else None,
        "recorded_check_out_at": record.check_out_at if record else None,
    }


def admin_list(
    session: Session, status: RequestStatus | None, employee_id: int | None = None
) -> list[dict[str, Any]]:
    """Pending requests oldest first; decided ones, or one person's history, newest first."""
    order = (
        AttendanceCorrection.created_at
        if status == RequestStatus.PENDING
        else AttendanceCorrection.created_at.desc()
    )
    conditions = []
    if status is not None:
        conditions.append(AttendanceCorrection.status == status)
    if employee_id is not None:
        conditions.append(AttendanceCorrection.employee_id == employee_id)
    requests = session.scalars(
        select(AttendanceCorrection)
        .where(*conditions)
        .order_by(order, AttendanceCorrection.id)
        .limit(100)
    )
    return [admin_view(session, request) for request in requests]


def _locked(session: Session, request_id: int) -> tuple[AttendanceCorrection, User]:
    """A pending request read again after locking its employee."""
    request = session.get(AttendanceCorrection, request_id)
    if request is None:
        raise AppError("NOT_FOUND", "That request does not exist.", 404)
    user = lock_employee(session, request.employee_id)
    session.refresh(request)
    if request.status != RequestStatus.PENDING:
        raise AppError("REQUEST_NOT_PENDING", "That request has already been decided.", 409)
    return request, user


def _add_session(
    session: Session, request: AttendanceCorrection, user: User, actor_id: int
) -> AttendanceSession:
    """The attendance a missed check-in creates: no photo or location."""
    day = request.attendance_date
    if _session_on(session, user.id, day) is not None:
        raise AppError(
            "ALREADY_CHECKED_IN", "That day now has a check-in. Reject this request.", 409
        )
    outlet, shift = _placement(session, user.id, day)
    cutoff = timedelta(hours=session.get_one(AppSettings, 1).checkout_cutoff_hours)

    if request.requested_out_at is not None:
        status = SessionStatus.COMPLETED
    elif request.requested_in_at <= clock.now() - cutoff:
        status = SessionStatus.INCOMPLETE
    else:
        status = SessionStatus.OPEN
        already_open = session.scalar(
            select(AttendanceSession.id).where(
                AttendanceSession.employee_id == user.id,
                AttendanceSession.status == SessionStatus.OPEN,
            )
        )
        if already_open is not None:
            raise AppError(
                "ALREADY_CHECKED_IN",
                "They are checked in now. Approve this after they check out.",
                409,
            )

    record = AttendanceSession(
        employee_id=user.id,
        outlet_id=outlet.id,
        attendance_date=day,
        status=status,
        source=SessionSource.CORRECTION,
        check_in_at=request.requested_in_at,
        check_out_at=request.requested_out_at,
        required_minutes=shift.required_minutes,
        red_below_pct=shift.red_below_pct,
    )
    session.add(record)
    session.flush()
    leave.return_day(session, user, day, actor_id=actor_id)
    return record


def _times(record: AttendanceSession) -> dict[str, Any]:
    return {
        "status": record.status,
        "check_in_at": record.check_in_at,
        "check_out_at": record.check_out_at,
    }


def approve(
    session: Session, *, actor_id: int, request_id: int, note: str | None
) -> AttendanceCorrection:
    request, user = _locked(session, request_id)
    month_lock.ensure_open(session, [request.attendance_date])
    attendance.close_stale_sessions(session, user.id, clock.now())
    before = None

    if request.type == CorrectionType.MISSED_CHECKIN:
        record = _add_session(session, request, user, actor_id)
        request.session_id = record.id
    else:
        record = _session_on(session, user.id, request.attendance_date)
        if record is None or record.check_out_at is not None:
            raise AppError(
                "NO_OPEN_SESSION", "That day already has a checkout. Reject this request.", 409
            )
        before = _times(record)
        record.check_out_at = request.requested_out_at
        record.status = SessionStatus.COMPLETED

    # The request and the audit entry keep what was there before.
    _decide(
        session, request, RequestStatus.APPROVED, actor_id, note, before=before, after=_times(record)
    )
    sync.enqueue(session, sync.ATTENDANCE_TAB, record.id)
    session.commit()
    return request


def reject(
    session: Session, *, actor_id: int, request_id: int, note: str | None
) -> AttendanceCorrection:
    request, _ = _locked(session, request_id)
    _decide(session, request, RequestStatus.REJECTED, actor_id, note, before=None, after=None)
    session.commit()
    return request


def _decide(
    session: Session,
    request: AttendanceCorrection,
    status: RequestStatus,
    actor_id: int,
    note: str | None,
    *,
    before: dict[str, Any] | None,
    after: dict[str, Any] | None,
) -> None:
    """Record the decision, its audit entry and the employee's alert. The caller commits."""
    request.status = status
    request.decided_by = actor_id
    request.decided_at = clock.now()
    request.admin_note = note
    outcome = status.value
    audit.record(
        session,
        actor_id=actor_id,
        action=f"correction_{outcome}",
        entity="attendance_correction",
        entity_id=request.id,
        before=before,
        after=after,
        reason=note,
    )
    text = (
        f"Your missed {_word(request.type)} for {request.attendance_date:%d %b %Y} "
        f"was {outcome}."
    )
    notifications.notify_user(
        session,
        request.employee_id,
        f"correction_{outcome}",
        f"{text} Note: {note}" if note else text,
        {"correction_id": request.id},
    )
