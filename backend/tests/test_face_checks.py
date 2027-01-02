"""Comparing the check-in photo with the approved face photo. Amazon is replaced by a stand-in."""

from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
import requests
from botocore.exceptions import ConnectTimeoutError
from botocore.stub import Stubber
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.main import app
from app.models import AppSettings, AttendanceSession, AuditLog, FacePhoto, Notification
from app.services.face_match import Comparison, Rekognition, get_face_matcher
from app.services.photos import CloudinaryPhotos
from tests.helpers import JPEG, FakePhotos, SetTime, Staff, check_in, check_out

FACE = "/api/v1/me/face-photo"
ADMIN = "/api/v1/admin/attendance"
SAME = Comparison(faces=1, similarity=99.5)
OTHER = Comparison(faces=1, similarity=12.0)


class FakeMatcher:
    """Answers in turn, repeating the last. None is a service that does not answer."""

    def __init__(self, *answers: Comparison | None) -> None:
        self.answers = list(answers)
        self.calls: list[tuple[bytes, bytes]] = []

    def compare(self, approved: bytes, photo: bytes) -> Comparison | None:
        self.calls.append((approved, photo))
        return self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]


def use(*answers: Comparison | None) -> FakeMatcher:
    matcher = FakeMatcher(*answers)
    app.dependency_overrides[get_face_matcher] = lambda: matcher
    return matcher


@pytest.fixture
def staff(client: TestClient, staff: Staff) -> Staff:
    """Their outlet checks faces."""
    url = f"/api/v1/admin/outlets/{staff.outlet_id}"
    changed = client.patch(url, headers=staff.admin, json={"face_check": "on"})
    assert changed.status_code == 200, changed.text
    return staff


@pytest.fixture
def face_id(client: TestClient, staff: Staff) -> int:
    """The employee's approved face photo."""
    sent = client.put(
        FACE,
        headers=staff.headers,
        data={"consent_version": 1},
        files={"photo": ("face.jpg", JPEG + b" approved", "image/jpeg")},
    )
    assert sent.status_code == 200, sent.text
    waiting = client.get("/api/v1/admin/face-photos?show=pending", headers=staff.admin).json()
    found = waiting[0]["id"]
    client.post(f"/api/v1/admin/face-photos/{found}/approve", headers=staff.admin)
    return found


def record(db: Session) -> AttendanceSession | None:
    db.expire_all()
    return db.scalar(select(AttendanceSession))


def alerts(db: Session) -> list[str]:
    return list(
        db.scalars(select(Notification.message).where(Notification.type == "face_not_matched"))
    )


def row(client: TestClient, staff: Staff, query: str = "") -> dict:
    return client.get(f"{ADMIN}{query}", headers=staff.admin).json()["rows"][0]


def india(hour: int, minute: int = 0) -> datetime:
    return datetime(2026, 3, 10, hour, minute, tzinfo=ZoneInfo("Asia/Kolkata"))


def test_a_match_is_recorded(
    client: TestClient, db: Session, staff: Staff, face_id: int
) -> None:
    matcher = use(SAME)
    response = check_in(client, staff)
    assert response.status_code == 201, response.text
    # How sure the computer is concerns the admins only.
    assert "face" not in response.json()
    assert matcher.calls == [(JPEG + b" approved", JPEG)]
    day = record(db)
    assert (day.face_result, float(day.face_similarity), day.face_photo_id) == (
        "matched", 99.5, face_id,
    )
    assert alerts(db) == []


@pytest.mark.parametrize(
    ("mode", "answer", "told"),
    [("on", SAME, True), ("record", SAME, False), ("off", SAME, False), ("on", None, False)],
)
def test_the_employee_is_told_of_a_match_only_where_the_check_is_on(
    client: TestClient, staff: Staff, face_id: int, mode: str, answer: Comparison | None, told: bool
) -> None:
    url = f"/api/v1/admin/outlets/{staff.outlet_id}"
    client.patch(url, headers=staff.admin, json={"face_check": mode})
    use(answer)

    response = check_in(client, staff)

    assert response.status_code == 201, response.text
    assert response.json().get("face_matched", False) is told
    # Otherwise nothing is said about faces at all.
    assert ("face" in response.text) is told


