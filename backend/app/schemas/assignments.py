from datetime import date

from pydantic import BaseModel

from app.schemas.common import Reason
from app.schemas.employees import Money


class TransferIn(BaseModel):
    outlet_id: int
    start_date: date


class TemporaryAssignmentIn(BaseModel):
    outlet_id: int
    start_date: date
    end_date: date


class ShiftChangeIn(BaseModel):
    # Null removes the employee's own shift.
    shift_policy_id: int | None
    start_date: date


class SalaryIn(BaseModel):
    monthly_amount: Money
    effective_from: date
    reason: Reason
