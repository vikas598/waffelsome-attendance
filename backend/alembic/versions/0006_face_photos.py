"""Face photos: agreed to and taken by the employee, approved by an admin.

Empty at first.

Revision ID: 0006
Revises: 0005
"""

from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # The same statements as docs/schema.sql.
    op.execute("""
        CREATE TABLE face_photos (
            id               BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            employee_id      BIGINT         NOT NULL REFERENCES employee_profiles(user_id),
            photo_id         TEXT,
            status           request_status NOT NULL DEFAULT 'pending',
            consent_version  SMALLINT       NOT NULL,
            consented_at     TIMESTAMPTZ    NOT NULL,
            decided_by       BIGINT         REFERENCES users(id),
            decided_at       TIMESTAMPTZ,
            admin_note       TEXT,
            created_at       TIMESTAMPTZ    NOT NULL DEFAULT now(),
            CHECK (photo_id IS NOT NULL OR status IN ('rejected', 'cancelled'))
        )
    """)
    op.execute("""
        CREATE UNIQUE INDEX uq_live_face_photo
            ON face_photos (employee_id) WHERE status IN ('pending', 'approved')
    """)


def downgrade() -> None:
    op.drop_table("face_photos")