def test_a_check_in_accepted_without_a_match_does_not_claim_one(
    client: TestClient, staff: Staff, face_id: int
) -> None:
    use(OTHER)
    for _ in range(2):
        assert check_in(client, staff).status_code == 422

    accepted = check_in(client, staff)
    assert accepted.status_code == 201, accepted.text
    assert "face" not in accepted.text


def test_two_more_tries_then_it_is_accepted_and_the_admins_are_told(
    client: TestClient, db: Session, staff: Staff, face_id: int, photos: FakePhotos, at: SetTime
) -> None:
    use(OTHER)
    for minute, left in ((0, 2), (3, 1)):
        at(10, 18, minute)
        refused = check_in(client, staff)
        assert refused.status_code == 422
        assert refused.json()["code"] == "FACE_NOT_MATCHED"
        assert refused.json()["tries_left"] == left
    assert record(db) is None
    assert photos.stored == {}  # a refused photo is not kept
    assert alerts(db) == []

    at(10, 18, 6)
    assert check_in(client, staff).status_code == 201
    day = record(db)
    assert day.face_result == "not_matched"
    assert day.check_in_at == india(18)  # retakes cost no minutes
    assert len(alerts(db)) == 1
    assert "Test Employee" in alerts(db)[0]
    told = db.scalar(select(Notification).where(Notification.type == "face_not_matched"))
    # Tapping the alert opens this day.
    assert (told.data["employee_id"], told.data["date"]) == (staff.id, "2026-03-10")


def test_a_match_after_a_mismatch_counts_from_the_first_try(
    client: TestClient, db: Session, staff: Staff, face_id: int, at: SetTime
) -> None:
    use(OTHER, SAME)
    check_in(client, staff)
    at(10, 18, 5)
    assert check_in(client, staff).status_code == 201
    assert record(db).face_result == "matched"
    assert record(db).check_in_at == india(18)
    assert alerts(db) == []


def test_an_old_first_try_does_not_bring_the_arrival_forward(
    client: TestClient, db: Session, staff: Staff, face_id: int, at: SetTime
) -> None:
    """Or a friend could fail once at opening time for someone who comes hours later."""
    use(OTHER, SAME)
    check_in(client, staff)
    at(10, 20)
    assert check_in(client, staff).status_code == 201
    assert record(db).check_in_at == india(20)


@pytest.mark.parametrize(
    ("seen", "words"),
    [(Comparison(0, None), "could not see"), (Comparison(2, None), "Only you")],
)
def test_no_face_or_several_uses_a_try(
    client: TestClient, db: Session, staff: Staff, face_id: int, seen: Comparison, words: str
) -> None:
    use(seen)
    first = check_in(client, staff)
    assert (first.status_code, first.json()["tries_left"]) == (422, 2)
    assert words in first.json()["message"]
    check_in(client, staff)
    assert check_in(client, staff).status_code == 201
    assert record(db).face_result == "not_matched"
    assert record(db).face_similarity is None


def test_the_tries_start_again_the_next_day(
    client: TestClient, staff: Staff, face_id: int, at: SetTime
) -> None:
    use(OTHER)
    check_in(client, staff)
    check_in(client, staff)
    at(11, 9)
    assert check_in(client, staff).json()["tries_left"] == 2


def test_the_wrong_place_is_refused_before_the_face_is_looked_at(
    client: TestClient, staff: Staff, face_id: int
) -> None:
    matcher = use(OTHER)
    assert check_in(client, staff, metres=500).json()["code"] == "OUTSIDE_RADIUS"
    assert matcher.calls == []
    assert check_in(client, staff).json()["tries_left"] == 2


def test_the_limit_comes_from_the_settings(
    client: TestClient, db: Session, staff: Staff, face_id: int
) -> None:
    use(Comparison(1, 85.0))
    db.get_one(AppSettings, 1).face_match_pct = 90
    db.commit()
    assert check_in(client, staff).status_code == 422
    db.get_one(AppSettings, 1).face_match_pct = 85
    db.commit()
    assert check_in(client, staff).status_code == 201


