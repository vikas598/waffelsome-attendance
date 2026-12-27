"""Keeps finalized months unchanged.

Finalizing and any change to past attendance take turns by locking the settings row: shared
for a change, so changes do not queue behind each other, and exclusive for finalizing.
"""

from collections.abc import Iterable
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import AppSettings, MonthlySummary


def lock(session: Session, *, exclusive: bool = False) -> None:
    # Read again, so a limit changed while this waited is the one used.
    session.get(AppSettings, 1, with_for_update={"read": not exclusive}, populate_existing=True)


def _refuse_if_found(session: Session, *conditions) -> None:
    month = session.scalar(
        select(func.min(MonthlySummary.month)).where(
            MonthlySummary.reopened_at.is_(None), *conditions
        )
    )
    if month is not None:
        raise AppError(
            "MONTH_FINALIZED",
            f"{month:%B %Y} is finalized, so it cannot change. An admin can reopen it.",
            409,
        )


def ensure_open(session: Session, days: Iterable[date]) -> None:
    """Refuse a change to any of these days if its month is finalized."""
    lock(session)
    _refuse_if_found(session, MonthlySummary.month.in_({day.replace(day=1) for day in days}))


def ensure_open_from(session: Session, day: date) -> None:
    """Refuse a change that reaches every month from this day's onwards."""
    lock(session)
    _refuse_if_found(session, MonthlySummary.month >= day.replace(day=1))
