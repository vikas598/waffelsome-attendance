from datetime import date
from typing import Annotated

from fastapi import APIRouter, Form, Query, UploadFile

from app.core.auth import ActiveEmployee, CurrentUser, SessionDep
from app.schemas.attendance import (
    Accuracy,
    CalendarOut,
    CheckOutIn,
    DayOut,
    Latitude,
    Longitude,
    TodayOut,
)
from app.schemas.auth import MeOut
from app.schemas.corrections import CorrectionIn, CorrectionOut
from app.schemas.leave import LeaveIn, LeaveOut, LeaveOverview, LeavePreview, RequestDate
from app.schemas.payroll import Month, SummaryOut
from app.services import attendance, attendance_calendar, clock, corrections, leave, payroll
from app.services import auth as service
from app.services.photos import PhotoStoreDep

router = APIRouter(tags=["account"])


@router.get("/me")
def me(user: CurrentUser, session: SessionDep) -> MeOut:
    return MeOut(
        id=user.id,
        full_name=user.full_name,
        phone=user.phone,
        role=user.role,
        status=user.status,
        must_change_password=user.must_change_password,
        employee_code=service.employee_code_of(session, user.id),
    )


@router.post("/me/attendance/check-in", status_code=201)
def check_in(
    user: ActiveEmployee,
    session: SessionDep,
    photos: PhotoStoreDep,
    latitude: Annotated[Latitude, Form()],
    longitude: Annotated[Longitude, Form()],
    accuracy: Annotated[Accuracy, Form()],
    photo: UploadFile,
    mocked: Annotated[bool, Form()] = False,
) -> DayOut:
    record = attendance.check_in(
        session,
        photos,
        employee_id=user.id,
        latitude=latitude,
        longitude=longitude,
        accuracy_m=accuracy,
        mocked=mocked,
        # One byte over the limit is enough to refuse it.
        photo=photo.file.read(attendance.MAX_PHOTO_BYTES + 1),
    )
    return attendance.day_view(session, record, clock.now())


@router.post("/me/attendance/check-out")
def check_out(user: ActiveEmployee, session: SessionDep, body: CheckOutIn) -> DayOut:
    record = attendance.check_out(
        session,
        employee_id=user.id,
        latitude=body.latitude,
        longitude=body.longitude,
        accuracy_m=body.accuracy,
        mocked=body.mocked,
    )
    return attendance.day_view(session, record, clock.now())


@router.get("/me/today")
def today(user: ActiveEmployee, session: SessionDep) -> TodayOut:
    return attendance.today(session, user.id)


@router.get("/me/attendance")
def history(
    user: ActiveEmployee,
    session: SessionDep,
    month: Annotated[str, Query(pattern=r"^20\d{2}-(0[1-9]|1[0-2])$")],
) -> list[DayOut]:
    return attendance.history(session, user.id, month)


@router.get("/me/attendance/calendar")
def my_calendar(
    user: ActiveEmployee, session: SessionDep, month: Annotated[Month, Query()]
) -> CalendarOut:
    return attendance_calendar.month_days(session, user.id, month)


@router.get("/me/leaves")
def my_leaves(user: ActiveEmployee, session: SessionDep) -> LeaveOverview:
    return leave.overview(session, user.id)


@router.get("/me/leaves/preview")
def preview_leave(
    user: ActiveEmployee, session: SessionDep, start: RequestDate, end: RequestDate
) -> LeavePreview:
    return leave.preview(session, user.id, start, end)


@router.post("/me/leaves", status_code=201)
def request_leave(user: ActiveEmployee, session: SessionDep, body: LeaveIn) -> LeaveOut:
    request = leave.submit(
        session,
        employee_id=user.id,
        start=body.start_date,
        end=body.end_date,
        reason=body.reason or None,
    )
    return leave.view(session, request)


@router.post("/me/leaves/{request_id}/cancel")
def cancel_leave(request_id: int, user: ActiveEmployee, session: SessionDep) -> LeaveOut:
    request = leave.cancel(session, employee_id=user.id, request_id=request_id)
    return leave.view(session, request)


@router.get("/me/corrections")
def my_corrections(employee: ActiveEmployee, session: SessionDep) -> list[CorrectionOut]:
    return corrections.mine(session, employee.id)


@router.post("/me/corrections", status_code=201)
def request_correction(
    body: CorrectionIn, employee: ActiveEmployee, session: SessionDep
) -> CorrectionOut:
    request = corrections.submit(
        session,
        employee_id=employee.id,
        kind=body.type,
        day=body.attendance_date,
        check_in=body.check_in_time,
        check_out=body.check_out_time,
        reason=body.reason,
    )
    return corrections.view(request)


@router.get("/me/summary")
def summary(
    user: ActiveEmployee, session: SessionDep, month: Annotated[Month | None, Query()] = None
) -> SummaryOut:
    first = payroll.month_of(session, month)
    finalized, rows = payroll.month_figures(session, first, user.id)
    return {"month": first, "finalized": finalized, "figures": rows[0] if rows else None}
