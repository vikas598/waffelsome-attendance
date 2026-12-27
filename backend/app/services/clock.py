"""Server time. The attendance day runs from 5 AM to 5 AM Asia/Kolkata by default."""

from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.models import AppSettings


def now() -> datetime:
    """The server's time. Attendance never uses the phone's."""
    return datetime.now(UTC)


def attendance_date(moment: datetime, timezone: str, day_start_hour: int) -> date:
    local = moment.astimezone(ZoneInfo(timezone))
    return (local - timedelta(hours=day_start_hour)).date()


def today(session: Session) -> date:
    settings = session.get_one(AppSettings, 1)
    return attendance_date(now(), settings.timezone, settings.day_start_hour)
