from datetime import datetime

from pydantic import BaseModel

from app.models.enums import FaceCheckMode, RequestStatus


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


class OutletFaceResults(BaseModel):
    outlet_id: int
    outlet_name: str
    face_check: FaceCheckMode
    matched: int
    not_matched: int
    not_checked: int
    to_review: int
    # Where an admin who compared the photos disagreed with the computer.
    wrongly_matched: int
    wrongly_not_matched: int


class FaceResultsOut(BaseModel):
    # False until both Amazon keys are set. Nothing is checked before that.
    connected: bool
    # How far back the counts go.
    days: int
    match_pct: int
    # Of the days an admin reviewed. The limit belongs between these two.
    lowest_same: float | None
    highest_different: float | None
    outlets: list[OutletFaceResults]
