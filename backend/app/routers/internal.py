"""Called by the scheduler, never by the app's screens."""

import secrets
from typing import Annotated

from fastapi import APIRouter, Depends, Header

from app.core.auth import SessionDep
from app.core.config import get_settings
from app.core.errors import AppError
from app.services import jobs
from app.services.photos import OptionalPhotoStoreDep
from app.services.sheets import SheetsDep


def require_jobs_secret(x_jobs_secret: Annotated[str, Header()] = "") -> None:
    value = get_settings().jobs_secret
    expected = value.get_secret_value() if value else ""
    # A short or missing secret locks the route rather than opening it.
    if len(expected) < 32 or not secrets.compare_digest(
        x_jobs_secret.encode(), expected.encode()
    ):
        raise AppError("NOT_AUTHENTICATED", "The job secret is missing or wrong.", 401)


router = APIRouter(prefix="/internal", dependencies=[Depends(require_jobs_secret)])


@router.post("/jobs/run")
def run_jobs(
    session: SessionDep, photos: OptionalPhotoStoreDep, sheets: SheetsDep
) -> dict[str, object]:
    result = jobs.run(session, photos=photos, sheets=sheets)
    if result["failed"]:
        # An error status, so the scheduler shows the run as failed.
        raise AppError("JOB_FAILED", "Part of the job did not finish.", 500, **result)
    return result
