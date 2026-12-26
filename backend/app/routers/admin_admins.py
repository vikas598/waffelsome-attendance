from fastapi import APIRouter, Depends

from app.core.auth import AdminUser, SessionDep, require_admin
from app.schemas.admins import AdminIn, AdminOut
from app.services import admins as service

router = APIRouter(prefix="/admin/admins", tags=["admins"], dependencies=[Depends(require_admin)])


@router.get("")
def list_admins(session: SessionDep) -> list[AdminOut]:
    return service.list_all(session)


@router.post("", status_code=201)
def create_admin(body: AdminIn, admin: AdminUser, session: SessionDep) -> AdminOut:
    return service.create(session, actor_id=admin.id, **body.model_dump())
