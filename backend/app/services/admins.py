"""Admins all have equal access. The first one comes from the setup command."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models import User
from app.models.enums import AccountStatus, UserRole
from app.services import audit
from app.services.auth import add_user


def list_all(session: Session) -> list[User]:
    query = select(User).where(User.role == UserRole.ADMIN).order_by(func.lower(User.full_name))
    return list(session.scalars(query))


def create(
    session: Session, *, actor_id: int, full_name: str, phone: str, password: str
) -> User:
    user = add_user(
        session,
        User(
            full_name=full_name,
            phone=phone,
            password_hash=hash_password(password),
            role=UserRole.ADMIN,
            status=AccountStatus.ACTIVE,
            must_change_password=True,
        ),
    )
    audit.record(
        session,
        actor_id=actor_id,
        action="admin_created",
        entity="user",
        entity_id=user.id,
        after={"full_name": full_name, "phone": phone},
    )
    session.commit()
    return user
