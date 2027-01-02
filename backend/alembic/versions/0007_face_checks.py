"""The result of comparing each check-in photo with the approved face photo.

Existing days keep no result: nothing was compared.

Revision ID: 0007
Revises: 0006
"""

from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # The same as docs/schema.sql.
    op.execute("CREATE TYPE face_result AS ENUM ('matched', 'not_matched', 'not_checked')")
    op.execute("""
        ALTER TABLE app_settings
            ADD COLUMN face_match_pct SMALLINT NOT NULL DEFAULT 80
                CHECK (face_match_pct BETWEEN 1 AND 100)
    """)
    op.execute("""
        CREATE TABLE face_tries (
            employee_id      BIGINT      NOT NULL REFERENCES employee_profiles(user_id),
            attendance_date  DATE        NOT NULL,
            tries            SMALLINT    NOT NULL CHECK (tries > 0),
            first_at         TIMESTAMPTZ NOT NULL,
            PRIMARY KEY (employee_id, attendance_date)
        )
    """)
    op.execute("""
        ALTER TABLE attendance_sessions
            ADD COLUMN face_result      face_result,
            ADD COLUMN face_similarity  NUMERIC(5,2),
            ADD COLUMN face_photo_id    BIGINT REFERENCES face_photos(id),
            ADD COLUMN face_same_person BOOLEAN,
            ADD COLUMN face_reviewed_by BIGINT REFERENCES users(id),
            ADD COLUMN face_reviewed_at TIMESTAMPTZ,
            ADD CHECK ((face_same_person IS NULL) = (face_reviewed_at IS NULL))
    """)


def downgrade() -> None:
    op.execute("""
        ALTER TABLE attendance_sessions
            DROP COLUMN face_result,
            DROP COLUMN face_similarity,
            DROP COLUMN face_photo_id,
            DROP COLUMN face_same_person,
            DROP COLUMN face_reviewed_by,
            DROP COLUMN face_reviewed_at
    """)
    op.drop_table("face_tries")
    op.drop_column("app_settings", "face_match_pct")
    op.execute("DROP TYPE face_result")
