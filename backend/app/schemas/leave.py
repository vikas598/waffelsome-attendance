from datetime import date, datetime
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

from app.models.enums import RequestStatus

# Keeps date arithmetic away from the edges of the calendar.
RequestDate = Annotated[date, Field(ge=date(2000, 1, 1), le=date(2099, 12, 31))]
OptionalText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] | None


class LeaveIn(BaseModel):
    start_date: RequestDate
    end_date: RequestDate
    reason: OptionalText = None


class MonthSplit(BaseModel):
    month: date
    allowance: int
    already_approved: int
    requested: int
    paid: int
    unpaid: int


class LeavePreview(BaseModel):
    days: int
    paid: int
    unpaid: int
    months: list[MonthSplit]


class LeaveDayOut(BaseModel):
    date: date
    is_paid: bool


class LeaveOut(BaseModel):
    id: int
    start_date: date
    end_date: date
    reason: str | None
    status: RequestStatus
    admin_note: str | None
    created_at: datetime
    # Filled once approved.
    days: list[LeaveDayOut]
    can_cancel: bool


class LeaveBalance(BaseModel):
    month: date
    allowance: int
    used: int
    paid_left: int


class LeaveOverview(BaseModel):
    balance: LeaveBalance
    requests: list[LeaveOut]
