from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import SessionStatus

Latitude = Annotated[float, Field(ge=-90, le=90, allow_inf_nan=False)]
Longitude = Annotated[float, Field(ge=-180, le=180, allow_inf_nan=False)]
Accuracy = Annotated[float, Field(ge=0, allow_inf_nan=False)]  # metres, as the phone reports it


class CheckOutIn(BaseModel):
    latitude: Latitude
    longitude: Longitude
    accuracy: Accuracy


class DayOut(BaseModel):
    attendance_date: date
    outlet_name: str
    status: SessionStatus
    check_in_at: datetime
    check_out_at: datetime | None
    required_minutes: int
    # Null while the session is open.
    worked_minutes: int | None
    short_minutes: int | None
    overtime_minutes: int | None
    colour: Literal["red", "orange", "green"] | None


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
    required_minutes: int | None
    on_leave: bool
    session: DayOut | None
