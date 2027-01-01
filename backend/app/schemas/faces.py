from datetime import datetime

from pydantic import BaseModel

from app.models.enums import RequestStatus


class FacePhotoOut(BaseModel):
    """Your own face photo. All empty until you send one."""

    status: RequestStatus | None
    photo_url: str | None
    admin_note: str | None


class AdminFacePhotoOut(BaseModel):
    # Empty for an employee who has not sent one.
    id: int | None
    employee_id: int
    employee_name: str
    employee_code: str
    photo_url: str | None
    sent_at: datetime | None
    decided_at: datetime | None
