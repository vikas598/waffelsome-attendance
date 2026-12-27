from fastapi import APIRouter, Depends

from app.core.auth import AdminUser, SessionDep, require_admin
from app.models.enums import AccountStatus
from app.schemas.employees import (
    ApproveIn,
    EmployeeDetail,
    EmployeeItem,
    EmployeePatch,
    RejectIn,
    ResetPasswordIn,
    StatusIn,
)
from app.services import employees as service

router = APIRouter(
    prefix="/admin/employees", tags=["employees"], dependencies=[Depends(require_admin)]
)


@router.get("")
def list_employees(
    session: SessionDep, status: AccountStatus | None = None, outlet_id: int | None = None
) -> list[EmployeeItem]:
    return service.list_all(session, status=status, outlet_id=outlet_id)


@router.get("/{employee_id}")
def get_employee(employee_id: int, session: SessionDep) -> EmployeeDetail:
    return service.detail(session, employee_id)


@router.patch("/{employee_id}")
def edit_employee(
    employee_id: int, body: EmployeePatch, admin: AdminUser, session: SessionDep
) -> EmployeeDetail:
    service.edit(
        session,
        actor_id=admin.id,
        user_id=employee_id,
        full_name=body.full_name,
        phone=body.phone,
    )
    return service.detail(session, employee_id)


@router.post("/{employee_id}/approve")
def approve(
    employee_id: int, body: ApproveIn, admin: AdminUser, session: SessionDep
) -> EmployeeDetail:
    service.approve(session, actor_id=admin.id, user_id=employee_id, **body.model_dump())
    return service.detail(session, employee_id)


@router.post("/{employee_id}/reject")
def reject(
    employee_id: int, body: RejectIn, admin: AdminUser, session: SessionDep
) -> EmployeeDetail:
    service.reject(session, actor_id=admin.id, user_id=employee_id, reason=body.reason)
    return service.detail(session, employee_id)


@router.post("/{employee_id}/status")
def set_status(
    employee_id: int, body: StatusIn, admin: AdminUser, session: SessionDep
) -> EmployeeDetail:
    service.set_status(
        session,
        actor_id=admin.id,
        user_id=employee_id,
        action=body.action,
        reason=body.reason,
        last_working_day=body.last_working_day,
    )
    return service.detail(session, employee_id)


@router.post("/{employee_id}/reset-password")
def reset_password(
    employee_id: int, body: ResetPasswordIn, admin: AdminUser, session: SessionDep
) -> EmployeeDetail:
    service.reset_password(
        session,
        actor_id=admin.id,
        user_id=employee_id,
        temporary_password=body.temporary_password,
    )
    return service.detail(session, employee_id)
