"""Check-in and checkout. Time is always the server's, never the phone's.

A session open past the cutoff is incomplete. That is applied here as well as by the job, so
a late job never blocks anyone.
"""

from datetime import date, datetime, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import (
    AppSettings,
    AttendanceSession,
    AuditLog,
    EmployeeProfile,
    EmployeeShiftPolicy,
    LeaveDay,
    Outlet,
    ShiftPolicy,
    User,
)
from app.models.enums import AccountStatus, FaceCheckMode, FaceResult, SessionStatus
from app.services import audit, clock, face_checks, geo, leave, notifications, shift_policies, sync
from app.services.face_match import FaceMatcher
from app.services.placement import in_force, outlet_for
from app.services.photos import JPEG_START, MAX_PHOTO_BYTES, PhotoStore

# A rougher GPS reading than this proves too little (docs/DECISIONS.md).
# app_settings has no column for it, so it lives here.
MAX_ACCURACY_M = 50
# Refused this often outside the radius in one attendance day, the admins are told.
REFUSALS_BEFORE_ALERT = 3


def shift_for(session: Session, employee_id: int, day: date, outlet: Outlet) -> ShiftPolicy | None:
    """The employee's own shift, then the outlet's, then the default."""
    own_id = session.scalar(
        select(EmployeeShiftPolicy.shift_policy_id).where(
            *in_force(EmployeeShiftPolicy, employee_id, day)
        )
    )
    policy_id = own_id or outlet.shift_policy_id
    if policy_id is not None:
        return session.get_one(ShiftPolicy, policy_id)
    return shift_policies.default_policy(session)


def work_details(session: Session, user_id: int) -> dict[str, Any]:
    """Where and how someone works today, for their own profile page."""
    profile = session.get(EmployeeProfile, user_id)
    today = clock.today(session)
    outlet = outlet_for(session, user_id, today) if profile else None
    shift = shift_for(session, user_id, today, outlet) if outlet else None
    return {
        "outlet_name": outlet.name if outlet else None,
        "shift_name": shift.name if shift else None,
        "joining_date": profile.joining_date if profile else None,
    }


def nearest_outlet(outlets: list[Outlet], latitude: float, longitude: float) -> Outlet:
    """The nearest outlet whose radius holds the point, else simply the nearest."""

    def order(outlet: Outlet) -> tuple[bool, int]:
        distance = round(
            geo.distance_m(latitude, longitude, float(outlet.latitude), float(outlet.longitude))
        )
        return distance > outlet.radius_m, distance

    return min(outlets, key=order)


def _active_outlets(session: Session) -> list[Outlet]:
    return list(session.scalars(select(Outlet).where(Outlet.is_active).order_by(Outlet.id)))


def check_position(outlet: Outlet, latitude: float, longitude: float, accuracy_m: float) -> int:
    """The distance to the outlet in whole metres, or an error saying why it is refused."""
    if accuracy_m > MAX_ACCURACY_M:
        raise AppError(
            "GPS_TOO_INACCURATE",
            f"Your location is only accurate to {round(accuracy_m)} m. "
            f"It must be within {MAX_ACCURACY_M} m. Wait a moment or move near a window, "
            "then try again.",
            422,
            accuracy_m=round(accuracy_m),
            max_accuracy_m=MAX_ACCURACY_M,
        )
    distance = round(
        geo.distance_m(latitude, longitude, float(outlet.latitude), float(outlet.longitude))
    )
    if distance > outlet.radius_m:
        raise AppError(
            "OUTSIDE_RADIUS",
            f"You are {distance} m from {outlet.name}. You must be within {outlet.radius_m} m.",
            422,
            distance_m=distance,
            radius_m=outlet.radius_m,
        )
    return distance


def _note_refusal(
    session: Session, employee_id: int, outlet: Outlet, now: datetime, refused: AppError
) -> None:
    """Remember a fake or far away location, and tell the admins once a day for each kind."""
    if refused.code not in ("FAKE_LOCATION", "OUTSIDE_RADIUS"):
        return
    # Nothing has been changed yet, and holding a row here while waiting for another could deadlock.
    session.rollback()
    fake = refused.code == "FAKE_LOCATION"
    action = "location_fake" if fake else "location_refused"
    day = _day_of(session, now)
    # Two taps at once take turns, so the count is right.
    user = session.scalar(select(User).where(User.id == employee_id).with_for_update())
    earlier = session.scalar(
        select(func.count())
        .select_from(AuditLog)
        .where(
            AuditLog.entity == "employee",
            AuditLog.entity_id == employee_id,
            AuditLog.action == action,
            AuditLog.after_data["attendance_date"].astext == day.isoformat(),
        )
    )
    # The log cannot be trimmed, so it stops growing once the admins know.
    if earlier < REFUSALS_BEFORE_ALERT:
        audit.record(
            session,
            actor_id=employee_id,
            action=action,
            entity="employee",
            entity_id=employee_id,
            after={
                "attendance_date": day,
                "outlet": outlet.name,
                "distance_m": refused.extra.get("distance_m"),
            },
        )
        data = {"employee_id": employee_id, "date": day.isoformat()}
        if fake and earlier == 0:
            notifications.notify_admins(
                session,
                "fake_location",
                f"{user.full_name} tried to use a fake location at {outlet.name}.",
                data,
            )
        elif not fake and earlier + 1 == REFUSALS_BEFORE_ALERT:
            notifications.notify_admins(
                session,
                "location_refused",
                f"{user.full_name} was refused {REFUSALS_BEFORE_ALERT} times for being too far "
                f"from {outlet.name}, last at {refused.extra['distance_m']} m.",
                data,
            )
    session.commit()


