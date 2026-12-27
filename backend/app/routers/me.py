from typing import Annotated

from fastapi import APIRouter, Form, UploadFile

from app.core.auth import ActiveEmployee, CurrentUser, SessionDep
from app.schemas.attendance import Accuracy, CheckOutIn, DayOut, Latitude, Longitude
from app.schemas.auth import MeOut
from app.services import attendance, clock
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
) -> DayOut:
    record = attendance.check_in(
        session,
        photos,
        employee_id=user.id,
        latitude=latitude,
        longitude=longitude,
        accuracy_m=accuracy,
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
    )
    return attendance.day_view(session, record, clock.now())
