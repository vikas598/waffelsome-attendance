from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, Field

from app.models.enums import AccountStatus
from app.schemas.common import FullName, NewPassword, Phone, Reason

# Matches NUMERIC(10,2).
Money = Annotated[Decimal, Field(ge=0, max_digits=10, decimal_places=2)]


class ApproveIn(BaseModel):
    outlet_id: int
    joining_date: date
    monthly_salary: Money
    # Blank means the outlet's shift, or the default.
    shift_policy_id: int | None = None


class RejectIn(BaseModel):
    reason: Reason


class StatusIn(BaseModel):
    action: Literal["suspend", "reactivate", "deactivate"]
    reason: Reason | None = None
    # Only for deactivating. Today when left out.
    last_working_day: date | None = None


class ResetPasswordIn(BaseModel):
    temporary_password: NewPassword


class AnyOutletIn(BaseModel):
    allowed: bool


class EmployeePatch(BaseModel):
    full_name: FullName | None = None
    phone: Phone | None = None


class EmployeeItem(BaseModel):
    id: int
    full_name: str
    phone: str
    status: AccountStatus
    employee_code: str | None
    joining_date: date | None
    outlet_id: int | None
    outlet_name: str | None
    photo_url: str | None


class AssignmentOut(BaseModel):
    id: int
    outlet_id: int
    outlet_name: str
    is_temporary: bool
    start_date: date
    end_date: date | None


class ShiftOverrideOut(BaseModel):
    shift_policy_id: int
    name: str
    start_date: date
    end_date: date | None


class SalaryOut(BaseModel):
    monthly_amount: float
    effective_from: date
    reason: str


class EmployeeDetail(EmployeeItem):
    any_outlet: bool
    left_on: date | None
    today: date
    assignments: list[AssignmentOut]
    shift_overrides: list[ShiftOverrideOut]
    salaries: list[SalaryOut]
    # Set after a move that leaves an outlet with too many people on leave.
    warnings: list[str] = []
