"""Importing this package registers every table on Base.metadata."""

from app.models.attendance import AttendanceCorrection, AttendanceSession
from app.models.base import Base
from app.models.employees import EmployeeProfile, EmployeeShiftPolicy, OutletAssignment, Salary
from app.models.faces import FacePhoto, FaceTries
from app.models.leave import LeaveDay, LeaveRequest
from app.models.outlets import Outlet, ShiftPolicy
from app.models.payroll import MonthlySummary
from app.models.settings import AppSettings
from app.models.support import AuditLog, Notification, SheetSyncJob
from app.models.users import User

__all__ = [
    "AppSettings",
    "AttendanceCorrection",
    "AttendanceSession",
    "AuditLog",
    "Base",
    "EmployeeProfile",
    "EmployeeShiftPolicy",
    "FacePhoto",
    "FaceTries",
    "LeaveDay",
    "LeaveRequest",
    "MonthlySummary",
    "Notification",
    "Outlet",
    "OutletAssignment",
    "Salary",
    "SheetSyncJob",
    "ShiftPolicy",
    "User",
]