def _position_or_note(
    session: Session,
    employee_id: int,
    outlet: Outlet,
    now: datetime,
    *,
    latitude: float,
    longitude: float,
    accuracy_m: float,
    mocked: bool,
) -> int:
    """check_position, with a refusal remembered."""
    try:
        if mocked:
            raise AppError(
                "FAKE_LOCATION",
                "Your phone is using a fake location. Turn off the fake GPS app, then try again.",
                422,
            )
        return check_position(outlet, latitude, longitude, accuracy_m)
    except AppError as refused:
        _note_refusal(session, employee_id, outlet, now, refused)
        raise


def colour(worked_minutes: int, required_minutes: int, red_below_pct: int) -> str:
    """Red under the policy's percentage of the shift, orange under all of it, else green."""
    # Whole numbers, so the exact limit never depends on rounding.
    if worked_minutes * 100 < required_minutes * red_below_pct:
        return "red"
    return "orange" if worked_minutes < required_minutes else "green"


def _cutoff(session: Session) -> timedelta:
    return timedelta(hours=session.get_one(AppSettings, 1).checkout_cutoff_hours)


def _day_of(session: Session, moment: datetime) -> date:
    settings = session.get_one(AppSettings, 1)
    return clock.attendance_date(moment, settings.timezone, settings.day_start_hour)


def close_stale_sessions(session: Session, employee_id: int, now: datetime) -> None:
    """Mark sessions past the cutoff incomplete and tell the admins. The caller commits."""
    stale = session.scalars(
        select(AttendanceSession)
        .where(
            AttendanceSession.employee_id == employee_id,
            AttendanceSession.status == SessionStatus.OPEN,
            AttendanceSession.check_in_at <= now - _cutoff(session),
        )
        # Whoever comes second finds the row no longer open, so there is one alert.
        .with_for_update()
    ).all()
    for record in stale:
        record.status = SessionStatus.INCOMPLETE
        name = session.get_one(User, employee_id).full_name
        notifications.notify_admins(
            session,
            "missed_checkout",
            f"{name} did not check out on {record.attendance_date:%d %b %Y}.",
            {
                "session_id": record.id,
                "employee_id": employee_id,
                "date": record.attendance_date.isoformat(),
            },
        )
        sync.enqueue(session, sync.ATTENDANCE_TAB, record.id)


def close_all_stale(session: Session, now: datetime) -> int:
    """Close every session past the cutoff, one employee at a time. Returns how many."""
    employee_ids = session.scalars(
        select(AttendanceSession.employee_id).where(
            AttendanceSession.status == SessionStatus.OPEN,
            AttendanceSession.check_in_at <= now - _cutoff(session),
        )
    ).all()
    for employee_id in employee_ids:
        close_stale_sessions(session, employee_id, now)
        session.commit()
    return len(employee_ids)


def _open_session(session: Session, employee_id: int, now: datetime) -> AttendanceSession | None:
    """The session still open and within the cutoff."""
    return session.scalar(
        select(AttendanceSession).where(
            AttendanceSession.employee_id == employee_id,
            AttendanceSession.status == SessionStatus.OPEN,
            AttendanceSession.check_in_at > now - _cutoff(session),
        )
    )


def _session_on(session: Session, employee_id: int, day: date) -> AttendanceSession | None:
    return session.scalar(
        select(AttendanceSession).where(
            AttendanceSession.employee_id == employee_id,
            AttendanceSession.attendance_date == day,
        )
    )


