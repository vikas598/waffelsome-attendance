from datetime import date
from typing import Annotated

from fastapi import APIRouter, Form, Query, UploadFile
from sqlalchemy.orm import Session

from app.core.auth import ActiveEmployee, CurrentUser, SessionDep
from app.models import User
from app.schemas.attendance import (
    Accuracy,
    CalendarOut,
    CheckInOut,
    CheckOutIn,
    DayOut,
    Latitude,
    Longitude,
    TodayOut,
)
from app.schemas.auth import MeOut, ProfileOut
from app.schemas.corrections import CorrectionIn, CorrectionOut
from app.schemas.faces import FacePhotoOut
from app.schemas.leave import LeaveIn, LeaveOut, LeaveOverview, LeavePreview, RequestDate
from app.schemas.payroll import Month, SummaryOut
from app.services import (
    attendance,
    attendance_calendar,
    clock,
    corrections,
    face_photos,
    leave,
    payroll,
    profile_photos,
)
from app.services import auth as service
from app.services.face_match import FaceMatcherDep
from app.services.photos import OptionalPhotoStoreDep, PhotoStore, PhotoStoreDep

router = APIRouter(tags=["account"])


def _me(session: Session, photos: PhotoStore | None, user: User) -> MeOut:
    return MeOut(
        id=user.id,
        full_name=user.full_name,
        phone=user.phone,
        role=user.role,
        status=user.status,
        must_change_password=user.must_change_password,
        employee_code=service.employee_code_of(session, user.id),
        photo_url=profile_photos.link(photos, user.photo_id),
    )


@router.get("/me")
def me(user: CurrentUser, session: SessionDep, photos: OptionalPhotoStoreDep) -> MeOut:
    return _me(session, photos, user)


@router.put("/me/photo")
def change_photo(
    user: CurrentUser, session: SessionDep, photos: PhotoStoreDep, photo: UploadFile
) -> MeOut:
    saved = profile_photos.replace(
        session,
        photos,
        user,
        # One byte over the limit is enough to refuse it.
        photo.file.read(attendance.MAX_PHOTO_BYTES + 1),
    )
    return _me(session, photos, saved)


@router.get("/me/profile")
def profile(user: CurrentUser, session: SessionDep) -> ProfileOut:
    return attendance.work_details(session, user.id)


@router.get("/me/face-photo")
def my_face_photo(
    user: ActiveEmployee, session: SessionDep, photos: OptionalPhotoStoreDep
) -> FacePhotoOut:
    return face_photos.mine(session, photos, user.id)


@router.put("/me/face-photo")
def send_face_photo(
    user: ActiveEmployee,
    session: SessionDep,
    photos: PhotoStoreDep,
    photo: UploadFile,
    consent_version: Annotated[int, Form()],
) -> FacePhotoOut:
    face_photos.send(
        session,
        photos,
        user,
        # One byte over the limit is enough to refuse it.
        photo.file.read(attendance.MAX_PHOTO_BYTES + 1),
        consent_version,
    )
    return face_photos.mine(session, photos, user.id)


@router.post(
    "/me/attendance/check-in", status_code=201, response_model_exclude_unset=True
)
def check_in(
    user: ActiveEmployee,
    session: SessionDep,
    photos: PhotoStoreDep,
    matcher: FaceMatcherDep,
    latitude: Annotated[Latitude, Form()],
    longitude: Annotated[Longitude, Form()],
    accuracy: Annotated[Accuracy, Form()],
    photo: UploadFile,
    mocked: Annotated[bool, Form()] = False,
) -> CheckInOut:
    record, face_matched = attendance.check_in(
        session,
        photos,
        matcher,
        employee_id=user.id,
        latitude=latitude,
        longitude=longitude,
        accuracy_m=accuracy,
        mocked=mocked,
        # One byte over the limit is enough to refuse it.
        photo=photo.file.read(attendance.MAX_PHOTO_BYTES + 1),
    )
    day = attendance.day_view(session, record, clock.now())
    return {**day, "face_matched": True} if face_matched else day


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
