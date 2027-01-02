from fastapi.testclient import TestClient

from tests.helpers import Staff, approve_leave, request_leave

ALERTS = "/api/v1/notifications"


def test_each_person_sees_their_own_alerts_newest_first(client: TestClient, staff: Staff) -> None:
    for day in ("2026-03-12", "2026-03-14"):
        leave = request_leave(client, staff.headers, day, day).json()
        approve_leave(client, staff.admin, leave["id"])

    mine = client.get(ALERTS, headers=staff.headers).json()
    theirs = client.get(ALERTS, headers=staff.admin).json()

    assert [alert["type"] for alert in mine] == ["leave_approved", "leave_approved"]
    assert "14 Mar 2026" in mine[0]["message"]
    assert "leave_requested" in {alert["type"] for alert in theirs}
    assert not {alert["id"] for alert in mine} & {alert["id"] for alert in theirs}


def test_marking_an_alert_read(client: TestClient, staff: Staff) -> None:
    leave = request_leave(client, staff.headers, "2026-03-12", "2026-03-12").json()
    approve_leave(client, staff.admin, leave["id"])
    alert = client.get(ALERTS, headers=staff.headers).json()[0]
    assert alert["read_at"] is None

    response = client.post(f"{ALERTS}/{alert['id']}/read", headers=staff.headers)

    assert response.status_code == 200, response.text
    first_read = response.json()["read_at"]
    assert first_read is not None
    again = client.post(f"{ALERTS}/{alert['id']}/read", headers=staff.headers)
    assert again.json()["read_at"] == first_read


def test_a_read_alert_leaves_the_list(client: TestClient, staff: Staff) -> None:
    for day in ("2026-03-12", "2026-03-14"):
        leave = request_leave(client, staff.headers, day, day).json()
        approve_leave(client, staff.admin, leave["id"])
    newest, oldest = client.get(ALERTS, headers=staff.headers).json()

    client.post(f"{ALERTS}/{newest['id']}/read", headers=staff.headers)

    assert client.get(ALERTS, headers=staff.headers).json() == [oldest]


def test_an_alert_says_what_it_is_about(client: TestClient, staff: Staff) -> None:
    leave = request_leave(client, staff.headers, "2026-03-12", "2026-03-12").json()

    alert = client.get(ALERTS, headers=staff.admin).json()[0]

    assert alert["type"] == "leave_requested"
    assert alert["data"] == {"leave_request_id": leave["id"], "employee_id": staff.id}


def test_nobody_can_read_someone_elses_alert(client: TestClient, staff: Staff) -> None:
    request_leave(client, staff.headers, "2026-03-12", "2026-03-12")
    admins = client.get(ALERTS, headers=staff.admin).json()[0]

    response = client.post(f"{ALERTS}/{admins['id']}/read", headers=staff.headers)

    assert response.status_code == 404
    assert client.get(ALERTS).status_code == 401
