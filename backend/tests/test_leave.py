"""Asking for leave. The clock is at 6 PM on 10 March 2026 (the `staff` fixture)."""

from datetime import date

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    AuditLog,
    EmployeeProfile,
    LeaveDay,
    LeaveRequest,
    Notification,
    SheetSyncJob,
)
from tests.helpers import (
    Staff,
    SetTime,
    add_outlet,
    approve_leave,
    check_in,
    colleague,
    leave_preview,
    request_leave,
)

LEAVES = "/api/v1/me/leaves"


def count(db: Session, model: type, *where) -> int:
    return db.scalar(select(func.count()).select_from(model).where(*where))


def test_preview_says_how_many_days_are_paid_and_unpaid(client: TestClient, staff: Staff) -> None:
    response = leave_preview(client, staff.headers, "2026-03-12", "2026-03-17")

    assert response.status_code == 200, response.text
    assert (response.json()["days"], response.json()["paid"], response.json()["unpaid"]) == (6, 4, 2)


def test_each_month_has_its_own_paid_days(client: TestClient, staff: Staff) -> None:
    preview = leave_preview(client, staff.headers, "2026-03-27", "2026-04-05").json()

    assert [(m["month"], m["requested"], m["paid"], m["unpaid"]) for m in preview["months"]] == [
        ("2026-03-01", 5, 4, 1),
        ("2026-04-01", 5, 4, 1),
    ]


def test_dates_that_cannot_be_requested(client: TestClient, staff: Staff) -> None:
    def code(start: str, end: str) -> str:
        return leave_preview(client, staff.headers, start, end).json().get("code", "OK")

    assert code("2026-03-03", "2026-03-03") == "OK"  # 7 days back
    assert code("2026-03-02", "2026-03-02") == "INVALID_DATE"
    assert code("2026-03-12", "2026-03-11") == "INVALID_DATE"
    assert code("2026-03-11", "2026-04-10") == "OK"  # 31 days
    assert code("2026-03-11", "2026-04-11") == "INVALID_DATE"


def test_no_leave_before_the_joining_date(client: TestClient, db: Session, staff: Staff) -> None:
    db.get(EmployeeProfile, staff.id).joining_date = date(2026, 3, 9)
    db.commit()

    assert leave_preview(client, staff.headers, "2026-03-08", "2026-03-09").status_code == 422
    assert leave_preview(client, staff.headers, "2026-03-09", "2026-03-09").status_code == 200


def test_no_leave_for_a_day_already_worked(client: TestClient, staff: Staff) -> None:
    assert check_in(client, staff).status_code == 201

    response = request_leave(client, staff.headers, "2026-03-10", "2026-03-12")

    assert response.status_code == 422
    assert "10 Mar 2026" in response.json()["message"]


def test_a_request_waits_for_an_admin(client: TestClient, db: Session, staff: Staff) -> None:
    response = request_leave(client, staff.headers, "2026-03-12", "2026-03-13", reason="Family")

    assert response.status_code == 201, response.text
    assert response.json()["status"] == "pending"
    assert response.json()["days"] == []
    alert = db.scalar(select(Notification).where(Notification.type == "leave_requested"))
    assert "Family" in alert.message
    assert count(db, SheetSyncJob, SheetSyncJob.tab == "Leave Requests") == 1

    mine = client.get(LEAVES, headers=staff.headers).json()
    assert mine["balance"] == {"month": "2026-03-01", "allowance": 4, "used": 0, "paid_left": 4}
    assert [item["id"] for item in mine["requests"]] == [response.json()["id"]]


def test_overlapping_requests_are_refused(client: TestClient, db: Session, staff: Staff) -> None:
    assert request_leave(client, staff.headers, "2026-03-12", "2026-03-14").status_code == 201

    response = request_leave(client, staff.headers, "2026-03-14", "2026-03-15")

    assert response.status_code == 409
    assert response.json()["code"] == "LEAVE_OVERLAP"
    assert count(db, LeaveRequest) == 1
    assert request_leave(client, staff.headers, "2026-03-15", "2026-03-15").status_code == 201


