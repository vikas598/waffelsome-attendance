from datetime import date, datetime, time

from pydantic import BaseModel

from app.models.enums import CorrectionType, RequestStatus
from app.schemas.common import Reason
from app.schemas.leave import RequestDate


class CorrectionIn(BaseModel):
    type: CorrectionType
    attendance_date: RequestDate
    # Clock times in the company's time zone, written as HH:MM.
    check_in_time: time | None = None
    check_out_time: time | None = None
    reason: Reason


class CorrectionOut(BaseModel):
    id: int
    type: CorrectionType
    attendance_date: date
    check_in_at: datetime | None
    check_out_at: datetime | None
    reason: str
    status: RequestStatus
    admin_note: str | None
    created_at: datetime


class AdminCorrectionOut(CorrectionOut):
    employee_id: int
    employee_name: str
    employee_code: str
    timezone: str
    recorded_check_in_at: datetime | None
    recorded_check_out_at: datetime | None
