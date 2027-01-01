"""Permission to check in and out at any active outlet, and where a checkout happened.

Nobody has the permission at first. Older checkouts keep an empty outlet.

Revision ID: 0005
Revises: 0004
"""

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "employee_profiles",
        sa.Column("any_outlet", sa.Boolean, nullable=False, server_default=sa.text("false")),
    )
    op.add_column(
        "attendance_sessions",
        sa.Column("check_out_outlet_id", sa.BigInteger, sa.ForeignKey("outlets.id")),
    )


def downgrade() -> None:
    op.drop_column("attendance_sessions", "check_out_outlet_id")
    op.drop_column("employee_profiles", "any_outlet")
