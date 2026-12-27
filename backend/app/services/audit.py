"""The append-only history of admin actions. Never pass passwords or hashes in here."""

from datetime import date, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from pydantic_core import to_jsonable_python
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import AppSettings, AuditLog, User

PAGE_SIZE = 50


def record(
    session: Session,
    *,
    actor_id: int | None,
    action: str,
    entity: str,
    entity_id: int,
    before: dict[str, Any] | None = None,
    after: dict[str, Any] | None = None,
    reason: str | None = None,
) -> None:
    """Add an entry to the caller's transaction."""
    session.add(
        AuditLog(
            actor_id=actor_id,
            action=action,
            entity=entity,
            entity_id=entity_id,
            before_data=None if before is None else to_jsonable_python(before),
            after_data=None if after is None else to_jsonable_python(after),
            reason=reason,
        )
    )


def search(
    session: Session,
    *,
    actor_id: int | None,
    action: str | None,
    start: date | None,
    end: date | None,
    page: int,
) -> dict[str, Any]:
    """Entries newest first. The dates are calendar days in the company's time zone."""
    zone = ZoneInfo(session.get_one(AppSettings, 1).timezone)
    conditions = []
    if actor_id is not None:
        conditions.append(AuditLog.actor_id == actor_id)
    if action is not None:
        conditions.append(AuditLog.action == action)
    if start is not None:
        conditions.append(AuditLog.created_at >= datetime.combine(start, time(), zone))
    if end is not None:
        conditions.append(
            AuditLog.created_at < datetime.combine(end + timedelta(days=1), time(), zone)
        )
    rows = session.execute(
        select(AuditLog, User.full_name)
        .outerjoin(User, User.id == AuditLog.actor_id)
        .where(*conditions)
        .order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
        .limit(PAGE_SIZE)
        .offset((page - 1) * PAGE_SIZE)
    )
    actors = session.execute(
        select(User.id, User.full_name)
        .where(User.id.in_(select(AuditLog.actor_id)))
        .order_by(func.lower(User.full_name), User.id)
    )
    return {
        "items": [
            {
                "id": entry.id,
                "created_at": entry.created_at,
                "actor_name": name,
                "action": entry.action,
                "entity": entry.entity,
                "entity_id": entry.entity_id,
                "before": entry.before_data,
                "after": entry.after_data,
                "reason": entry.reason,
            }
            for entry, name in rows
        ],
        "total": session.scalar(select(func.count()).select_from(AuditLog).where(*conditions)),
        "page": page,
        "page_size": PAGE_SIZE,
        "actors": [{"id": user_id, "name": name} for user_id, name in actors],
        "actions": list(
            session.scalars(select(AuditLog.action).distinct().order_by(AuditLog.action))
        ),
    }
