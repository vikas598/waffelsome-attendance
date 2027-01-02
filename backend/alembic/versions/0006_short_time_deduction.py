"""The part of a finalized month's deduction that is for short time.

Months finalized before this had no short time deduction, so they get zero.

Revision ID: 0006
Revises: 0005
"""

import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "monthly_summaries",
        sa.Column("short_deduction", sa.Numeric(10, 2), nullable=False, server_default=sa.text("0")),
    )
    op.create_check_constraint(
        "monthly_summaries_short_deduction_check",
        "monthly_summaries",
        "short_deduction >= 0 AND short_deduction <= deduction",
    )


def downgrade() -> None:
    op.drop_column("monthly_summaries", "short_deduction")
