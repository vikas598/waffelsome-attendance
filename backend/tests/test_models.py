"""The SQLAlchemy models must agree with the migrated tables."""

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, pool
from sqlalchemy.engine import URL

from app.models import Base


def test_models_match_the_database(migrated_url: URL) -> None:
    engine = create_engine(migrated_url, poolclass=pool.NullPool)
    with engine.connect() as connection:
        context = MigrationContext.configure(connection, opts={"compare_type": True})
        differences = compare_metadata(context, Base.metadata)

    assert differences == []
