from datetime import date

from pydantic import BaseModel, Field

from app.models.enums import AccountStatus, UserRole
from app.schemas.common import PASSWORD_MAX_LENGTH, FullName, NewPassword, Phone


class RegisterIn(BaseModel):
    full_name: FullName
    phone: Phone
    password: NewPassword


class LoginIn(BaseModel):
    phone: Phone
    # No strength rules here: they apply when a password is chosen.
    password: str = Field(max_length=PASSWORD_MAX_LENGTH)


class ChangePasswordIn(BaseModel):
    current_password: str = Field(max_length=PASSWORD_MAX_LENGTH)
    new_password: NewPassword


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class MeOut(BaseModel):
    id: int
    full_name: str
    phone: str
    role: UserRole
    status: AccountStatus
    must_change_password: bool
    employee_code: str | None
    photo_url: str | None


class ProfileOut(BaseModel):
    """A staff member's work details. All empty for an admin."""

    outlet_name: str | None
    shift_name: str | None
    joining_date: date | None
