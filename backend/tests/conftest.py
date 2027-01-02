import os
import secrets
import uuid
from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, pool
from sqlalchemy.engine import URL
from sqlalchemy.orm import Session

from app.core.config import database_url_from, get_settings
from app.core.database import get_session, get_session_factory
from app.main import app
from app.services import clock
from app.services.photos import get_photo_store, get_photo_store_if_set
from tests.db_guard import check_test_database
from tests.helpers import (
    EMPLOYEE_PHONE,
    FakePhotos,
    SetTime,
    Staff,
    active_employee,
    admin_headers,
    login,
)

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
    os.environ["JWT_SECRET"] = secrets.token_urlsafe(48)
    # Tests must never reach the real photo account, Sheet or Amazon.
    os.environ["CLOUDINARY_URL"] = ""
    os.environ["GOOGLE_SERVICE_ACCOUNT_JSON"] = ""
    os.environ["GOOGLE_SHEET_ID"] = ""
    os.environ["JOBS_SECRET"] = ""
    os.environ["AWS_ACCESS_KEY_ID"] = ""
    os.environ["AWS_SECRET_ACCESS_KEY"] = ""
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


@pytest.fixture(scope="session")
def engine(migrated_url: URL) -> Iterator[Engine]:
    engine = create_engine(migrated_url, connect_args={"prepare_threshold": None})
    yield engine
    engine.dispose()


@pytest.fixture
def new_session(engine: Engine) -> Iterator[Callable[[], Session]]:
    """Sessions inside one transaction that is rolled back after the test."""
    with engine.connect() as connection:
        transaction = connection.begin()

        def make() -> Session:
            # commit() in the app then only releases a savepoint.
            return Session(
                connection, join_transaction_mode="create_savepoint", expire_on_commit=False
            )

        yield make
        transaction.rollback()


@pytest.fixture
def db(new_session: Callable[[], Session]) -> Iterator[Session]:
    with new_session() as session:
        yield session


@pytest.fixture
def photos() -> FakePhotos:
    return FakePhotos()


@pytest.fixture
def client(new_session: Callable[[], Session], photos: FakePhotos) -> Iterator[TestClient]:
    def override() -> Iterator[Session]:
        with new_session() as session:
            yield session

    app.dependency_overrides[get_session] = override
    app.dependency_overrides[get_session_factory] = lambda: new_session
    app.dependency_overrides[get_photo_store] = lambda: photos
    app.dependency_overrides[get_photo_store_if_set] = lambda: photos
    # https, so the Secure refresh cookie is sent back.
    yield TestClient(app, base_url="https://testserver")
    app.dependency_overrides.clear()


@pytest.fixture
def at(monkeypatch: pytest.MonkeyPatch) -> SetTime:
    """Set the server's clock to a time in India, in 2026."""

    def set_time(day: int, hour: int, minute: int = 0, month: int = 3) -> None:
        moment = datetime(2026, month, day, hour, minute, tzinfo=ZoneInfo("Asia/Kolkata"))
        monkeypatch.setattr(clock, "now", lambda: moment.astimezone(UTC))

    return set_time


@pytest.fixture
def staff(client: TestClient, db: Session, at: SetTime) -> Staff:
    """An employee with an 8 hour shift and a 100 m outlet. It is 6 PM on 10 March."""
    at(10, 18)
    admin = admin_headers(client, db)
    employee_id = active_employee(client, admin, joining_date="2026-01-01")
    outlet_id = client.get("/api/v1/admin/outlets", headers=admin).json()[0]["id"]
    return Staff(admin, login(client, EMPLOYEE_PHONE), employee_id, outlet_id)