def test_a_pending_request_can_be_cancelled_even_when_past(
    client: TestClient, staff: Staff
) -> None:
    request = request_leave(client, staff.headers, "2026-03-05", "2026-03-06").json()
    assert request["can_cancel"] is True

    response = client.post(f"{LEAVES}/{request['id']}/cancel", headers=staff.headers)

    assert response.status_code == 200, response.text
    assert response.json()["status"] == "cancelled"
    again = client.post(f"{LEAVES}/{request['id']}/cancel", headers=staff.headers)
    assert again.json()["code"] == "REQUEST_NOT_PENDING"
    assert request_leave(client, staff.headers, "2026-03-05", "2026-03-06").status_code == 201


def test_nobody_can_cancel_someone_elses_request(client: TestClient, staff: Staff) -> None:
    request = request_leave(client, staff.headers, "2026-03-12", "2026-03-12").json()
    _, theirs = colleague(client, staff.admin, staff.outlet_id, "+919000000003")

    response = client.post(f"{LEAVES}/{request['id']}/cancel", headers=theirs)

    assert response.status_code == 404
    assert client.get(LEAVES, headers=theirs).json()["requests"] == []


def test_leave_routes_are_for_employees(client: TestClient, staff: Staff) -> None:
    assert client.get(LEAVES, headers=staff.admin).status_code == 403
    assert client.get(LEAVES).status_code == 401


def approved(client: TestClient, staff: Staff, start: str, end: str, headers=None) -> dict:
    """A request made and approved."""
    request = request_leave(client, headers or staff.headers, start, end).json()
    response = approve_leave(client, staff.admin, request["id"])
    assert response.status_code == 200, response.text
    return response.json()


def paid_days(client: TestClient, staff: Staff) -> dict[str, bool]:
    """Every approved day of the employee, and whether it is paid."""
    requests = client.get(LEAVES, headers=staff.headers).json()["requests"]
    return dict(sorted((day["date"], day["is_paid"]) for item in requests for day in item["days"]))


def test_the_fifth_leave_day_in_a_month_is_unpaid(
    client: TestClient, db: Session, staff: Staff
) -> None:
    decided = approved(client, staff, "2026-03-12", "2026-03-16")

    assert (decided["status"], decided["paid"], decided["unpaid"]) == ("approved", 4, 1)
    assert list(paid_days(client, staff).values()) == [True, True, True, True, False]
    alert = db.scalar(select(Notification).where(Notification.type == "leave_approved"))
    assert alert.recipient_id == staff.id
    assert count(db, AuditLog, AuditLog.action == "leave_approved") == 1
    balance = client.get(LEAVES, headers=staff.headers).json()["balance"]
    assert (balance["used"], balance["paid_left"]) == (5, 0)


def test_leave_across_two_months_counts_in_each(client: TestClient, staff: Staff) -> None:
    approved(client, staff, "2026-03-27", "2026-04-05")

    paid = paid_days(client, staff)

    assert [day for day, is_paid in paid.items() if not is_paid] == ["2026-03-31", "2026-04-05"]


def test_the_earliest_dates_of_the_month_are_the_paid_ones(
    client: TestClient, staff: Staff
) -> None:
    approved(client, staff, "2026-03-20", "2026-03-23")
    preview = leave_preview(client, staff.headers, "2026-03-12", "2026-03-12").json()
    assert (preview["paid"], preview["unpaid"]) == (0, 1)

    approved(client, staff, "2026-03-12", "2026-03-12")

    paid = paid_days(client, staff)
    assert paid["2026-03-12"] is True
    assert paid["2026-03-23"] is False


def test_working_a_leave_day_makes_a_later_unpaid_day_paid(
    client: TestClient, db: Session, staff: Staff, at: SetTime
) -> None:
    approved(client, staff, "2026-03-12", "2026-03-16")
    at(12, 9)

    assert check_in(client, staff).status_code == 201

    paid = paid_days(client, staff)
    assert list(paid) == ["2026-03-13", "2026-03-14", "2026-03-15", "2026-03-16"]
    assert all(paid.values())


