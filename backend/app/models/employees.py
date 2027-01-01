"""Employee profiles and their dated outlet, shift and salary histories.

A NULL end date means "still in force".
"""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import BigInteger, ForeignKey, Index, Numeric, String, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, identity_pk, now_column


class EmployeeProfile(Base):
    """Created when an admin approves an account."""

    __tablename__ = "employee_profiles"

    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id"), primary_key=True, autoincrement=False
    )
    employee_code: Mapped[str] = mapped_column(String(20), unique=True)
    joining_date: Mapped[date]
    left_on: Mapped[date | None]
    approved_by: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"))
    approved_at: Mapped[datetime] = now_column()
    # May check in and out at any active outlet, not only the assigned one.
    any_outlet: Mapped[bool] = mapped_column(server_default=text("false"))


class OutletAssignment(Base):
    __tablename__ = "outlet_assignments"
    __table_args__ = (Index("ix_assignments_outlet", "outlet_id", "start_date"),)

    id: Mapped[int] = identity_pk()
    employee_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("employee_profiles.user_id"))
    outlet_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("outlets.id"))
    is_temporary: Mapped[bool] = mapped_column(server_default=text("false"))
    start_date: Mapped[date]
    end_date: Mapped[date | None]
    assigned_by: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"))
    created_at: Mapped[datetime] = now_column()


class EmployeeShiftPolicy(Base):
    __tablename__ = "employee_shift_policies"

    id: Mapped[int] = identity_pk()
    employee_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("employee_profiles.user_id"))
    shift_policy_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("shift_policies.id"))
    start_date: Mapped[date]
    end_date: Mapped[date | None]
    assigned_by: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"))


class Salary(Base):
    __tablename__ = "salaries"
    __table_args__ = (UniqueConstraint("employee_id", "effective_from"),)

    id: Mapped[int] = identity_pk()
    employee_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("employee_profiles.user_id"))
    monthly_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    effective_from: Mapped[date]
    reason: Mapped[str]
    set_by: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"))
    created_at: Mapped[datetime] = now_column()
