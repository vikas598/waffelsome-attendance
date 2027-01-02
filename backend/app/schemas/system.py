from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import SyncStatus


class SettingsOut(BaseModel):
    checkout_cutoff_hours: int
    paid_leaves_per_month: int
    max_leaves_per_outlet: int
    payroll_divisor: int
    media_retention_days: int
    face_match_pct: int


class SettingsIn(BaseModel):
    """Only the limits sent are changed."""

    model_config = ConfigDict(extra="forbid")

    checkout_cutoff_hours: int | None = Field(None, ge=1, le=23)
    paid_leaves_per_month: int | None = Field(None, ge=0, le=31)
    max_leaves_per_outlet: int | None = Field(None, ge=0, le=100)
    payroll_divisor: int | None = Field(None, ge=1, le=31)
    media_retention_days: int | None = Field(None, ge=1, le=3650)
    face_match_pct: int | None = Field(None, ge=50, le=100)


class SyncJobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    tab: str
    record_key: str
    status: SyncStatus
    attempts: int
    last_error: str | None
    last_attempt_at: datetime | None
    created_at: datetime


class SyncOut(BaseModel):
    connected: bool
    waiting: int
    failed: int
    jobs: list[SyncJobOut]


class AuditEntryOut(BaseModel):
    id: int
    created_at: datetime
    # None when no one signed in did it, such as the first admin made from the command line.
    actor_name: str | None
    action: str
    entity: str
    entity_id: int
    before: dict[str, Any] | None
    after: dict[str, Any] | None
    reason: str | None


class ActorOut(BaseModel):
    id: int
    name: str


class AuditOut(BaseModel):
    items: list[AuditEntryOut]
    total: int
    page: int
    page_size: int
    actors: list[ActorOut]
    actions: list[str]
