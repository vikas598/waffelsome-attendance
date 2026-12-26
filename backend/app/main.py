from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.core.config import get_jwt_secret
from app.core.database import get_engine
from app.core.errors import register_error_handlers
from app.routers import (
    admin_admins,
    admin_assignments,
    admin_employees,
    admin_outlets,
    admin_shift_policies,
    auth,
    health,
    me,
)

API_PREFIX = "/api/v1"
ROUTERS = (
    health,
    auth,
    me,
    admin_outlets,
    admin_shift_policies,
    admin_employees,
    admin_assignments,
    admin_admins,
)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # Fail at startup if a required setting is missing. This does not open a connection.
    get_jwt_secret()
    engine = get_engine()
    yield
    engine.dispose()


def create_app() -> FastAPI:
    app = FastAPI(title="Wafflesome attendance", lifespan=lifespan)
    register_error_handlers(app)
    for module in ROUTERS:
        app.include_router(module.router, prefix=API_PREFIX)
    return app


app = create_app()
