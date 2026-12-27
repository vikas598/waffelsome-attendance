from datetime import UTC, date, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import Outlet
from app.services import attendance, clock, geo
from tests.helpers import active_employee, add_outlet, add_shift, admin_headers

OUTLET = Outlet(name="Test outlet", latitude=12.5, longitude=77.5, radius_m=100)
# One degree of latitude is about 111,195 m.
METRE = 1 / 111_195


def test_distance_along_a_meridian() -> None:
    assert geo.distance_m(12.5, 77.5, 12.5, 77.5) == 0
    assert geo.distance_m(12.5, 77.5, 12.501, 77.5) == pytest.approx(111.2, abs=0.1)


@pytest.mark.parametrize("metres", [0, 60, 100])
def test_inside_the_radius_and_on_it_is_accepted(metres: int) -> None:
    assert attendance.check_position(OUTLET, 12.5 + metres * METRE, 77.5, 10) == metres


def test_outside_the_radius_is_refused_with_both_distances() -> None:
    with pytest.raises(AppError) as refused:
        attendance.check_position(OUTLET, 12.5 + 101 * METRE, 77.5, 10)

    assert refused.value.code == "OUTSIDE_RADIUS"
    assert refused.value.extra == {"distance_m": 101, "radius_m": 100}


def test_accuracy_up_to_50_m_is_accepted() -> None:
    assert attendance.check_position(OUTLET, 12.5, 77.5, 50) == 0


def test_a_rougher_reading_is_refused_even_at_the_outlet() -> None:
    with pytest.raises(AppError) as refused:
        attendance.check_position(OUTLET, 12.5, 77.5, 50.1)

    assert refused.value.code == "GPS_TOO_INACCURATE"


@pytest.mark.parametrize(
    ("worked", "required", "expected"),
    [
        (359, 480, "red"),
        (360, 480, "orange"),
        (479, 480, "orange"),
        (480, 480, "green"),
        (449, 600, "red"),
        (450, 600, "orange"),
        (599, 600, "orange"),
        (600, 600, "green"),
    ],
)
def test_colour_limits_for_8_and_10_hour_shifts(worked: int, required: int, expected: str) -> None:
    assert attendance.colour(worked, required, 75) == expected


@pytest.mark.parametrize(
    ("utc", "day"),
    [
        # India is 5 hours 30 minutes ahead of UTC.
        (datetime(2026, 3, 10, 19, 0, tzinfo=UTC), date(2026, 3, 10)),  # 12:30 AM on the 11th
        (datetime(2026, 3, 10, 23, 29, tzinfo=UTC), date(2026, 3, 10)),  # 4:59 AM on the 11th
        (datetime(2026, 3, 10, 23, 30, tzinfo=UTC), date(2026, 3, 11)),  # 5:00 AM
        (datetime(2026, 3, 31, 20, 30, tzinfo=UTC), date(2026, 3, 31)),  # 2 AM on 1 April
    ],
)
def test_the_attendance_day_starts_at_5_am_in_india(utc: datetime, day: date) -> None:
    assert clock.attendance_date(utc, "Asia/Kolkata", 5) == day


def test_temporary_cover_replaces_the_home_outlet_only_on_its_dates(
    client: TestClient, db: Session
) -> None:
    admin = admin_headers(client, db)
    employee_id = active_employee(client, admin)
    other = add_outlet(client, admin, name="Second outlet")
    detail = client.get(f"/api/v1/admin/employees/{employee_id}", headers=admin).json()
    today = date.fromisoformat(detail["today"])
    start = today + timedelta(days=2)
    response = client.post(
        f"/api/v1/admin/employees/{employee_id}/temporary-assignments",
        headers=admin,
        json={
            "outlet_id": other["id"],
            "start_date": start.isoformat(),
            "end_date": start.isoformat(),
        },
    )
    assert response.status_code == 201, response.text

    assert attendance.outlet_for(db, employee_id, start).id == other["id"]
    assert attendance.outlet_for(db, employee_id, today).id == detail["outlet_id"]
    assert attendance.outlet_for(db, employee_id, start + timedelta(days=1)).id == detail["outlet_id"]


def test_shift_comes_from_the_employee_then_the_outlet_then_the_default(
    client: TestClient, db: Session
) -> None:
    admin = admin_headers(client, db)
    default = add_shift(client, admin)
    outlets_own = add_shift(client, admin, name="10 hours", required_minutes=600)
    employees_own = add_shift(client, admin, name="6 hours", required_minutes=360)
    plain = add_outlet(client, admin)
    longer = add_outlet(client, admin, name="Longer outlet", shift_policy_id=outlets_own["id"])
    employee_id = active_employee(client, admin, outlet_id=plain["id"])
    today = clock.today(db)

    def shift(outlet: dict) -> int:
        found = attendance.shift_for(db, employee_id, today, db.get_one(Outlet, outlet["id"]))
        return found.id

    assert shift(plain) == default["id"]
    assert shift(longer) == outlets_own["id"]

    response = client.post(
        f"/api/v1/admin/employees/{employee_id}/shift-policy",
        headers=admin,
        json={"shift_policy_id": employees_own["id"], "start_date": today.isoformat()},
    )
    assert response.status_code == 200, response.text
    assert shift(longer) == employees_own["id"]
