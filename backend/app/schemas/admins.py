from pydantic import BaseModel, ConfigDict

from app.models.enums import AccountStatus
from app.schemas.common import FullName, NewPassword, Phone


class AdminIn(BaseModel):
    full_name: FullName
    phone: Phone
    # Temporary: the new admin must change it at first login.
    password: NewPassword


class AdminOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    phone: str
    status: AccountStatus
    photo_url: str | None = None
