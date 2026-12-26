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


class MonthlySummary(Base):
    """A finalized month. Open months are calculated live and never stored."""

    __tablename__ = "monthly_summaries"
    __table_args__ = (
        UniqueConstraint("employee_id", "month", "version"),
        Index(
            "uq_one_final_summary",
            "employee_id",
            "month",
            unique=True,
            postgresql_where=text("reopened_at IS NULL"),
        ),
    )

    id: Mapped[int] = identity_pk()
    employee_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("employee_profiles.user_id"))
    month: Mapped[date]
    version: Mapped[int] = mapped_column(server_default=text("1"))
    outlet_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("outlets.id"))
    attendance_days: Mapped[int] = mapped_column(SmallInteger)
    full_shift_days: Mapped[int] = mapped_column(SmallInteger)
    paid_leave_days: Mapped[int] = mapped_column(SmallInteger)
    unpaid_leave_days: Mapped[int] = mapped_column(SmallInteger)
    absent_days: Mapped[int] = mapped_column(SmallInteger)
    incomplete_days: Mapped[int] = mapped_column(SmallInteger)
    worked_minutes: Mapped[int]
    short_minutes: Mapped[int]
    overtime_minutes: Mapped[int]
    net_minutes: Mapped[int | None] = mapped_column(
        Computed("overtime_minutes - short_minutes", persisted=True)
    )
    monthly_salary: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    payroll_divisor: Mapped[int] = mapped_column(SmallInteger)
    deduction: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 2),
        Computed(
            "LEAST(monthly_salary, round(monthly_salary * (absent_days + unpaid_leave_days)"
            " / payroll_divisor, 2))",
            persisted=True,
        ),
    )
    payable: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 2),
        Computed(
            "GREATEST(0, monthly_salary - round(monthly_salary * (absent_days + unpaid_leave_days)"
            " / payroll_divisor, 2))",
            persisted=True,
        ),
    )
    finalized_by: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"))
    finalized_at: Mapped[datetime] = now_column()
    reopened_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("users.id"))
    reopened_at: Mapped[datetime | None]
    reopen_reason: Mapped[str | None]
