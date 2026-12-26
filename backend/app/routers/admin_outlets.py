from fastapi import APIRouter, Depends

from app.core.auth import AdminUser, SessionDep, require_admin
from app.schemas.outlets import OutletIn, OutletOut, OutletPatch
from app.services import outlets as service

router = APIRouter(
    prefix="/admin/outlets", tags=["outlets"], dependencies=[Depends(require_admin)]
)


@router.get("")
def list_outlets(session: SessionDep) -> list[OutletOut]:
    return service.list_all(session)


@router.post("", status_code=201)
def create_outlet(body: OutletIn, admin: AdminUser, session: SessionDep) -> OutletOut:
    return service.create(session, actor_id=admin.id, values=body.model_dump())


@router.get("/{outlet_id}")
def get_outlet(outlet_id: int, session: SessionDep) -> OutletOut:
    return service.detail(session, outlet_id)


@router.patch("/{outlet_id}")
def update_outlet(
    outlet_id: int, body: OutletPatch, admin: AdminUser, session: SessionDep
) -> OutletOut:
    return service.update(
        session,
        actor_id=admin.id,
        outlet_id=outlet_id,
        changes=body.model_dump(exclude_unset=True),
    )
