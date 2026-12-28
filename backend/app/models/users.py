from datetime import datetime

from sqlalchemy import Index, SmallInteger, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, identity_pk, now_column
from app.models.enums import AccountStatus, UserRole, account_status, user_role


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        # A rejected or deactivated number may register again.
        Index(
            "uq_users_live_phone",
            "phone",
            unique=True,
            postgresql_where=text("status IN ('pending', 'active', 'suspended')"),
        ),
    )

    id: Mapped[int] = identity_pk()
    phone: Mapped[str] = mapped_column(String(15))
    password_hash: Mapped[str]
    full_name: Mapped[str] = mapped_column(String(120))
    role: Mapped[UserRole] = mapped_column(user_role, server_default=text("'employee'"))
    status: Mapped[AccountStatus] = mapped_column(account_status, server_default=text("'pending'"))
    token_version: Mapped[int] = mapped_column(server_default=text("0"))
    created_at: Mapped[datetime] = now_column()
    updated_at: Mapped[datetime] = now_column()
    failed_login_count: Mapped[int] = mapped_column(SmallInteger, server_default=text("0"))
    locked_until: Mapped[datetime | None]
    must_change_password: Mapped[bool] = mapped_column(server_default=text("false"))
    photo_id: Mapped[str | None]
