import os
import uuid
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, pool
from sqlalchemy.engine import URL

from app.core.config import database_url_from, get_settings
from tests.db_guard import check_test_database

BACKEND_DIR = Path(__file__).resolve().parents[1]


def pytest_configure(config: pytest.Config) -> None:
    settings = get_settings()
    try:
        check_test_database(
            settings.test_database_url, settings.database_url, settings.database_url_unpooled
        )
    except RuntimeError as error:
        raise pytest.UsageError(str(error)) from None

    # From here on the app and Alembic can only see the test database.
    test_value = settings.test_database_url.get_secret_value()
    os.environ["DATABASE_URL"] = test_value
    os.environ["DATABASE_URL_UNPOOLED"] = test_value
    get_settings.cache_clear()


@pytest.fixture(scope="session")
def repository_root() -> Path:
    return BACKEND_DIR.parent


@pytest.fixture(scope="session")
def test_url() -> URL:
    # pytest_configure has already checked this is safe to use.
    return database_url_from(get_settings().test_database_url, "TEST_DATABASE_URL")


@pytest.fixture(scope="session")
def make_database(test_url: URL) -> Iterator[Callable[[], URL]]:
    """Create empty databases on the test branch, and drop only those at the end."""
    admin = create_engine(
        test_url, isolation_level="AUTOCOMMIT", poolclass=pool.NullPool, hide_parameters=True
    )
    created: list[str] = []

    def make() -> URL:
        name = f"wf_tmp_{uuid.uuid4().hex[:12]}"
        with admin.connect() as connection:
            connection.exec_driver_sql(f'CREATE DATABASE "{name}"')
        created.append(name)
        return test_url.set(database=name)

    yield make

    with admin.connect() as connection:
        for name in created:
            connection.exec_driver_sql(f'DROP DATABASE "{name}" WITH (FORCE)')


@pytest.fixture(scope="session")
def migrated_url(make_database: Callable[[], URL]) -> URL:
    url = make_database()
    config = Config(BACKEND_DIR / "alembic.ini")
    config.attributes["database_url"] = url
    command.upgrade(config, "head")
    return url
