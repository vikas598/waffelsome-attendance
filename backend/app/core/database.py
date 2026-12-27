from collections.abc import Callable, Iterator
from functools import lru_cache

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session

from app.core.config import database_url_from, get_settings


@lru_cache
def get_engine() -> Engine:
    url = database_url_from(get_settings().database_url, "DATABASE_URL")
    return create_engine(
        url,
        # Neon sleeps when idle, so check a connection before using it and keep the pool small.
        pool_pre_ping=True,
        pool_size=3,
        max_overflow=2,
        # Neon's pooler hands out a different server connection per transaction.
        connect_args={"prepare_threshold": None},
        # Keep password hashes, coordinates and other values out of error messages.
        hide_parameters=True,
    )


def get_session() -> Iterator[Session]:
    # Services commit once per action, so an action and its audit entry succeed or fail together.
    with Session(get_engine(), expire_on_commit=False) as session:
        yield session


def get_session_factory() -> Callable[[], Session]:
    """For work that runs after the response, when the request's session is closed."""
    return lambda: Session(get_engine(), expire_on_commit=False)
