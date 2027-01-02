"""Setup commands. Run from backend/: uv run python -m app.cli create-admin (or check-face-key)"""

import sys
from getpass import getpass

from pydantic import TypeAdapter, ValidationError
from sqlalchemy.orm import Session

from app.core.database import get_engine
from app.core.errors import AppError
from app.core.security import hash_password
from app.models import User
from app.models.enums import AccountStatus, UserRole
from app.schemas.common import FullName, NewPassword, Phone
from app.services import audit
from app.services.auth import add_user
from app.services.face_match import get_face_matcher
from app.services.photos import JPEG_START


def create_admin(session: Session, *, full_name: str, phone: str, password: str) -> User:
    """The only way to make the first admin: no public route can create one."""
    user = add_user(
        session,
        User(
            full_name=full_name,
            phone=phone,
            password_hash=hash_password(password),
            role=UserRole.ADMIN,
            status=AccountStatus.ACTIVE,
        ),
    )
    audit.record(
        session,
        actor_id=None,
        action="admin_created",
        entity="user",
        entity_id=user.id,
        after={"full_name": full_name, "phone": phone},
        reason="Created with the setup command.",
    )
    session.commit()
    return user


def _ask(prompt: str, field: object, *, secret: bool = False) -> str:
    adapter = TypeAdapter(field)
    while True:
        answer = getpass(prompt) if secret else input(prompt)
        try:
            return adapter.validate_python(answer)
        except ValidationError as error:
            # Print the rule, never what was typed.
            print(error.errors()[0]["msg"].removeprefix("Value error, "))


def check_face_key() -> int:
    """Try the Amazon key with a made-up picture. No one's photo is sent."""
    matcher = get_face_matcher()
    if matcher is None:
        print("AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY are not set in .env.")
        return 1
    if matcher.compare(JPEG_START, JPEG_START) is None:
        print("The key did not work. The line above says why.")
        return 1
    print("The Amazon key works.")
    return 0


def main() -> int:
    if sys.argv[1:] == ["check-face-key"]:
        return check_face_key()
    if sys.argv[1:] != ["create-admin"]:
        print("Usage: python -m app.cli create-admin | check-face-key")
        return 2

    full_name = _ask("Full name: ", FullName)
    phone = _ask("Phone number: ", Phone)
    password = _ask("Password (not shown): ", NewPassword, secret=True)
    if getpass("Repeat the password: ") != password:
        print("The passwords do not match. Nothing was created.")
        return 1

    with Session(get_engine()) as session:
        try:
            create_admin(session, full_name=full_name, phone=phone, password=password)
        except AppError as error:
            print(error.message)
            return 1
    print("Admin created.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
