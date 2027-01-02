"""The limits an admin can change."""

from sqlalchemy.orm import Session

from app.models import AppSettings
from app.services import audit, clock, leave, month_lock

EDITABLE = (
    "checkout_cutoff_hours",
    "paid_leaves_per_month",
    "max_leaves_per_outlet",
    "payroll_divisor",
    "media_retention_days",
    "face_match_pct",
)


def view(session: Session) -> dict[str, int]:
    row = session.get_one(AppSettings, 1)
    return {key: getattr(row, key) for key in EDITABLE}


def update(session: Session, *, actor_id: int, values: dict[str, int]) -> dict[str, int]:
    # Nothing that reads the limits for a change is half way through while they change.
    month_lock.lock(session, exclusive=True)
    row = session.get_one(AppSettings, 1)
    changed = {key: value for key, value in values.items() if getattr(row, key) != value}
    if changed:
        before = {key: getattr(row, key) for key in changed}
        for key, value in changed.items():
            setattr(row, key, value)
        month = clock.today(session).replace(day=1)
        paid = "paid_leaves_per_month" in changed
        audit.record(
            session,
            actor_id=actor_id,
            action="settings_updated",
            entity="app_settings",
            entity_id=1,
            before=before,
            after={**changed, leave.ALLOWANCE_FROM: month} if paid else changed,
        )
        session.flush()
        if paid:
            leave.recalculate_from(session, month)
    session.commit()
    return view(session)