def test_it_is_not_checked_when_amazon_does_not_answer(
    client: TestClient, db: Session, staff: Staff, face_id: int
) -> None:
    use(None)
    assert check_in(client, staff).status_code == 201
    assert record(db).face_result == "not_checked"
    assert alerts(db) == []


def test_it_is_not_checked_when_the_approved_photo_cannot_be_read(
    client: TestClient, db: Session, staff: Staff, face_id: int, photos: FakePhotos
) -> None:
    matcher = use(SAME)
    photos.faces.clear()
    assert check_in(client, staff).status_code == 201
    assert record(db).face_result == "not_checked"
    assert matcher.calls == []


def test_it_is_not_checked_without_an_approved_photo(
    client: TestClient, db: Session, staff: Staff
) -> None:
    matcher = use(SAME)
    assert check_in(client, staff).status_code == 201
    assert record(db).face_result == "not_checked"
    assert record(db).face_photo_id is None
    assert matcher.calls == []


def test_nothing_is_checked_or_shown_until_amazon_is_set_up(
    client: TestClient, db: Session, staff: Staff, face_id: int
) -> None:
    assert check_in(client, staff).status_code == 201
    assert record(db).face_result is None
    assert row(client, staff)["face"] is None


# What the admin sees and decides


def not_matched(client: TestClient, staff: Staff) -> int:
    use(OTHER)
    for _ in range(3):
        response = check_in(client, staff)
    assert response.status_code == 201, response.text
    return row(client, staff)["id"]


def review(client: TestClient, headers: dict[str, str], day_id: int, same: object = True):
    return client.post(f"{ADMIN}/{day_id}/face-review", headers=headers, json={"same_person": same})


def test_the_admin_sees_both_photos_and_says_who_it_is(
    client: TestClient, db: Session, staff: Staff, face_id: int
) -> None:
    day_id = not_matched(client, staff)
    face = row(client, staff, "?face=to_review")["face"]
    assert (face["result"], face["similarity"], face["same_person"]) == ("not_matched", 12.0, None)
    links = client.get(f"{ADMIN}/{day_id}/photo", headers=staff.admin).json()
    assert links["url"].endswith("test-photo-1")
    assert links["face_photo_url"].endswith("test-face-1")

    before = row(client, staff)
    response = review(client, staff.admin, day_id, False)
    assert response.status_code == 200, response.text
    assert response.json()["message"]  # the app reads every answer as JSON
    after = row(client, staff)
    assert after["face"]["same_person"] is False
    assert after["face"]["reviewed_by"] == "Test Admin"
    # Nothing but the face check changed.
    assert {**after, "face": None} == {**before, "face": None}
    assert client.get(f"{ADMIN}?face=to_review", headers=staff.admin).json()["rows"] == []
    assert len(client.get(f"{ADMIN}?face=not_matched", headers=staff.admin).json()["rows"]) == 1
    entry = db.scalar(select(AuditLog).where(AuditLog.action == "face_reviewed"))
    assert entry.after_data["same_person"] is False
    assert entry.entity_id == day_id

    # A wrong tap can be put right.
    assert review(client, staff.admin, day_id, True).status_code == 200
    assert row(client, staff)["face"]["same_person"] is True


def test_a_replaced_face_photo_is_no_longer_shown(
    client: TestClient, db: Session, staff: Staff, face_id: int
) -> None:
    day_id = not_matched(client, staff)
    client.post(
        f"/api/v1/admin/face-photos/{face_id}/reject", headers=staff.admin, json={"reason": "Old"}
    )
    links = client.get(f"{ADMIN}/{day_id}/photo", headers=staff.admin).json()
    assert links["face_photo_url"] is None
    assert db.get_one(FacePhoto, face_id).photo_id is None


def test_only_a_compared_day_can_be_reviewed(
    client: TestClient, staff: Staff, at: SetTime
) -> None:
    use(SAME)
    check_in(client, staff)  # no approved photo, so nothing was compared
    day_id = row(client, staff)["id"]
    assert row(client, staff, "?face=not_checked")["id"] == day_id
    assert review(client, staff.admin, day_id).status_code == 404
    assert review(client, staff.admin, 999_999).status_code == 404


