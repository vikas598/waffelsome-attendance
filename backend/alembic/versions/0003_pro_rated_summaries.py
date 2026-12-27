"""Pro-rated salary and required time in the monthly summary.

A month with two salaries cannot be worked out by the database, so the service now stores the
salary earned and the deduction. No month could be finalized before this revision, so the table
holds no rows.

Revision ID: 0003
Revises: 0002
"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

TABLE = "monthly_summaries"
CHECK = "monthly_summaries_deduction_check"
ABSENCE_COST = "round(monthly_salary * (absent_days + unpaid_leave_days) / payroll_divisor, 2)"


def upgrade() -> None:
    op.drop_column(TABLE, "payable")
    op.drop_column(TABLE, "deduction")
    op.add_column(TABLE, sa.Column("salary_earned", sa.Numeric(10, 2), nullable=False))
    op.add_column(TABLE, sa.Column("required_minutes", sa.Integer, nullable=False))
    op.add_column(TABLE, sa.Column("deduction", sa.Numeric(10, 2), nullable=False))
    op.add_column(
        TABLE,
        sa.Column(
            "payable", sa.Numeric(10, 2), sa.Computed("salary_earned - deduction", persisted=True)
        ),
    )
    op.create_check_constraint(CHECK, TABLE, "deduction >= 0 AND deduction <= salary_earned")


def downgrade() -> None:
    op.drop_constraint(CHECK, TABLE)
    op.drop_column(TABLE, "payable")
    op.drop_column(TABLE, "deduction")
    op.drop_column(TABLE, "required_minutes")
    op.drop_column(TABLE, "salary_earned")
    op.add_column(
        TABLE,
        sa.Column(
            "deduction",
            sa.Numeric(10, 2),
            sa.Computed(f"LEAST(monthly_salary, {ABSENCE_COST})", persisted=True),
        ),
    )
    op.add_column(
        TABLE,
        sa.Column(
            "payable",
            sa.Numeric(10, 2),
            sa.Computed(f"GREATEST(0, monthly_salary - {ABSENCE_COST})", persisted=True),
        ),
    )
