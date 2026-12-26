"""Setup commands. Run from backend/: uv run python -m app.cli create-admin"""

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


def main() -> int:
    if sys.argv[1:] != ["create-admin"]:
        print("Usage: python -m app.cli create-admin")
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
