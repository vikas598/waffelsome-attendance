"""Settings, the Google Sheet queue and the audit log."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.core.auth import AdminUser, SessionDep, require_admin
from app.schemas.leave import RequestDate
from app.schemas.system import AuditOut, SettingsIn, SettingsOut, SyncOut
from app.services import app_settings, audit, sync
from app.services.sheets import SheetsDep

router = APIRouter(prefix="/admin", tags=["system"], dependencies=[Depends(require_admin)])


@router.get("/settings")
def get_settings(session: SessionDep) -> SettingsOut:
    return app_settings.view(session)


@router.patch("/settings")
def change_settings(body: SettingsIn, admin: AdminUser, session: SessionDep) -> SettingsOut:
    return app_settings.update(session, actor_id=admin.id, values=body.model_dump(exclude_none=True))


@router.get("/sync-jobs")
def sync_jobs(session: SessionDep, sheets: SheetsDep) -> SyncOut:
    return sync.overview(session, connected=sheets is not None)


@router.post("/sync-jobs/{job_id}/retry")
def retry_sync_job(
    job_id: int, admin: AdminUser, session: SessionDep, sheets: SheetsDep
) -> SyncOut:
    sync.retry(session, actor_id=admin.id, job_id=job_id)
    return sync.overview(session, connected=sheets is not None)


@router.get("/audit-logs")
def audit_logs(
    session: SessionDep,
    actor_id: int | None = None,
    action: Annotated[str | None, Query(max_length=60)] = None,
    start: Annotated[RequestDate | None, Query(alias="from")] = None,
    end: Annotated[RequestDate | None, Query(alias="to")] = None,
    page: Annotated[int, Query(ge=1, le=1000)] = 1,
) -> AuditOut:
    return audit.search(
        session, actor_id=actor_id, action=action, start=start, end=end, page=page
    )
