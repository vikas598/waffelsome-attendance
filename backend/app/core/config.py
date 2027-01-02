from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import ArgumentError

# The single .env file sits at the repository root.
ENV_FILE = Path(__file__).resolve().parents[3] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENV_FILE, env_file_encoding="utf-8", extra="ignore")

    database_url: SecretStr | None = None
    database_url_unpooled: SecretStr | None = None
    test_database_url: SecretStr | None = None
    jwt_secret: SecretStr | None = None
    cloudinary_url: SecretStr | None = None
    google_service_account_json: SecretStr | None = None
    google_sheet_id: str | None = None
    jobs_secret: SecretStr | None = None
    # Both are needed before check-in photos are compared with face photos.
    aws_access_key_id: SecretStr | None = None
    aws_secret_access_key: SecretStr | None = None
    aws_region: str = "ap-south-1"
    # "production" on the deployed server.
    app_env: str = "development"


@lru_cache
def get_settings() -> Settings:
    return Settings()


def get_jwt_secret() -> str:
    value = get_settings().jwt_secret
    if value is None or len(value.get_secret_value()) < 32:
        raise RuntimeError("JWT_SECRET must be set in .env and be at least 32 characters.")
    return value.get_secret_value()


def database_url_from(value: SecretStr | None, variable: str) -> URL:
    """Turn a connection string from the environment into a SQLAlchemy URL for psycopg."""
    if value is None or not value.get_secret_value():
        raise RuntimeError(f"{variable} is not set. Add it to .env.")
    try:
        url = make_url(value.get_secret_value())
    except (ArgumentError, ValueError):
        # Never include the value: it holds the database password.
        raise RuntimeError(f"{variable} is not a valid database URL.") from None
    if url.drivername in ("postgres", "postgresql"):
        url = url.set(drivername="postgresql+psycopg")
    return url
