from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import create_app

DOC_PAGES = ["/docs", "/redoc", "/openapi.json"]


@pytest.fixture
def app_env(monkeypatch: pytest.MonkeyPatch) -> Iterator[pytest.MonkeyPatch]:
    """Lets a test choose APP_ENV, and puts the cached settings back afterwards."""
    yield monkeypatch
    monkeypatch.undo()
    get_settings.cache_clear()


@pytest.mark.parametrize(("environment", "status"), [("production", 404), ("development", 200)])
def test_api_documentation_is_only_served_outside_production(
    app_env: pytest.MonkeyPatch, environment: str, status: int
) -> None:
    app_env.setenv("APP_ENV", environment)
    get_settings.cache_clear()

    client = TestClient(create_app())

    assert [client.get(path).status_code for path in DOC_PAGES] == [status] * 3
    assert client.get("/api/v1/health").status_code == 200
