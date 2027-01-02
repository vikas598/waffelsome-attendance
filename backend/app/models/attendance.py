from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Computed,
    ForeignKey,
    Index,
    Numeric,
    SmallInteger,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, identity_pk, now_column
from app.models.enums import (
    CorrectionType,
    FaceResult,
    RequestStatus,
    SessionSource,
    SessionStatus,
    correction_type,
    face_result,
    request_status,
    session_source,
    session_status,
)


class AttendanceSession(Base):
    """One row per employee per attendance day. Timestamps are UTC."""

    __tablename__ = "attendance_sessions"
    __table_args__ = (
        UniqueConstraint("employee_id", "attendance_date"),
        Index(
            "uq_one_open_session",
            "employee_id",
            unique=True,
            postgresql_where=text("status = 'open'"),
        ),
        Index("ix_sessions_outlet_date", "outlet_id", "attendance_date"),
        Index("ix_sessions_date", "attendance_date"),
    )

    id: Mapped[int] = identity_pk()
    employee_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("employee_profiles.user_id"))
    outlet_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("outlets.id"))
    attendance_date: Mapped[date]
    status: Mapped[SessionStatus] = mapped_column(session_status, server_default=text("'open'"))
    source: Mapped[SessionSource] = mapped_column(session_source, server_default=text("'app'"))
    check_in_at: Mapped[datetime]
    check_out_at: Mapped[datetime | None]
    # Coordinates and photo are cleared after the retention period.
    check_in_lat: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    check_in_lng: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    check_in_distance_m: Mapped[int | None]
    check_in_photo_id: Mapped[str | None]
    check_out_lat: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    check_out_lng: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    check_out_distance_m: Mapped[int | None]
    # Copied from the shift policy at check-in.
    required_minutes: Mapped[int]
    red_below_pct: Mapped[int] = mapped_column(SmallInteger)
    worked_minutes: Mapped[int | None] = mapped_column(
        Computed(
            "floor(extract(epoch FROM (check_out_at - check_in_at)) / 60)::int", persisted=True
        )
    )
    media_purged_at: Mapped[datetime | None]
    created_at: Mapped[datetime] = now_column()
    # Set by a checkout in the app. Differs from outlet_id only for staff allowed at any outlet.
    check_out_outlet_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("outlets.id"))
    # Null when face checking was off. See services/face_checks.py.
    face_result: Mapped[FaceResult | None] = mapped_column(face_result)
    face_similarity: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    face_photo_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("face_photos.id"))
    # An admin's own answer, which changes nothing else.
    face_same_person: Mapped[bool | None]
    face_reviewed_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("users.id"))
    face_reviewed_at: Mapped[datetime | None]


class AttendanceCorrection(Base):
    __tablename__ = "attendance_corrections"
    __table_args__ = (
        Index(
            "uq_one_pending_correction",
            "employee_id",
            "attendance_date",
            "type",
            unique=True,
            postgresql_where=text("status = 'pending'"),
        ),
    )

    id: Mapped[int] = identity_pk()
    employee_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("employee_profiles.user_id"))
    attendance_date: Mapped[date]
    type: Mapped[CorrectionType] = mapped_column(correction_type)
    session_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("attendance_sessions.id")
    )
    requested_in_at: Mapped[datetime | None]
    requested_out_at: Mapped[datetime | None]
    reason: Mapped[str]
    status: Mapped[RequestStatus] = mapped_column(request_status, server_default=text("'pending'"))
    decided_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("users.id"))
    decided_at: Mapped[datetime | None]
    admin_note: Mapped[str | None]
    created_at: Mapped[datetime] = now_column()
