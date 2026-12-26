"""Notifications, the audit log and the Google Sheets work queue."""

from datetime import datetime
from typing import Any

from sqlalchemy import BigInteger, ForeignKey, Index, SmallInteger, String, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, identity_pk, now_column
from app.models.enums import SyncStatus, sync_status


class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[int] = identity_pk()
    recipient_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"))
    type: Mapped[str] = mapped_column(String(40))
    message: Mapped[str]
    data: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default=text("'{}'"))
    read_at: Mapped[datetime | None]
    created_at: Mapped[datetime] = now_column()


Index("ix_notifications_inbox", Notification.recipient_id, Notification.created_at.desc())


class AuditLog(Base):
    """Append-only: a database trigger refuses updates and deletes."""

    __tablename__ = "audit_logs"

    id: Mapped[int] = identity_pk()
    actor_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("users.id"))  # NULL = job
    action: Mapped[str] = mapped_column(String(60))
    entity: Mapped[str] = mapped_column(String(40))
    entity_id: Mapped[int] = mapped_column(BigInteger)
    before_data: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    after_data: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    reason: Mapped[str | None]
    created_at: Mapped[datetime] = now_column()


Index("ix_audit_entity", AuditLog.entity, AuditLog.entity_id, AuditLog.created_at.desc())


class SheetSyncJob(Base):
    __tablename__ = "sheet_sync_jobs"
    __table_args__ = (
        Index(
            "uq_sync_pending",
            "tab",
            "record_key",
            unique=True,
            postgresql_where=text("status = 'pending'"),
        ),
    )

    id: Mapped[int] = identity_pk()
    tab: Mapped[str] = mapped_column(String(40))
    record_key: Mapped[str] = mapped_column(String(80))
    status: Mapped[SyncStatus] = mapped_column(sync_status, server_default=text("'pending'"))
    attempts: Mapped[int] = mapped_column(SmallInteger, server_default=text("0"))
    last_error: Mapped[str | None]
    last_attempt_at: Mapped[datetime | None]
    synced_at: Mapped[datetime | None]
    created_at: Mapped[datetime] = now_column()
