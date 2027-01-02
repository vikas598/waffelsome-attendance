from datetime import date, datetime

from sqlalchemy import BigInteger, ForeignKey, Index, SmallInteger, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, identity_pk, now_column
from app.models.enums import RequestStatus, request_status


class FacePhoto(Base):
    """A selfie to compare check-ins with. The row stays after its photo is deleted."""

    __tablename__ = "face_photos"
    __table_args__ = (
        Index(
            "uq_live_face_photo",
            "employee_id",
            unique=True,
            postgresql_where=text("status IN ('pending', 'approved')"),
        ),
    )

    id: Mapped[int] = identity_pk()
    employee_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("employee_profiles.user_id"))
    # Cleared once the photo is gone from storage. Until then the job tries again.
    photo_id: Mapped[str | None]
    status: Mapped[RequestStatus] = mapped_column(request_status, server_default=text("'pending'"))
    # Which wording the employee agreed to, and when.
    consent_version: Mapped[int] = mapped_column(SmallInteger)
    consented_at: Mapped[datetime]
    decided_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("users.id"))
    decided_at: Mapped[datetime | None]
    admin_note: Mapped[str | None]
    created_at: Mapped[datetime] = now_column()


class FaceTries(Base):
    """How often an employee's check-in photo did not match on an attendance day."""

    __tablename__ = "face_tries"

    employee_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("employee_profiles.user_id"), primary_key=True
    )
    attendance_date: Mapped[date] = mapped_column(primary_key=True)
    tries: Mapped[int] = mapped_column(SmallInteger)
    first_at: Mapped[datetime]
