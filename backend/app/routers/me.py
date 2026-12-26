from fastapi import APIRouter

from app.core.auth import CurrentUser, SessionDep
from app.schemas.auth import MeOut
from app.services import auth as service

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
