"""The append-only history of admin actions. Never pass passwords or hashes in here."""

from typing import Any

from pydantic_core import to_jsonable_python
from sqlalchemy.orm import Session

from app.models import AuditLog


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
