from fastapi import APIRouter, Depends

from app.core.auth import AdminUser, SessionDep, require_admin
from app.models.enums import RequestStatus
from app.schemas.corrections import AdminCorrectionOut
from app.schemas.leave import AdminLeaveOut, ApproveLeaveIn, DecisionIn
from app.services import corrections, leave

router = APIRouter(prefix="/admin", tags=["requests"], dependencies=[Depends(require_admin)])


@router.get("/leaves")
def list_leaves(
    session: SessionDep, status: RequestStatus = RequestStatus.PENDING
) -> list[AdminLeaveOut]:
    return leave.admin_list(session, status)


@router.post("/leaves/{request_id}/approve")
def approve_leave(
    request_id: int, body: ApproveLeaveIn, admin: AdminUser, session: SessionDep
) -> AdminLeaveOut:
    request = leave.approve(
        session,
        actor_id=admin.id,
        request_id=request_id,
        override_reason=body.override_reason or None,
        note=body.note or None,
    )
    return leave.admin_view(session, request)


@router.post("/leaves/{request_id}/reject")
def reject_leave(
    request_id: int, body: DecisionIn, admin: AdminUser, session: SessionDep
) -> AdminLeaveOut:
    request = leave.reject(
        session, actor_id=admin.id, request_id=request_id, note=body.note or None
    )
    return leave.admin_view(session, request)


@router.get("/corrections")
def list_corrections(
    session: SessionDep, status: RequestStatus | None = None, employee_id: int | None = None
) -> list[AdminCorrectionOut]:
    # One employee's history shows every decision. Otherwise the queue is what is waiting.
    if status is None and employee_id is None:
        status = RequestStatus.PENDING
    return corrections.admin_list(session, status, employee_id)


@router.post("/corrections/{request_id}/approve")
def approve_correction(
    request_id: int, body: DecisionIn, admin: AdminUser, session: SessionDep
) -> AdminCorrectionOut:
    request = corrections.approve(
        session, actor_id=admin.id, request_id=request_id, note=body.note or None
    )
    return corrections.admin_view(session, request)


@router.post("/corrections/{request_id}/reject")
def reject_correction(
    request_id: int, body: DecisionIn, admin: AdminUser, session: SessionDep
) -> AdminCorrectionOut:
    request = corrections.reject(
        session, actor_id=admin.id, request_id=request_id, note=body.note or None
    )
    return corrections.admin_view(session, request)
