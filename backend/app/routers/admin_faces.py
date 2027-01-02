from fastapi import APIRouter, Depends

from app.core.auth import AdminUser, SessionDep, require_admin
from app.schemas.common import Message
from app.schemas.employees import RejectIn
from app.schemas.faces import AdminFacePhotoOut, FaceResultsOut
from app.services import face_checks
from app.services import face_photos as service
from app.services.face_match import FaceMatcherDep
from app.services.photos import OptionalPhotoStoreDep

router = APIRouter(
    prefix="/admin/face-photos", tags=["face photos"], dependencies=[Depends(require_admin)]
)


@router.get("")
def list_face_photos(
    session: SessionDep, photos: OptionalPhotoStoreDep, show: service.Show = "pending"
) -> list[AdminFacePhotoOut]:
    return service.admin_list(session, photos, show)


@router.get("/results")
def results(session: SessionDep, matcher: FaceMatcherDep) -> FaceResultsOut:
    return face_checks.results(session, matcher)


@router.post("/{face_id}/approve")
def approve(face_id: int, admin: AdminUser, session: SessionDep) -> Message:
    service.approve(session, actor_id=admin.id, face_id=face_id)
    return Message(message="Approved.")


@router.post("/{face_id}/reject")
def reject(
    face_id: int,
    body: RejectIn,
    admin: AdminUser,
    session: SessionDep,
    photos: OptionalPhotoStoreDep,
) -> Message:
    service.reject(session, photos, actor_id=admin.id, face_id=face_id, reason=body.reason)
    return Message(message="A new photo was asked for.")
