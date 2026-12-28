"""Requests to fill in a forgotten check-in or checkout.

The `staff` clock is 6 PM on 10 March 2026, so that is the attendance day.
"""

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import AttendanceSession, AuditLog, LeaveDay, Notification, User
from tests.helpers import (
    SetTime,
    Staff,
    approve_leave,
    check_in,
    check_out,
    colleague,
    request_leave,
)

MINE = "/api/v1/me/corrections"
ADMIN = "/api/v1/admin/corrections"


def missed_checkin(client: TestClient, staff: Staff, day: str, arrived: str, left=None):
    return client.post(
        MINE,
        headers=staff.headers,
        json={
            "type": "missed_checkin",
            "attendance_date": day,
            "check_in_time": arrived,
            "check_out_time": left,
            "reason": "Phone was dead",
        },
    )


def missed_checkout(client: TestClient, staff: Staff, day: str, left: str):
    return client.post(
        MINE,
        headers=staff.headers,
        json={
            "type": "missed_checkout",
            "attendance_date": day,
            "check_out_time": left,
            "reason": "Forgot",
        },
    )


def decide(client: TestClient, staff: Staff, request_id: int, outcome: str, **body: object):
    return client.post(f"{ADMIN}/{request_id}/{outcome}", headers=staff.admin, json=body)


def history(client: TestClient, staff: Staff) -> dict[str, dict]:
    records = client.get("/api/v1/me/attendance?month=2026-03", headers=staff.headers).json()
    return {record["attendance_date"]: record for record in records}


def sessions(db: Session) -> int:
    return db.scalar(select(func.count()).select_from(AttendanceSession))


def test_a_request_tells_the_admin_who_and_why(
    client: TestClient, db: Session, staff: Staff
) -> None:
    assert missed_checkin(client, staff, "2026-03-09", "09:00", "17:30").status_code == 201

    alert = db.scalars(
        select(Notification).where(Notification.type == "correction_requested")
    ).one()
    assert db.get_one(User, staff.id).full_name in alert.message
    assert "Reason: Phone was dead" in alert.message


def test_approving_a_missed_checkin_records_the_hours(
    client: TestClient, db: Session, staff: Staff
) -> None:
    sent = missed_checkin(client, staff, "2026-03-09", "09:00", "17:30")
    assert sent.status_code == 201, sent.text
    assert sent.json()["check_in_at"] == "2026-03-09T03:30:00Z"
    assert sessions(db) == 0  # nothing changes before approval
    waiting = client.get(ADMIN, headers=staff.admin).json()
    assert [(item["employee_id"], item["reason"]) for item in waiting] == [
        (staff.id, "Phone was dead")
    ]

    response = decide(client, staff, sent.json()["id"], "approve")

    assert response.status_code == 200, response.text
    day = history(client, staff)["2026-03-09"]
    assert (day["status"], day["worked_minutes"], day["overtime_minutes"]) == ("completed", 510, 30)
    record = db.scalar(select(AttendanceSession))
    assert (record.source, record.check_in_lat) == ("correction", None)
    alert = db.scalar(select(Notification).where(Notification.type == "correction_approved"))
    assert alert.recipient_id == staff.id
    entry = db.scalar(select(AuditLog).where(AuditLog.action == "correction_approved"))
    assert entry.after_data["check_in_at"] is not None


def test_approving_a_missed_checkout_recalculates_the_hours(
    client: TestClient, staff: Staff, at: SetTime
) -> None:
    assert check_in(client, staff).status_code == 201
    at(11, 3)
    sent = missed_checkout(client, staff, "2026-03-10", "02:00")
    assert sent.status_code == 201, sent.text
    # 2 AM after a 6 PM start is the next calendar day.
    assert sent.json()["check_out_at"] == "2026-03-10T20:30:00Z"

    decide(client, staff, sent.json()["id"], "approve")

    day = history(client, staff)["2026-03-10"]
    assert (day["status"], day["worked_minutes"]) == ("completed", 480)


def test_a_missed_checkout_completes_an_incomplete_day(
    client: TestClient, staff: Staff, at: SetTime
) -> None:
    check_in(client, staff)
    at(12, 9)
    sent = missed_checkout(client, staff, "2026-03-10", "23:00")
    assert sent.status_code == 201, sent.text

    decide(client, staff, sent.json()["id"], "approve")

    day = history(client, staff)["2026-03-10"]
    assert (day["status"], day["worked_minutes"]) == ("completed", 300)


def test_times_follow_the_attendance_day(client: TestClient, staff: Staff) -> None:
    overnight = missed_checkin(client, staff, "2026-03-09", "18:00", "02:00").json()
    assert overnight["check_out_at"] == "2026-03-09T20:30:00Z"

    # 1 AM is before the day starts at 5, so it is the night after the 8th.
    after_midnight = missed_checkin(client, staff, "2026-03-08", "01:00", "04:00").json()
    assert after_midnight["check_in_at"] == "2026-03-08T19:30:00Z"


