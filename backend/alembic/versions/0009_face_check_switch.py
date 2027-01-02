"""Whether faces are checked at each outlet: off, recorded only, or on. Off everywhere at first.

Revision ID: 0009
Revises: 0008
"""

from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # The same as docs/schema.sql.
    op.execute("CREATE TYPE face_check_mode AS ENUM ('off', 'record', 'on')")
    op.execute(
        "ALTER TABLE outlets ADD COLUMN face_check face_check_mode NOT NULL DEFAULT 'off'"
    )


def downgrade() -> None:
    op.drop_column("outlets", "face_check")
    op.execute("DROP TYPE face_check_mode")
