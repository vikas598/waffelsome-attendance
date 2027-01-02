from sqlalchemy import SmallInteger, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class AppSettings(Base):
    """One row (id 1) of company-wide settings."""

    __tablename__ = "app_settings"

    id: Mapped[int] = mapped_column(
        SmallInteger, primary_key=True, autoincrement=False, server_default=text("1")
    )
    timezone: Mapped[str] = mapped_column(server_default=text("'Asia/Kolkata'"))
    day_start_hour: Mapped[int] = mapped_column(SmallInteger, server_default=text("5"))
    checkout_cutoff_hours: Mapped[int] = mapped_column(SmallInteger, server_default=text("14"))
    paid_leaves_per_month: Mapped[int] = mapped_column(SmallInteger, server_default=text("4"))
    max_leaves_per_outlet: Mapped[int] = mapped_column(SmallInteger, server_default=text("2"))
    payroll_divisor: Mapped[int] = mapped_column(SmallInteger, server_default=text("26"))
    media_retention_days: Mapped[int] = mapped_column(SmallInteger, server_default=text("45"))
    # How alike two faces must be, as Amazon scores them, to count as the same person.
    face_match_pct: Mapped[int] = mapped_column(SmallInteger, server_default=text("80"))