def _check_in_target(
    session: Session, employee_id: int, day: date, now: datetime
) -> tuple[Outlet, ShiftPolicy, list[Outlet]]:
    """The assigned outlet, the shift and the outlets that accept a check-in, or why none does."""
    if _open_session(session, employee_id, now) is not None:
        raise AppError("ALREADY_CHECKED_IN", "Check out before you check in again.", 409)
    if _session_on(session, employee_id, day) is not None:
        raise AppError("ALREADY_CHECKED_IN", "You have already checked in today.", 409)

    profile = session.get_one(EmployeeProfile, employee_id)
    joined = profile.joining_date
    if day < joined:
        raise AppError("NO_OUTLET_TODAY", f"You can check in from {joined:%d %b %Y}.", 409)
    outlet = outlet_for(session, employee_id, day)
    if outlet is None:
        raise AppError("NO_OUTLET_TODAY", "You have no outlet today. Ask your admin.", 409)
    accepted = _active_outlets(session) if profile.any_outlet else [outlet]
    if not accepted or not (profile.any_outlet or outlet.is_active):
        raise AppError("NO_OUTLET_TODAY", f"{outlet.name} is not active. Ask your admin.", 409)
    shift = shift_for(session, employee_id, day, outlet)
    if shift is None:
        raise AppError("NO_SHIFT_POLICY", "No shift is set for you. Ask your admin.", 409)
    return outlet, shift, accepted


def check_in(
    session: Session,
    photos: PhotoStore,
    matcher: FaceMatcher | None,
    *,
    employee_id: int,
    latitude: float,
    longitude: float,
    accuracy_m: float,
    photo: bytes,
    mocked: bool = False,
) -> tuple[AttendanceSession, bool]:
    """The new record, and whether to tell the employee that their face matched."""
    if not photo.startswith(JPEG_START) or len(photo) > MAX_PHOTO_BYTES:
        raise AppError(
            "INVALID_PHOTO", "Take the photo again with the camera. It must be under 5 MB.", 422
        )
    now = clock.now()
    close_stale_sessions(session, employee_id, now)
    session.commit()

    # Refuse before uploading anything.
    day = _day_of(session, now)
    _, _, accepted = _check_in_target(session, employee_id, day, now)
    nearest = nearest_outlet(accepted, latitude, longitude)
    mode = nearest.face_check
    _position_or_note(
        session,
        employee_id,
        nearest,
        now,
        latitude=latitude,
        longitude=longitude,
        accuracy_m=accuracy_m,
        mocked=mocked,
    )
    # Gives the connection back: the upload is slow and the pool is small.
    session.commit()

    face = face_checks.check(
        session, photos, matcher, mode, employee_id=employee_id, day=day, now=now, photo=photo
    )
    session.commit()
    photo_id = photos.upload(photo)
    try:
        # Anything read before the upload may be out of date by now.
        session.expire_all()
        # The lock makes two taps, or an admin's change, take turns. Everything is checked again.
        user = session.scalar(select(User).where(User.id == employee_id).with_for_update())
        if user.status != AccountStatus.ACTIVE:
            raise AppError("ACCOUNT_NOT_ACTIVE", "Your account is not active.", 403)
        _, shift, accepted = _check_in_target(session, employee_id, day, now)
        outlet = nearest_outlet(accepted, latitude, longitude)
        record = AttendanceSession(
            employee_id=employee_id,
            outlet_id=outlet.id,
            attendance_date=day,
            status=SessionStatus.OPEN,
            check_in_at=face.check_in_at,
            check_in_lat=round(latitude, 6),
            check_in_lng=round(longitude, 6),
            check_in_distance_m=check_position(outlet, latitude, longitude, accuracy_m),
            check_in_photo_id=photo_id,
            required_minutes=shift.required_minutes,
            red_below_pct=shift.red_below_pct,
            face_result=face.result,
            face_similarity=face.similarity,
            face_photo_id=face.face_photo_id,
        )
        session.add(record)
        session.flush()
        if face.result == FaceResult.NOT_MATCHED and mode == FaceCheckMode.ON:
            notifications.notify_admins(
                session,
                "face_not_matched",
                f"{user.full_name}'s check-in photo at {outlet.name} did not match their face "
                "photo. Compare them in Attendance.",
                {
                    "session_id": record.id,
                    "employee_id": employee_id,
                    "date": day.isoformat(),
                },
            )
        leave.return_day(session, user, day, actor_id=user.id)
        sync.enqueue(session, sync.ATTENDANCE_TAB, record.id)
        session.commit()
    except Exception:
        session.rollback()
        photos.delete(photo_id)
        raise
    return record, mode == FaceCheckMode.ON and face.result == FaceResult.MATCHED