def test_an_employee_cannot_review(
    client: TestClient, staff: Staff, face_id: int, at: SetTime
) -> None:
    day_id = not_matched(client, staff)
    assert review(client, staff.headers, day_id).status_code == 403
    assert review(client, {}, day_id).status_code == 401
    at(11, 1)
    assert check_out(client, staff).status_code == 200  # the day goes on as usual


# The real client, with Amazon's answers made up


def stubbed() -> tuple[Rekognition, Stubber]:
    matcher = Rekognition("test-key", "test-secret", "ap-south-1")
    return matcher, Stubber(matcher.client)


def test_amazon_is_sent_both_photos_and_its_answer_is_read() -> None:
    matcher, stub = stubbed()
    stub.add_response(
        "compare_faces",
        {"FaceMatches": [{"Similarity": 97.25}], "UnmatchedFaces": []},
        {
            "SourceImage": {"Bytes": b"approved"},
            "TargetImage": {"Bytes": b"today"},
            "SimilarityThreshold": 0,
        },
    )
    stub.add_response(
        "compare_faces", {"FaceMatches": [{"Similarity": 97.0}], "UnmatchedFaces": [{}]}
    )
    with stub:
        assert matcher.compare(b"approved", b"today") == Comparison(1, 97.25)
        assert matcher.compare(b"approved", b"today").faces == 2


@pytest.mark.parametrize(
    "code",
    ["InvalidParameterException", "InvalidImageFormatException", "ImageTooLargeException"],
)
def test_a_photo_amazon_cannot_use_has_no_face(code: str) -> None:
    """Or a broken file would be a way round the check."""
    matcher, stub = stubbed()
    stub.add_client_error("compare_faces", code)
    with stub:
        assert matcher.compare(b"approved", b"today") == Comparison(0, None)


@pytest.mark.parametrize("code", ["ThrottlingException", "AccessDeniedException"])
def test_a_refusal_by_amazon_is_no_answer(code: str, caplog: pytest.LogCaptureFixture) -> None:
    matcher, stub = stubbed()
    stub.add_client_error("compare_faces", code, service_message="private detail")
    with stub:
        assert matcher.compare(b"approved", b"today") is None
    assert code in caplog.text
    assert "private detail" not in caplog.text


def test_no_connection_is_no_answer(monkeypatch: pytest.MonkeyPatch) -> None:
    matcher, _ = stubbed()

    def fail(**_: object) -> None:
        raise ConnectTimeoutError(endpoint_url="https://example.test")

    monkeypatch.setattr(matcher.client, "compare_faces", fail)
    assert matcher.compare(b"approved", b"today") is None


def test_both_keys_are_needed(monkeypatch: pytest.MonkeyPatch) -> None:
    assert get_face_matcher() is None
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "test-key")
    get_settings.cache_clear()
    assert get_face_matcher() is None
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "test-secret")
    get_settings.cache_clear()
    assert get_face_matcher() is not None
    monkeypatch.undo()
    get_settings.cache_clear()


# Reading the approved photo back from storage


class Reply:
    def __init__(self, status: int) -> None:
        self.status_code, self.content = status, b"picture"

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise requests.HTTPError("404 for https://private-link.test")


def read_photo(monkeypatch: pytest.MonkeyPatch, get: object) -> bytes | None:
    monkeypatch.setattr(requests, "get", get)
    return CloudinaryPhotos("cloudinary://key:secret@test-cloud").read("wafflesome/face/one")


def test_a_stored_photo_is_read_through_a_signed_link(monkeypatch: pytest.MonkeyPatch) -> None:
    asked: list[tuple[str, object]] = []

    def get(url: str, timeout: object) -> Reply:
        asked.append((url, timeout))
        return Reply(200)

    assert read_photo(monkeypatch, get) == b"picture"
    ((url, timeout),) = asked
    assert "signature=" in url
    assert timeout


@pytest.mark.parametrize("down", [True, False])
def test_a_photo_that_cannot_be_read_is_not_an_error(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, down: bool
) -> None:
    def get(url: str, timeout: object) -> Reply:
        if down:
            raise requests.ConnectTimeout(f"could not reach {url}")
        return Reply(404)

    assert read_photo(monkeypatch, get) is None
    # The link opens the photo, so it must stay out of the log.
    assert "https://" not in caplog.text
