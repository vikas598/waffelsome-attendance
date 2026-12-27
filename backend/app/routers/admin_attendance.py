from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.core.auth import SessionDep, require_admin
from app.models.enums import SessionStatus
from app.schemas.attendance import AdminAttendanceOut, PhotoLinkOut
from app.schemas.leave import RequestDate
from app.services import attendance_admin
from app.services.photos import PhotoStoreDep

router = APIRouter(
    prefix="/admin/attendance", tags=["attendance"], dependencies=[Depends(require_admin)]
)


@router.get("")
def list_attendance(
    session: SessionDep,
    start: Annotated[RequestDate | None, Query(alias="from")] = None,
    end: Annotated[RequestDate | None, Query(alias="to")] = None,
    outlet_id: int | None = None,
    employee_id: int | None = None,
    status: SessionStatus | None = None,
    page: Annotated[int, Query(ge=1, le=1000)] = 1,
) -> AdminAttendanceOut:
    return attendance_admin.records(
        session,
        start=start,
        end=end,
        outlet_id=outlet_id,
        employee_id=employee_id,
        status=status,
        page=page,
    )


@router.get("/{session_id}/photo")
def photo(session_id: int, session: SessionDep, photos: PhotoStoreDep) -> PhotoLinkOut:
    return attendance_admin.photo_link(session, photos, session_id)
