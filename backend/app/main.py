from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI

from app.core.after_change import send_after_change
from app.core.body_limit import BodyLimit
from app.core.config import get_jwt_secret, get_settings
from app.core.database import get_engine
from app.core.errors import register_error_handlers
from app.routers import (
    admin_admins,
    admin_assignments,
    admin_attendance,
    admin_employees,
    admin_faces,
    admin_outlets,
    admin_reports,
    admin_requests,
    admin_shift_policies,
    admin_system,
    auth,
    health,
    internal,
    me,
    notifications,
)

API_PREFIX = "/api/v1"
ROUTERS = (
    health,
    auth,
    me,
    admin_outlets,
    admin_shift_policies,
    admin_employees,
    admin_faces,
    admin_assignments,
    admin_admins,
    admin_requests,
    admin_attendance,
    admin_reports,
    admin_system,
    notifications,
    internal,
)
# Signing in and reading alerts queue nothing for the Google Sheet, and the job sends by itself.
NEVER_SYNC = (health, auth, notifications, internal)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # Fail at startup if a required setting is missing. This does not open a connection.
    get_jwt_secret()
    engine = get_engine()
    yield
    engine.dispose()


def create_app() -> FastAPI:
    # The documentation pages list every route, so they are not published.
    hidden = (
        {"docs_url": None, "redoc_url": None, "openapi_url": None}
        if get_settings().app_env == "production"
        else {}
    )
    app = FastAPI(title="Wafflesome attendance", lifespan=lifespan, **hidden)
    register_error_handlers(app)
    app.add_middleware(BodyLimit)
    for module in ROUTERS:
        after = [] if module in NEVER_SYNC else [Depends(send_after_change)]
        app.include_router(module.router, prefix=API_PREFIX, dependencies=after)
    return app


app = create_app()
