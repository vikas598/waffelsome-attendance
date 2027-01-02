from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import Reason

# YYYY-MM.
Month = Annotated[str, Field(pattern=r"^20\d{2}-(0[1-9]|1[0-2])$")]


class EmployeeMonth(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    employee_id: int
    employee_name: str
    employee_code: str
    outlet_id: int
    outlet_name: str
    attendance_days: int
    full_shift_days: int
    paid_leave_days: int
    unpaid_leave_days: int
    absent_days: int
    incomplete_days: int
    worked_minutes: int
    required_minutes: int
    short_minutes: int
    overtime_minutes: int
    net_minutes: int
    monthly_salary: float
    salary_earned: float
    deduction: float
    short_deduction: float
    payable: float
    payroll_divisor: int


class SummaryOut(BaseModel):
    month: date
    finalized: bool
    # Null when the employee was not employed in the month.
    figures: EmployeeMonth | None


class WaitingRequest(BaseModel):
    kind: Literal["leave", "missed check-in", "missed checkout"]
    employee_name: str
    date: str


class PayrollTotals(BaseModel):
    salary_earned: float
    deduction: float
    payable: float


class PayrollOut(BaseModel):
    month: date
    finalized: bool
    ended: bool
    rows: list[EmployeeMonth]
    totals: PayrollTotals
    # What has to be decided before the month can be finalized.
    waiting: list[WaitingRequest]


class FinalizeIn(BaseModel):
    month: Month


class ReopenIn(BaseModel):
    month: Month
    reason: Reason


class PerformanceOut(BaseModel):
    month: date
    finalized: bool
    rows: list[EmployeeMonth]


class TodayCounts(BaseModel):
    date: date
    employees: int
    active_outlets: int
    present: int
    on_leave: int
    not_in: int
    pending_approvals: int
    pending_leaves: int
    pending_corrections: int


class Balance(BaseModel):
    attendance_days: int
    incomplete_days: int
    short_minutes: int
    overtime_minutes: int
    net_minutes: int


class OutletBalance(Balance):
    outlet_id: int
    outlet_name: str


class Performer(BaseModel):
    employee_id: int
    employee_name: str
    employee_code: str
    full_shift_days: int
    expected_days: int


class Leader(BaseModel):
    employee_id: int
    employee_name: str
    employee_code: str
    overtime_minutes: int


class DashboardOut(BaseModel):
    month: date
    finalized: bool
    today: TodayCounts
    company: Balance
    outlets: list[OutletBalance]
    best_percent: int | None
    best: list[Performer]
    overtime_leaders: list[Leader]