def check_out(
    session: Session,
    *,
    employee_id: int,
    latitude: float,
    longitude: float,
    accuracy_m: float,
    mocked: bool = False,
) -> AttendanceSession:
    now = clock.now()
    close_stale_sessions(session, employee_id, now)
    session.commit()

    record = session.scalar(
        select(AttendanceSession)
        .where(
            AttendanceSession.employee_id == employee_id,
            AttendanceSession.status == SessionStatus.OPEN,
        )
        .with_for_update()
    )
    if record is None:
        raise AppError("NO_OPEN_SESSION", "You are not checked in.", 409)
    # Measured against the outlet the session started at, or any active one if an admin allows it.
    accepted = [session.get_one(Outlet, record.outlet_id)]
    if session.get_one(EmployeeProfile, employee_id).any_outlet:
        accepted += _active_outlets(session)
    outlet = nearest_outlet(accepted, latitude, longitude)
    record.check_out_distance_m = _position_or_note(
        session,
        employee_id,
        outlet,
        now,
        latitude=latitude,
        longitude=longitude,
        accuracy_m=accuracy_m,
        mocked=mocked,
    )
    record.check_out_outlet_id = outlet.id
    record.check_out_lat = round(latitude, 6)
    record.check_out_lng = round(longitude, 6)
    record.check_out_at = now
    record.status = SessionStatus.COMPLETED
    sync.enqueue(session, sync.ATTENDANCE_TAB, record.id)
    session.commit()
    session.refresh(record)  # worked_minutes is calculated by the database
    return record


def today(session: Session, employee_id: int) -> dict[str, Any]:
    """What the employee can do now, and why not when they cannot."""
    now = clock.now()
    day = _day_of(session, now)
    # An overnight session stays on screen until it is checked out or passes the cutoff.
    still_open = _open_session(session, employee_id, now)
    record = still_open or _session_on(session, employee_id, day)

    action, blocked_reason = "none", None
    outlet, required_minutes = None, None
    if record is not None:
        action = "check_out" if still_open else "none"
        outlet = session.get_one(Outlet, record.outlet_id)
        required_minutes = record.required_minutes
    else:
        try:
            outlet, shift, _ = _check_in_target(session, employee_id, day, now)
            action, required_minutes = "check_in", shift.required_minutes
        except AppError as refused:
            blocked_reason = refused.message

    return {
        "attendance_date": day,
        "timezone": session.get_one(AppSettings, 1).timezone,
        "server_now": now,
        "action": action,
        "blocked_reason": blocked_reason,
        "outlet": outlet,
        "any_outlet": session.get_one(EmployeeProfile, employee_id).any_outlet,
        "required_minutes": required_minutes,
        "on_leave": session.get(LeaveDay, (employee_id, day)) is not None,
        "session": None if record is None else day_view(session, record, now),
    }


def history(session: Session, employee_id: int, month: str) -> list[dict[str, Any]]:
    """The days with a session in a month written as YYYY-MM, newest first."""
    first = date.fromisoformat(f"{month}-01")
    after = (first + timedelta(days=31)).replace(day=1)
    records = session.scalars(
        select(AttendanceSession)
        .where(
            AttendanceSession.employee_id == employee_id,
            AttendanceSession.attendance_date >= first,
            AttendanceSession.attendance_date < after,
        )
        .order_by(AttendanceSession.attendance_date.desc())
    )
    now = clock.now()
    return [day_view(session, record, now) for record in records]


def status_of(session: Session, record: AttendanceSession, now: datetime) -> SessionStatus:
    """An open session past the cutoff is incomplete, whether or not the job has marked it."""
    if record.status == SessionStatus.OPEN and record.check_in_at <= now - _cutoff(session):
        return SessionStatus.INCOMPLETE
    return record.status


def balance(record: AttendanceSession) -> tuple[int, int, int]:
    """Worked, short and overtime minutes of a completed day."""
    worked = record.worked_minutes
    return (
        worked,
        max(record.required_minutes - worked, 0),
        max(worked - record.required_minutes, 0),
    )


def day_view(session: Session, record: AttendanceSession, now: datetime) -> dict[str, Any]:
    """One day as the employee sees it. Only a completed day has a colour."""
    status = status_of(session, record, now)
    worked = short = overtime = shade = None
    if status == SessionStatus.COMPLETED:
        worked, short, overtime = balance(record)
        shade = colour(worked, record.required_minutes, record.red_below_pct)
    elif status == SessionStatus.INCOMPLETE:
        # No hours, and no short time until a correction is approved.
        worked = short = overtime = 0

    left_from = record.check_out_outlet_id
    return {
        "attendance_date": record.attendance_date,
        "outlet_name": session.get_one(Outlet, record.outlet_id).name,
        "check_out_outlet_name": (
            None
            if left_from in (None, record.outlet_id)
            else session.get_one(Outlet, left_from).name
        ),
        "status": status,
        "check_in_at": record.check_in_at,
        "check_out_at": record.check_out_at,
        "required_minutes": record.required_minutes,
        "worked_minutes": worked,
        "short_minutes": short,
        "overtime_minutes": overtime,
        "colour": shade,
    }