def test_only_the_last_seven_days(client: TestClient, staff: Staff) -> None:
    for day in ("2026-03-02", "2026-03-11"):
        refused = missed_checkin(client, staff, day, "09:00", "17:00")
        assert refused.json()["code"] == "INVALID_DATE", day

    assert missed_checkin(client, staff, "2026-03-03", "09:00", "17:00").status_code == 201


def test_impossible_times_are_refused(client: TestClient, staff: Staff) -> None:
    for arrived, left in (("19:00", None), ("09:00", "19:00")):  # it is 6 PM
        refused = missed_checkin(client, staff, "2026-03-10", arrived, left)
        assert refused.json()["code"] == "INVALID_DATE", (arrived, left)

    no_checkout = missed_checkin(client, staff, "2026-03-09", "09:00")
    assert no_checkout.json()["code"] == "INVALID_DATE"


def test_a_request_must_match_what_was_recorded(
    client: TestClient, staff: Staff, at: SetTime
) -> None:
    assert missed_checkout(client, staff, "2026-03-09", "17:00").json()["code"] == "NO_OPEN_SESSION"
    check_in(client, staff)
    arrived = missed_checkin(client, staff, "2026-03-10", "09:00")
    assert arrived.json()["code"] == "ALREADY_CHECKED_IN"
    at(10, 19)
    assert check_out(client, staff).status_code == 200
    again = missed_checkout(client, staff, "2026-03-10", "18:00")
    assert again.json()["code"] == "NO_OPEN_SESSION"


def test_only_one_request_waits_for_a_day(client: TestClient, staff: Staff) -> None:
    missed_checkin(client, staff, "2026-03-09", "09:00", "17:00")

    second = missed_checkin(client, staff, "2026-03-09", "10:00", "17:00")

    assert second.status_code == 409
    assert second.json()["code"] == "REQUEST_ALREADY_PENDING"


def test_a_missed_checkin_today_leaves_the_day_open(
    client: TestClient, staff: Staff, at: SetTime
) -> None:
    sent = missed_checkin(client, staff, "2026-03-10", "12:00").json()

    decide(client, staff, sent["id"], "approve")

    assert history(client, staff)["2026-03-10"]["status"] == "open"
    at(10, 20)
    assert check_out(client, staff).status_code == 200
    assert history(client, staff)["2026-03-10"]["worked_minutes"] == 480


def test_approval_cannot_leave_two_days_open(
    client: TestClient, staff: Staff, at: SetTime
) -> None:
    check_in(client, staff)  # 6 PM on the 10th, never checked out
    at(11, 6)
    sent = missed_checkin(client, staff, "2026-03-11", "05:30").json()

    refused = decide(client, staff, sent["id"], "approve")

    assert refused.status_code == 409
    assert refused.json()["code"] == "ALREADY_CHECKED_IN"
    waiting = client.get(MINE, headers=staff.headers).json()
    assert waiting[0]["status"] == "pending"


def test_a_rejected_request_changes_nothing(
    client: TestClient, db: Session, staff: Staff
) -> None:
    sent = missed_checkin(client, staff, "2026-03-09", "09:00", "17:00").json()

    response = decide(client, staff, sent["id"], "reject", note="You were off")

    assert response.json()["status"] == "rejected"
    assert sessions(db) == 0
    alert = db.scalar(select(Notification).where(Notification.type == "correction_rejected"))
    assert "You were off" in alert.message
    assert decide(client, staff, sent["id"], "approve").json()["code"] == "REQUEST_NOT_PENDING"
    assert missed_checkin(client, staff, "2026-03-09", "09:00", "17:00").status_code == 201


def test_a_missed_checkin_on_a_leave_day_returns_the_leave(
    client: TestClient, db: Session, staff: Staff
) -> None:
    leave = request_leave(client, staff.headers, "2026-03-09", "2026-03-09").json()
    assert approve_leave(client, staff.admin, leave["id"]).status_code == 200
    sent = missed_checkin(client, staff, "2026-03-09", "09:00", "17:00").json()

    decide(client, staff, sent["id"], "approve")

    assert db.scalar(select(func.count()).select_from(LeaveDay)) == 0


def test_requests_are_private(client: TestClient, staff: Staff) -> None:
    sent = missed_checkin(client, staff, "2026-03-09", "09:00", "17:00").json()
    _, theirs = colleague(client, staff.admin, staff.outlet_id, "+919000000003")

    assert client.get(MINE, headers=theirs).json() == []
    assert client.get(ADMIN, headers=staff.headers).status_code == 403
    approving = client.post(f"{ADMIN}/{sent['id']}/approve", headers=staff.headers, json={})
    assert approving.status_code == 403
