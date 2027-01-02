"""The admin's attendance list.

The `staff` clock is 6 PM on 10 March 2026, so that is the attendance day.
"""

from datetime import UTC, datetime
from urllib.parse import parse_qs, urlsplit

import pytest
from fastapi.testclient import TestClient

from app.services import attendance_admin
from app.services.photos import CloudinaryPhotos
from tests.helpers import (
    SetTime,
    Staff,
    add_outlet,
    check_in,
    check_out,
    colleague,
)

LIST = "/api/v1/admin/attendance"
CORRECTIONS = "/api/v1/admin/corrections"


def listed(client: TestClient, staff: Staff, query: str = "") -> dict:
    response = client.get(f"{LIST}{query}", headers=staff.admin)
    assert response.status_code == 200, response.text
    return response.json()


def names(client: TestClient, staff: Staff, query: str = "") -> list[tuple[str, str]]:
    rows = listed(client, staff, query)["rows"]
    return [(row["attendance_date"], row["employee_code"]) for row in rows]


def missed_day(client: TestClient, staff: Staff, day: str, outcome: str = "approve") -> None:
    """A missed check-in and checkout, sent and decided."""
    sent = client.post(
        "/api/v1/me/corrections",
        headers=staff.headers,
        json={
            "type": "missed_checkin",
            "attendance_date": day,
            "check_in_time": "09:00",
            "check_out_time": "17:00",
            "reason": "Phone was dead",
        },
    )
    assert sent.status_code == 201, sent.text
    decided = client.post(
        f"{CORRECTIONS}/{sent.json()['id']}/{outcome}", headers=staff.admin, json={}
    )
    assert decided.status_code == 200, decided.text


def second_person(client: TestClient, staff: Staff, outlet_id: int) -> Staff:
    employee_id, headers = colleague(client, staff.admin, outlet_id, "+919000000003")
    return Staff(staff.admin, headers, employee_id, outlet_id)


def test_today_is_listed_with_what_was_recorded(
    client: TestClient, staff: Staff, at: SetTime
) -> None:
    check_in(client, staff, metres=20)
    at(10, 19)
    check_out(client, staff)

    result = listed(client, staff)

    assert (result["start"], result["end"], result["has_more"]) == (
        "2026-03-10",
        "2026-03-10",
        False,
    )
    [row] = result["rows"]
    assert (row["employee_id"], row["employee_code"], row["outlet_name"]) == (
        staff.id,
        "WF001",
        "Test outlet",
    )
    assert (row["status"], row["worked_minutes"], row["colour"]) == ("completed", 60, "red")
    assert (row["check_in_distance_m"], row["check_out_distance_m"]) == (20, 0)
    assert (row["source"], row["has_photo"], row["corrections"]) == ("app", True, [])
    assert not {"check_in_lat", "check_in_lng", "check_in_photo_id"} & row.keys()


def test_filters(client: TestClient, staff: Staff) -> None:
    other = add_outlet(client, staff.admin, name="Second outlet")
    colleague_two = second_person(client, staff, other["id"])
    check_in(client, staff)
    check_in(client, colleague_two)
    missed_day(client, staff, "2026-03-09")

    week = "?from=2026-03-04&to=2026-03-10"
    assert names(client, staff, week) == [
        ("2026-03-10", "WF001"),
        ("2026-03-10", "WF002"),
        ("2026-03-09", "WF001"),
    ]
    assert names(client, staff, "?from=2026-03-09") == [("2026-03-09", "WF001")]
    assert names(client, staff, f"{week}&outlet_id={other['id']}") == [("2026-03-10", "WF002")]
    assert names(client, staff, f"{week}&employee_id={staff.id}") == [
        ("2026-03-10", "WF001"),
        ("2026-03-09", "WF001"),
    ]
    assert names(client, staff, f"{week}&status=completed") == [("2026-03-09", "WF001")]


def test_an_open_session_past_the_cutoff_counts_as_incomplete(
    client: TestClient, staff: Staff, at: SetTime
) -> None:
    check_in(client, staff)
    day = "?from=2026-03-10"
    assert names(client, staff, f"{day}&status=open") == [("2026-03-10", "WF001")]
    assert names(client, staff, f"{day}&status=incomplete") == []
    at(11, 9)

    assert names(client, staff, f"{day}&status=open") == []
    assert names(client, staff, f"{day}&status=incomplete") == [("2026-03-10", "WF001")]
    assert listed(client, staff, day)["rows"][0]["status"] == "incomplete"


