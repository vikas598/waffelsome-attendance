from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine, pool

from app.core.config import database_url_from, get_settings
from app.models import Base

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)


def run_migrations() -> None:
    if context.is_offline_mode():
        raise RuntimeError("Offline migrations are not supported.")

    # Tests pass their own URL. Otherwise use Neon's direct connection, never the pooled one.
    url = config.attributes.get("database_url")
    if url is None:
        url = database_url_from(get_settings().database_url_unpooled, "DATABASE_URL_UNPOOLED")

    engine = create_engine(url, poolclass=pool.NullPool, hide_parameters=True)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=Base.metadata)
        with context.begin_transaction():
            context.run_migrations()


run_migrations()
