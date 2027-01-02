from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool

from app.models.enums import CorrectionType, FaceResult, SessionSource, SessionStatus

Latitude = Annotated[float, Field(ge=-90, le=90, allow_inf_nan=False)]
Longitude = Annotated[float, Field(ge=-180, le=180, allow_inf_nan=False)]
Accuracy = Annotated[float, Field(ge=0, allow_inf_nan=False)]  # metres, as the phone reports it


class CheckOutIn(BaseModel):
    latitude: Latitude
    longitude: Longitude
    accuracy: Accuracy
    # Set by the Android app when a fake GPS app supplied the location. A website cannot tell.
    mocked: bool = False


class DayOut(BaseModel):
    attendance_date: date
    outlet_name: str
    # Only when they checked out at another outlet.
    check_out_outlet_name: str | None
    status: SessionStatus
    check_in_at: datetime
    check_out_at: datetime | None
    required_minutes: int
    # Null while the session is open.
    worked_minutes: int | None
    short_minutes: int | None
    overtime_minutes: int | None
    colour: Literal["red", "orange", "green"] | None


class CheckInOut(DayOut):
    # Sent only for a match where the outlet's check is on, so "Record only" stays unseen.
    face_matched: bool = False


# A field named "date" would hide the type inside its class.
Day = date


class CalendarDay(BaseModel):
    date: Day
    mark: Literal["paid_leave", "unpaid_leave", "absent"]


class CalendarOut(BaseModel):
    """A month's days with no check-in that are leave or absent."""

    today: date
    days: list[CalendarDay]


class OutletBrief(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str
    radius_m: int


class TodayOut(BaseModel):
    attendance_date: date
    timezone: str
    # Lets the screen count hours from the server's time, not the phone's.
    server_now: datetime
    action: Literal["check_in", "check_out", "none"]
    blocked_reason: str | None
    outlet: OutletBrief | None
    # An admin lets them check in and out at any active outlet.
    any_outlet: bool
    required_minutes: int | None
    on_leave: bool
    session: DayOut | None


class ApprovedCorrection(BaseModel):
    type: CorrectionType
    reason: str
    approved_by: str
    approved_at: datetime


class FaceCheckOut(BaseModel):
    result: FaceResult
    # Out of 100, when exactly one face was compared.
    similarity: float | None
    # False when there was no approved photo, so there is nothing to review.
    compared_with_photo: bool
    same_person: bool | None
    reviewed_by: str | None
    reviewed_at: datetime | None


class FaceReviewIn(BaseModel):
    same_person: StrictBool


class AdminDayOut(DayOut):
    id: int
    employee_id: int
    employee_name: str
    employee_code: str
    source: SessionSource
    check_in_distance_m: int | None
    check_out_distance_m: int | None
    has_photo: bool
    # Null when face checking was off.
    face: FaceCheckOut | None
    corrections: list[ApprovedCorrection]


class AdminAttendanceOut(BaseModel):
    timezone: str
    # The range shown, which is today when none was asked for.
    start: date
    end: date
    rows: list[AdminDayOut]
    has_more: bool


class PhotoLinkOut(BaseModel):
    url: str
    # The approved face photo it was compared with, while that is still kept.
    face_photo_url: str | None
    expires_at: datetime
