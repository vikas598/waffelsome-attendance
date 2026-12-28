from typing import Annotated

from fastapi import APIRouter, Cookie, Form, Response, UploadFile

from app.core.auth import CurrentUser, SessionDep, not_authenticated, user_from_token
from app.core.security import REFRESH_TOKEN_LIFETIME, create_token
from app.models import User
from app.schemas.auth import ChangePasswordIn, LoginIn, TokenOut
from app.schemas.common import FullName, Message, NewPassword, Phone
from app.services import attendance
from app.services import auth as service
from app.services.photos import PhotoStoreDep

router = APIRouter(prefix="/auth", tags=["login"])

REFRESH_COOKIE = "refresh_token"
# The browser sends the refresh token only to these routes.
COOKIE_PATH = "/api/v1/auth"


def _tokens(response: Response, user: User) -> TokenOut:
    response.set_cookie(
        REFRESH_COOKIE,
        create_token("refresh", user.id, user.token_version),
        max_age=int(REFRESH_TOKEN_LIFETIME.total_seconds()),
        path=COOKIE_PATH,
        httponly=True,
        secure=True,
        samesite="strict",
    )
    return TokenOut(access_token=create_token("access", user.id, user.token_version))


@router.post("/register", status_code=201)
def register(
    session: SessionDep,
    photos: PhotoStoreDep,
    full_name: Annotated[FullName, Form()],
    phone: Annotated[Phone, Form()],
    password: Annotated[NewPassword, Form()],
    photo: UploadFile,
) -> Message:
    service.register(
        session,
        photos,
        full_name=full_name,
        phone=phone,
        password=password,
        # One byte over the limit is enough to refuse it.
        photo=photo.file.read(attendance.MAX_PHOTO_BYTES + 1),
    )
    return Message(message="Registered. An admin needs to approve your account.")


@router.post("/login")
def login(body: LoginIn, response: Response, session: SessionDep) -> TokenOut:
    user = service.login(session, phone=body.phone, password=body.password)
    return _tokens(response, user)


@router.post("/refresh")
def refresh(
    session: SessionDep, refresh_token: Annotated[str | None, Cookie()] = None
) -> TokenOut:
    if refresh_token is None:
        raise not_authenticated()
    user = user_from_token(session, refresh_token, "refresh")
    return TokenOut(access_token=create_token("access", user.id, user.token_version))


@router.post("/logout")
def logout(response: Response) -> Message:
    response.delete_cookie(
        REFRESH_COOKIE, path=COOKIE_PATH, httponly=True, secure=True, samesite="strict"
    )
    return Message(message="Logged out.")


@router.post("/change-password")
def change_password(
    body: ChangePasswordIn, response: Response, user: CurrentUser, session: SessionDep
) -> TokenOut:
    service.change_password(
        session, user, current=body.current_password, new=body.new_password
    )
    return _tokens(response, user)
