import os

import pytest

from app.core.config import get_settings
from tests.db_guard import check_test_database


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
