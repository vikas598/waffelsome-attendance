from fastapi import APIRouter, Depends

from app.core.auth import AdminUser, SessionDep, require_admin
from app.schemas.assignments import (
    RemovedOut,
    SalaryIn,
    ShiftChangeIn,
    TemporaryAssignmentIn,
    TransferIn,
)
from app.schemas.employees import EmployeeDetail
from app.services import assignments as service
from app.services import employees
from app.services.photos import OptionalPhotoStoreDep

router = APIRouter(
    prefix="/admin", tags=["assignments"], dependencies=[Depends(require_admin)]
)


@router.post("/employees/{employee_id}/transfer")
def transfer(
    employee_id: int, body: TransferIn, admin: AdminUser, session: SessionDep, photos: OptionalPhotoStoreDep
) -> EmployeeDetail:
    warnings = service.transfer(
        session, actor_id=admin.id, user_id=employee_id, **body.model_dump()
    )
    return {**employees.detail(session, employee_id, photos), "warnings": warnings}


@router.post("/employees/{employee_id}/temporary-assignments", status_code=201)
def add_temporary(
    employee_id: int, body: TemporaryAssignmentIn, admin: AdminUser, session: SessionDep, photos: OptionalPhotoStoreDep
) -> EmployeeDetail:
    warnings = service.add_temporary(
        session, actor_id=admin.id, user_id=employee_id, **body.model_dump()
    )
    return {**employees.detail(session, employee_id, photos), "warnings": warnings}


@router.delete("/temporary-assignments/{assignment_id}")
def remove_temporary(assignment_id: int, admin: AdminUser, session: SessionDep) -> RemovedOut:
    warnings = service.remove_temporary(session, actor_id=admin.id, assignment_id=assignment_id)
    return RemovedOut(message="Removed.", warnings=warnings)


@router.post("/employees/{employee_id}/shift-policy")
def set_shift(
    employee_id: int, body: ShiftChangeIn, admin: AdminUser, session: SessionDep, photos: OptionalPhotoStoreDep
) -> EmployeeDetail:
    service.set_shift(session, actor_id=admin.id, user_id=employee_id, **body.model_dump())
    return employees.detail(session, employee_id, photos)


@router.post("/employees/{employee_id}/salary")
def set_salary(
    employee_id: int, body: SalaryIn, admin: AdminUser, session: SessionDep, photos: OptionalPhotoStoreDep
) -> EmployeeDetail:
    service.set_salary(session, actor_id=admin.id, user_id=employee_id, **body.model_dump())
    return employees.detail(session, employee_id, photos)
