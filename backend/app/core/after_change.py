"""Copy a change to the Google Sheet once the person who made it has their answer."""

from collections.abc import Callable
from typing import Annotated

from fastapi import BackgroundTasks, Depends, Request
from sqlalchemy.orm import Session

from app.core.database import get_session, get_session_factory
from app.services import sync
from app.services.sheets import SheetsDep


def send_after_change(
    request: Request,
    background: BackgroundTasks,
    sheets: SheetsDep,
    new_session: Annotated[Callable[[], Session], Depends(get_session_factory)],
    session: Annotated[Session, Depends(get_session)],
) -> None:
    # A request that is refused never runs its background tasks.
    if sheets is not None and request.method != "GET":
        # Give the request's database connection back before waiting on Google.
        background.add_task(session.close)
        background.add_task(sync.send_now, new_session, sheets)
