from datetime import datetime
from decimal import Decimal

from sqlalchemy import BigInteger, ForeignKey, Index, Numeric, SmallInteger, String, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, identity_pk, now_column
from app.models.enums import FaceCheckMode, face_check_mode


class ShiftPolicy(Base):
    __tablename__ = "shift_policies"
    __table_args__ = (
        Index(
            "uq_one_default_policy",
            "is_default",
            unique=True,
            postgresql_where=text("is_default"),
        ),
    )

    id: Mapped[int] = identity_pk()
    name: Mapped[str] = mapped_column(String(80), unique=True)
    required_minutes: Mapped[int]
    red_below_pct: Mapped[int] = mapped_column(SmallInteger, server_default=text("75"))
    is_default: Mapped[bool] = mapped_column(server_default=text("false"))
    created_at: Mapped[datetime] = now_column()


class Outlet(Base):
    """Entered by an admin. The table starts empty."""

    __tablename__ = "outlets"

    id: Mapped[int] = identity_pk()
    name: Mapped[str] = mapped_column(String(120))
    address: Mapped[str]
    latitude: Mapped[Decimal] = mapped_column(Numeric(9, 6))
    longitude: Mapped[Decimal] = mapped_column(Numeric(9, 6))
    radius_m: Mapped[int]
    shift_policy_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("shift_policies.id"))
    is_active: Mapped[bool] = mapped_column(server_default=text("true"))
    created_by: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"))
    created_at: Mapped[datetime] = now_column()
    updated_at: Mapped[datetime] = now_column()
    # "record" keeps the results for admins and changes nothing for staff.
    face_check: Mapped[FaceCheckMode] = mapped_column(face_check_mode, server_default=text("'off'"))


Index("uq_outlets_name", func.lower(Outlet.name), unique=True)