def test_cancelling_approved_leave_before_it_starts(
    client: TestClient, db: Session, staff: Staff
) -> None:
    early = approved(client, staff, "2026-03-12", "2026-03-15")
    approved(client, staff, "2026-03-20", "2026-03-20")
    assert paid_days(client, staff)["2026-03-20"] is False

    response = client.post(f"{LEAVES}/{early['id']}/cancel", headers=staff.headers)

    assert response.status_code == 200, response.text
    assert paid_days(client, staff) == {"2026-03-20": True}
    assert count(db, Notification, Notification.type == "leave_cancelled") == 1
    assert count(db, AuditLog, AuditLog.action == "leave_cancelled") == 1


def test_leave_that_has_started_cannot_be_cancelled(client: TestClient, staff: Staff) -> None:
    started = approved(client, staff, "2026-03-10", "2026-03-11")

    response = client.post(f"{LEAVES}/{started['id']}/cancel", headers=staff.headers)

    assert response.status_code == 422
    assert response.json()["code"] == "INVALID_DATE"


def two_on_leave(client: TestClient, staff: Staff, day: str) -> list[int]:
    """Two colleagues at the outlet with approved leave that day."""
    ids = []
    for phone in ("+919000000003", "+919000000004"):
        employee_id, headers = colleague(client, staff.admin, staff.outlet_id, phone)
        approved(client, staff, day, day, headers=headers)
        ids.append(employee_id)
    return ids


def test_a_third_leave_needs_a_reason(client: TestClient, db: Session, staff: Staff) -> None:
    two_on_leave(client, staff, "2026-03-13")
    request = request_leave(client, staff.headers, "2026-03-12", "2026-03-13").json()
    listed = client.get("/api/v1/admin/leaves", headers=staff.admin).json()
    assert [(d["others_on_leave"], d["full"]) for d in listed[0]["days"]] == [(0, False), (2, True)]

    refused = approve_leave(client, staff.admin, request["id"])

    assert refused.status_code == 409
    assert refused.json()["code"] == "OUTLET_LEAVE_LIMIT"
    assert refused.json()["full_dates"] == [
        {"date": "2026-03-13", "outlet_name": "Test outlet"}
    ]
    assert count(db, LeaveDay, LeaveDay.employee_id == staff.id) == 0

    allowed = approve_leave(client, staff.admin, request["id"], override_reason="Wedding")

    assert allowed.status_code == 200, allowed.text
    assert allowed.json()["override_reason"] == "Wedding"
    entry = db.scalar(
        select(AuditLog).where(AuditLog.action == "leave_approved", AuditLog.reason == "Wedding")
    )
    assert entry is not None


def test_suspended_staff_do_not_take_a_place(client: TestClient, staff: Staff) -> None:
    first, _ = two_on_leave(client, staff, "2026-03-13")
    suspended = client.post(
        f"/api/v1/admin/employees/{first}/status",
        headers=staff.admin,
        json={"action": "suspend", "reason": "Test"},
    )
    assert suspended.status_code == 200, suspended.text

    approved(client, staff, "2026-03-13", "2026-03-13")


def test_a_rejected_request_stays_rejected(client: TestClient, db: Session, staff: Staff) -> None:
    request = request_leave(client, staff.headers, "2026-03-12", "2026-03-12").json()
    path = f"/api/v1/admin/leaves/{request['id']}/reject"

    response = client.post(path, headers=staff.admin, json={"note": "Busy day"})

    assert response.json()["status"] == "rejected"
    alert = db.scalar(select(Notification).where(Notification.type == "leave_rejected"))
    assert "Busy day" in alert.message
    assert count(db, LeaveDay) == 0
    again = approve_leave(client, staff.admin, request["id"])
    assert again.json()["code"] == "REQUEST_NOT_PENDING"
    assert request_leave(client, staff.headers, "2026-03-12", "2026-03-12").status_code == 201


