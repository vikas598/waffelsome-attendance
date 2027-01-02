from enum import StrEnum

from sqlalchemy import Enum


class UserRole(StrEnum):
    EMPLOYEE = "employee"
    ADMIN = "admin"


class AccountStatus(StrEnum):
    PENDING = "pending"
    ACTIVE = "active"
    REJECTED = "rejected"
    SUSPENDED = "suspended"
    DEACTIVATED = "deactivated"


class SessionStatus(StrEnum):
    OPEN = "open"
    COMPLETED = "completed"
    INCOMPLETE = "incomplete"


class SessionSource(StrEnum):
    APP = "app"
    CORRECTION = "correction"


class CorrectionType(StrEnum):
    MISSED_CHECKIN = "missed_checkin"
    MISSED_CHECKOUT = "missed_checkout"


class RequestStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    CANCELLED = "cancelled"


class FaceResult(StrEnum):
    MATCHED = "matched"
    NOT_MATCHED = "not_matched"
    NOT_CHECKED = "not_checked"


class FaceCheckMode(StrEnum):
    OFF = "off"
    RECORD = "record"
    ON = "on"


class SyncStatus(StrEnum):
    PENDING = "pending"
    SYNCED = "synced"
    FAILED = "failed"


def _pg_enum(enum_class: type[StrEnum], name: str) -> Enum:
    # Store the values ("employee"), not the Python member names ("EMPLOYEE").
    return Enum(enum_class, name=name, values_callable=lambda cls: [item.value for item in cls])


user_role = _pg_enum(UserRole, "user_role")
account_status = _pg_enum(AccountStatus, "account_status")
session_status = _pg_enum(SessionStatus, "session_status")
session_source = _pg_enum(SessionSource, "session_source")
correction_type = _pg_enum(CorrectionType, "correction_type")
request_status = _pg_enum(RequestStatus, "request_status")
face_result = _pg_enum(FaceResult, "face_result")
face_check_mode = _pg_enum(FaceCheckMode, "face_check_mode")
sync_status = _pg_enum(SyncStatus, "sync_status")
