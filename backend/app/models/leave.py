from datetime import date, datetime

from sqlalchemy import BigInteger, ForeignKey, Index, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, identity_pk, now_column
from app.models.enums import RequestStatus, request_status


class LeaveRequest(Base):
    __tablename__ = "leave_requests"

    id: Mapped[int] = identity_pk()
    employee_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("employee_profiles.user_id"))
    start_date: Mapped[date]
    end_date: Mapped[date]
    reason: Mapped[str | None]
    status: Mapped[RequestStatus] = mapped_column(request_status, server_default=text("'pending'"))
    override_reason: Mapped[str | None]
    decided_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("users.id"))
    decided_at: Mapped[datetime | None]
    admin_note: Mapped[str | None]
    created_at: Mapped[datetime] = now_column()


class LeaveDay(Base):
    """One row per approved leave day."""

    __tablename__ = "leave_days"
    __table_args__ = (Index("ix_leave_days_outlet", "outlet_id", "leave_date"),)

    employee_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("employee_profiles.user_id"), primary_key=True
    )
    leave_date: Mapped[date] = mapped_column(primary_key=True)
    leave_request_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("leave_requests.id"))
    outlet_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("outlets.id"))
    is_paid: Mapped[bool]
