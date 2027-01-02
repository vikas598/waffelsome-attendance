from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class AlertOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    type: str
    message: str
    # The ids and dates the alert is about, so that the app can open the right page.
    data: dict[str, Any]
    created_at: datetime
    read_at: datetime | None
