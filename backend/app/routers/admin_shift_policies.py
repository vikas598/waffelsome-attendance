from fastapi import APIRouter, Depends

from app.core.auth import AdminUser, SessionDep, require_admin
from app.schemas.outlets import ShiftPolicyIn, ShiftPolicyOut, ShiftPolicyPatch
from app.services import shift_policies as service

router = APIRouter(
    prefix="/admin/shift-policies",
    tags=["shift policies"],
    dependencies=[Depends(require_admin)],
)


@router.get("")
def list_policies(session: SessionDep) -> list[ShiftPolicyOut]:
    return service.list_all(session)


@router.post("", status_code=201)
def create_policy(body: ShiftPolicyIn, admin: AdminUser, session: SessionDep) -> ShiftPolicyOut:
    return service.create(session, actor_id=admin.id, values=body.model_dump())


@router.patch("/{policy_id}")
def update_policy(
    policy_id: int, body: ShiftPolicyPatch, admin: AdminUser, session: SessionDep
) -> ShiftPolicyOut:
    return service.update_policy(
        session,
        actor_id=admin.id,
        policy_id=policy_id,
        changes=body.model_dump(exclude_unset=True),
    )