def test_a_corrected_day_says_who_approved_it_and_why(client: TestClient, staff: Staff) -> None:
    missed_day(client, staff, "2026-03-09")

    [row] = listed(client, staff, "?from=2026-03-09")["rows"]

    assert (row["source"], row["has_photo"], row["check_in_distance_m"]) == (
        "correction",
        False,
        None,
    )
    [correction] = row["corrections"]
    assert (correction["type"], correction["reason"], correction["approved_by"]) == (
        "missed_checkin",
        "Phone was dead",
        "Test Admin",
    )


def test_one_employees_request_history_includes_every_decision(
    client: TestClient, staff: Staff
) -> None:
    missed_day(client, staff, "2026-03-09")
    missed_day(client, staff, "2026-03-08", outcome="reject")

    history = client.get(f"{CORRECTIONS}?employee_id={staff.id}", headers=staff.admin).json()
    queue = client.get(CORRECTIONS, headers=staff.admin).json()

    assert sorted(item["status"] for item in history) == ["approved", "rejected"]
    assert queue == []
    nobody = client.get(f"{CORRECTIONS}?employee_id=999999", headers=staff.admin)
    assert nobody.json() == []


def test_long_lists_come_in_pages(
    client: TestClient, staff: Staff, monkeypatch: pytest.MonkeyPatch
) -> None:
    missed_day(client, staff, "2026-03-08")
    missed_day(client, staff, "2026-03-09")
    monkeypatch.setattr(attendance_admin, "PAGE_SIZE", 1)
    days = "?from=2026-03-08&to=2026-03-09"

    first = listed(client, staff, days)
    second = listed(client, staff, f"{days}&page=2")

    assert ([r["attendance_date"] for r in first["rows"]], first["has_more"]) == (
        ["2026-03-09"],
        True,
    )
    assert ([r["attendance_date"] for r in second["rows"]], second["has_more"]) == (
        ["2026-03-08"],
        False,
    )


def test_the_range_is_limited(client: TestClient, staff: Staff) -> None:
    for query in ("?from=2026-03-10&to=2026-03-09", "?from=2026-02-01&to=2026-03-04"):
        response = client.get(f"{LIST}{query}", headers=staff.admin)
        assert response.json()["code"] == "INVALID_DATE", query
    assert listed(client, staff, "?from=2026-02-01&to=2026-03-03")["rows"] == []


def test_only_admins_see_it(client: TestClient, staff: Staff) -> None:
    assert client.get(LIST, headers=staff.headers).status_code == 403
    assert client.get(LIST).status_code == 401


def test_a_photo_opens_through_a_link_that_lasts_five_minutes(
    client: TestClient, staff: Staff
) -> None:
    check_in(client, staff)
    session_id = listed(client, staff)["rows"][0]["id"]

    response = client.get(f"{LIST}/{session_id}/photo", headers=staff.admin)

    assert response.status_code == 200, response.text
    # It is 6 PM in India, which is 12:30 UTC.
    assert response.json() == {
        "url": "https://photos.test/test-photo-1",
        "face_photo_url": None,  # nothing was compared
        "expires_at": "2026-03-10T12:35:00Z",
    }
    assert client.get(f"{LIST}/{session_id}/photo", headers=staff.headers).status_code == 403


def test_a_day_without_a_photo_has_no_link(client: TestClient, staff: Staff) -> None:
    missed_day(client, staff, "2026-03-09")
    session_id = listed(client, staff, "?from=2026-03-09")["rows"][0]["id"]

    for missing in (session_id, 999999):
        response = client.get(f"{LIST}/{missing}/photo", headers=staff.admin)
        assert response.status_code == 404, missing
        assert response.json()["code"] == "NOT_FOUND"


def test_the_cloudinary_link_is_private_and_expires() -> None:
    photos = CloudinaryPhotos("cloudinary://test-key:test-secret@test-cloud")

    url = photos.link("wafflesome/attendance/abc", datetime(2026, 3, 10, 12, 35, tzinfo=UTC))

    parts = urlsplit(url)
    query = parse_qs(parts.query)
    assert (parts.scheme, parts.netloc) == ("https", "api.cloudinary.com")
    assert parts.path == "/v1_1/test-cloud/image/download"
    assert query["public_id"] == ["wafflesome/attendance/abc"]
    assert query["type"] == ["authenticated"]
    assert query["expires_at"] == ["1773146100"]
    assert query["signature"] and "test-secret" not in url