def test_a_day_worked_while_waiting_is_left_out(client: TestClient, staff: Staff) -> None:
    request = request_leave(client, staff.headers, "2026-03-10", "2026-03-11").json()
    assert check_in(client, staff).status_code == 201

    decided = approve_leave(client, staff.admin, request["id"]).json()

    assert [(day["date"], day["worked"]) for day in decided["days"]] == [("2026-03-11", False)]
    assert list(paid_days(client, staff)) == ["2026-03-11"]


def test_a_transfer_moves_approved_leave_and_warns(client: TestClient, staff: Staff) -> None:
    other = add_outlet(client, staff.admin, name="Second outlet")
    for phone in ("+919000000003", "+919000000004"):
        _, headers = colleague(client, staff.admin, other["id"], phone)
        approved(client, staff, "2026-03-13", "2026-03-13", headers=headers)
    approved(client, staff, "2026-03-13", "2026-03-13")

    response = client.post(
        f"/api/v1/admin/employees/{staff.id}/transfer",
        headers=staff.admin,
        json={"outlet_id": other["id"], "start_date": "2026-03-12"},
    )

    assert response.status_code == 200, response.text
    assert response.json()["warnings"] == [
        "Second outlet now has 3 people on leave on 13 Mar 2026, over the limit of 2."
    ]
    listed = client.get("/api/v1/admin/leaves?status=approved", headers=staff.admin).json()
    mine = next(item for item in listed if item["employee_id"] == staff.id)
    assert mine["days"][0]["outlet_name"] == "Second outlet"


def test_cover_moves_leave_and_removing_it_moves_it_back(
    client: TestClient, db: Session, staff: Staff
) -> None:
    other = add_outlet(client, staff.admin, name="Second outlet")
    approved(client, staff, "2026-03-13", "2026-03-13")

    def outlet_of_the_day() -> int:
        db.expire_all()
        return db.scalar(select(LeaveDay.outlet_id).where(LeaveDay.employee_id == staff.id))

    cover = client.post(
        f"/api/v1/admin/employees/{staff.id}/temporary-assignments",
        headers=staff.admin,
        json={"outlet_id": other["id"], "start_date": "2026-03-13", "end_date": "2026-03-14"},
    )
    assert cover.status_code == 201, cover.text
    assert outlet_of_the_day() == other["id"]

    assignment = next(a for a in cover.json()["assignments"] if a["is_temporary"])
    removed = client.delete(
        f"/api/v1/admin/temporary-assignments/{assignment['id']}", headers=staff.admin
    )

    assert removed.json()["message"] == "Removed."
    assert outlet_of_the_day() == staff.outlet_id


def test_removing_cover_warns_when_the_home_outlet_is_then_over(
    client: TestClient, staff: Staff
) -> None:
    other = add_outlet(client, staff.admin, name="Second outlet")
    cover = client.post(
        f"/api/v1/admin/employees/{staff.id}/temporary-assignments",
        headers=staff.admin,
        json={"outlet_id": other["id"], "start_date": "2026-03-13", "end_date": "2026-03-13"},
    ).json()
    two_on_leave(client, staff, "2026-03-13")
    approved(client, staff, "2026-03-13", "2026-03-13")

    assignment = next(a for a in cover["assignments"] if a["is_temporary"])
    removed = client.delete(
        f"/api/v1/admin/temporary-assignments/{assignment['id']}", headers=staff.admin
    )

    assert removed.json()["warnings"] == [
        "Test outlet now has 3 people on leave on 13 Mar 2026, over the limit of 2."
    ]


def test_only_admins_decide_leave(client: TestClient, staff: Staff) -> None:
    request = request_leave(client, staff.headers, "2026-03-12", "2026-03-12").json()

    assert approve_leave(client, staff.headers, request["id"]).status_code == 403
    assert client.get("/api/v1/admin/leaves", headers=staff.headers).status_code == 403
