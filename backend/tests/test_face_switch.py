"""Face checking per outlet: off, recorded without telling staff, or on. And what the trial shows."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import cli
from app.core.config import get_settings
from app.models import AttendanceSession, AuditLog, FaceTries
from app.services.face_match import Comparison
from tests.helpers import SetTime, Staff, add_outlet, check_in, colleague
from tests.test_face_checks import OTHER, SAME, alerts, face_id, record, review, row, use

__all__ = ["face_id"]  # a fixture

OUTLETS = "/api/v1/admin/outlets"
RESULTS = "/api/v1/admin/face-photos/results"


def switch(client: TestClient, staff: Staff, mode: str, outlet_id: int | None = None):
    return client.patch(
        f"{OUTLETS}/{outlet_id or staff.outlet_id}",
        headers=staff.admin,
        json={"face_check": mode},
    )


def results(client: TestClient, staff: Staff) -> dict:
    response = client.get(RESULTS, headers=staff.admin)
    assert response.status_code == 200, response.text
    return response.json()


def test_a_new_outlet_does_not_check_faces(client: TestClient, staff: Staff) -> None:
    (outlet,) = client.get(OUTLETS, headers=staff.admin).json()
    assert outlet["face_check"] == "off"


def test_the_switch_is_saved_and_logged(client: TestClient, db: Session, staff: Staff) -> None:
    assert switch(client, staff, "record").json()["face_check"] == "record"
    assert switch(client, staff, "sometimes").status_code == 422
    entry = db.scalar(select(AuditLog).where(AuditLog.action == "outlet_updated"))
    assert (entry.before_data["face_check"], entry.after_data["face_check"]) == ("off", "record")


def test_an_older_page_leaves_the_switch_alone(client: TestClient, staff: Staff) -> None:
    switch(client, staff, "on")
    url = f"{OUTLETS}/{staff.outlet_id}"
    assert client.patch(url, headers=staff.admin, json={"radius_m": 90}).json()["face_check"] == "on"


def test_off_sends_nothing_to_amazon(
    client: TestClient, db: Session, staff: Staff, face_id: int
) -> None:
    matcher = use(OTHER)
    assert check_in(client, staff).status_code == 201
    assert matcher.calls == []
    assert record(db).face_result is None


def test_record_only_changes_nothing_for_staff(
    client: TestClient, db: Session, staff: Staff, face_id: int
) -> None:
    switch(client, staff, "record")
    use(OTHER)
    response = check_in(client, staff)
    assert response.status_code == 201, response.text  # at the first try
    assert "face" not in response.text
    assert record(db).face_result == "not_matched"
    assert float(record(db).face_similarity) == 12.0
    assert alerts(db) == []
    assert db.scalars(select(FaceTries)).all() == []
    # The admin still finds it, to see how well the matching works.
    assert row(client, staff, "?face=to_review")["id"] == record(db).id


def test_the_outlet_they_are_at_decides(
    client: TestClient, db: Session, staff: Staff, face_id: int
) -> None:
    other = add_outlet(client, staff.admin, name="Other outlet", latitude=12.6)
    switch(client, staff, "on", other["id"])
    client.post(
        f"/api/v1/admin/employees/{staff.id}/any-outlet",
        headers=staff.admin,
        json={"allowed": True},
    )
    use(OTHER)
    assert check_in(client, staff, latitude=12.6).json()["code"] == "FACE_NOT_MATCHED"
    assert check_in(client, staff).status_code == 201  # their own outlet has it off
    assert record(db).face_result is None


def test_tries_made_while_it_was_on_do_not_count_after_it_is_record_only(
    client: TestClient, db: Session, staff: Staff, face_id: int, at: SetTime
) -> None:
    switch(client, staff, "on")
    use(OTHER)
    check_in(client, staff)
    switch(client, staff, "record")
    at(10, 18, 4)
    assert check_in(client, staff).status_code == 201
    assert record(db).check_in_at.minute == 34  # 6:04 PM in India is 12:34 UTC


# What the trial shows


def test_the_results_count_each_outlet_and_what_admins_said(
    client: TestClient, db: Session, staff: Staff, face_id: int, at: SetTime
) -> None:
    switch(client, staff, "record")
    for day, seen, said in (
        (10, Comparison(1, 99.0), True),
        (11, Comparison(1, 91.0), False),
        (12, Comparison(1, 70.0), True),
        (13, Comparison(1, 30.0), False),
        (14, Comparison(2, None), True),
        (15, Comparison(1, 12.0), None),
        (16, None, None),
    ):
        at(day, 9)
        use(seen)
        assert check_in(client, staff).status_code == 201
        at(day, 23, 30)  # past the cutoff, so the next day can begin
        if said is not None:
            latest = db.scalar(select(AttendanceSession.id).order_by(AttendanceSession.id.desc()))
            assert review(client, staff.admin, latest, said).status_code == 200

    body = results(client, staff)
    (outlet,) = body["outlets"]
    assert outlet == {
        "outlet_id": staff.outlet_id,
        "outlet_name": "Test outlet",
        "face_check": "record",
        "matched": 2,
        "not_matched": 4,
        "not_checked": 1,
        "to_review": 1,
        "wrongly_matched": 1,
        "wrongly_not_matched": 2,
    }
    assert body["match_pct"] == 80
    # The gap between these two is where the limit belongs.
    assert body["lowest_same"] == 70.0
    assert body["highest_different"] == 91.0
    assert body["days"] == 45


def test_results_leave_out_old_days_and_unused_outlets(
    client: TestClient, staff: Staff, face_id: int, at: SetTime
) -> None:
    add_outlet(client, staff.admin, name="Never used", latitude=12.6)
    switch(client, staff, "on")
    use(SAME)
    check_in(client, staff)
    assert [item["matched"] for item in results(client, staff)["outlets"]] == [1]
    at(30, 9, month=4)
    # It stays listed while it is switched on.
    (outlet,) = results(client, staff)["outlets"]
    assert outlet["matched"] == 0


def test_the_results_say_whether_amazon_is_set_up(client: TestClient, staff: Staff) -> None:
    assert results(client, staff)["connected"] is False
    use(SAME)
    assert results(client, staff)["connected"] is True


def test_only_admins_see_the_results(client: TestClient, staff: Staff) -> None:
    assert client.get(RESULTS, headers=staff.headers).status_code == 403


def test_the_match_level_can_be_changed(
    client: TestClient, db: Session, staff: Staff, face_id: int
) -> None:
    url = "/api/v1/admin/settings"
    assert client.patch(url, headers=staff.admin, json={"face_match_pct": 49}).status_code == 422
    assert client.patch(url, headers=staff.admin, json={"face_match_pct": 101}).status_code == 422
    assert client.patch(url, headers=staff.admin, json={"face_match_pct": 95}).status_code == 200
    switch(client, staff, "record")
    use(Comparison(1, 94.0))
    check_in(client, staff)
    assert record(db).face_result == "not_matched"


def test_a_match_can_be_looked_up_and_called_wrong(
    client: TestClient, staff: Staff, face_id: int
) -> None:
    switch(client, staff, "on")
    use(SAME)
    check_in(client, staff)
    found = row(client, staff, "?face=matched")
    assert review(client, staff.admin, found["id"], False).status_code == 200
    assert results(client, staff)["outlets"][0]["wrongly_matched"] == 1


def test_a_colleague_without_a_face_photo_is_not_checked(
    client: TestClient, staff: Staff, face_id: int
) -> None:
    switch(client, staff, "on")
    use(OTHER)
    _, headers = colleague(client, staff.admin, staff.outlet_id, "+919000000003")
    friend = Staff(staff.admin, headers, 0, staff.outlet_id)
    assert check_in(client, friend).status_code == 201


# The command that tries the key


class Answer:
    def __init__(self, answer: Comparison | None) -> None:
        self.answer = answer

    def compare(self, approved: bytes, photo: bytes) -> Comparison | None:
        return self.answer


@pytest.mark.parametrize(
    ("matcher", "code", "words"),
    [
        (None, 1, "not set"),
        (Answer(None), 1, "did not work"),
        # Amazon read the made-up picture and found no face, which only a good key gets to hear.
        (Answer(Comparison(0, None)), 0, "works"),
    ],
)
def test_the_key_can_be_tried(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture,
    matcher: Answer | None,
    code: int,
    words: str,
) -> None:
    monkeypatch.setattr(cli, "get_face_matcher", lambda: matcher)
    monkeypatch.setattr("sys.argv", ["cli", "check-face-key"])
    assert cli.main() == code
    assert words in capsys.readouterr().out


def test_spaces_around_a_pasted_key_do_not_matter(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.services.face_match import get_face_matcher

    monkeypatch.setenv("AWS_ACCESS_KEY_ID", " test-key ")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "test-secret\n")
    get_settings.cache_clear()
    try:
        keys = get_face_matcher().client._request_signer._credentials
        assert (keys.access_key, keys.secret_key) == ("test-key", "test-secret")
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()
