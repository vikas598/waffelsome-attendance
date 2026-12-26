"""Stops the test run unless it has its own database. Tests create and drop data."""

from pydantic import SecretStr
from sqlalchemy.engine import URL

from app.core.config import database_url_from

# Query parameters that send the connection somewhere other than the host in the URL.
HOST_OVERRIDES = ("host", "hostaddr", "service")


def host_key(url: URL, variable: str) -> str:
    """The database host, with Neon's "-pooler" suffix removed."""
    if not url.host or any(name in url.query for name in HOST_OVERRIDES):
        raise RuntimeError(f"{variable} must name its host directly in the URL.")
    first, dot, rest = url.host.lower().rstrip(".").partition(".")
    return first.removesuffix("-pooler") + dot + rest


def check_test_database(
    test: SecretStr | None, app: SecretStr | None, migrations: SecretStr | None
) -> URL:
    test_url = database_url_from(test, "TEST_DATABASE_URL")
    test_host = host_key(test_url, "TEST_DATABASE_URL")

    for value, variable in ((app, "DATABASE_URL"), (migrations, "DATABASE_URL_UNPOOLED")):
        if value is None or not value.get_secret_value():
            continue
        if host_key(database_url_from(value, variable), variable) == test_host:
            raise RuntimeError(
                f"TEST_DATABASE_URL points to the same database host as {variable}. "
                "Use a separate Neon branch for tests."
            )
    return test_url
