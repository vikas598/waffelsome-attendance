from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.core.database import get_engine
from app.core.errors import register_error_handlers
from app.routers import health

API_PREFIX = "/api/v1"


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # Fail at startup if DATABASE_URL is missing. This does not open a connection.
    engine = get_engine()
    yield
    engine.dispose()


def create_app() -> FastAPI:
    app = FastAPI(title="Wafflesome attendance", lifespan=lifespan)
    register_error_handlers(app)
    app.include_router(health.router, prefix=API_PREFIX)
    return app


app = create_app()
