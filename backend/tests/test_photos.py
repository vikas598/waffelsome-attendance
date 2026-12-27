import logging

import cloudinary.uploader
import pytest

from app.core.errors import AppError
from app.services import photos

# Made-up account details.
URL = "cloudinary://test-key:test-secret@test-cloud"


def test_without_an_account_photo_storage_is_unavailable() -> None:
    # conftest blanks CLOUDINARY_URL, so tests can never reach a real account.
    with pytest.raises(AppError) as error:
        photos.get_photo_store()

    assert (error.value.code, error.value.status_code) == ("PHOTO_UPLOAD_FAILED", 503)


def test_a_malformed_account_url_is_unavailable() -> None:
    with pytest.raises(AppError):
        photos.CloudinaryPhotos("https://test-cloud")


def test_an_upload_is_private(monkeypatch: pytest.MonkeyPatch) -> None:
    sent: dict = {}

    def fake(file, **options):
        sent.update(options, data=file.read())
        return {"public_id": "wafflesome/attendance/abc"}

    monkeypatch.setattr(cloudinary.uploader, "upload", fake)

    assert photos.CloudinaryPhotos(URL).upload(b"jpeg") == "wafflesome/attendance/abc"
    assert sent["type"] == "authenticated"
    assert sent["data"] == b"jpeg"
    assert (sent["cloud_name"], sent["api_key"], sent["api_secret"]) == (
        "test-cloud",
        "test-key",
        "test-secret",
    )


def test_a_failed_upload_hides_the_details(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    def fake(file, **options):
        raise RuntimeError(f"bad request with {options['api_secret']}")

    monkeypatch.setattr(cloudinary.uploader, "upload", fake)

    with caplog.at_level(logging.WARNING), pytest.raises(AppError) as error:
        photos.CloudinaryPhotos(URL).upload(b"jpeg")

    assert error.value.code == "PHOTO_UPLOAD_FAILED"
    assert "test-secret" not in caplog.text + error.value.message


def test_a_failed_delete_is_logged_and_not_raised(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    def fake(photo_id, **options):
        raise RuntimeError("no network")

    monkeypatch.setattr(cloudinary.uploader, "destroy", fake)

    with caplog.at_level(logging.WARNING):
        photos.CloudinaryPhotos(URL).delete("wafflesome/attendance/abc")

    assert "wafflesome/attendance/abc" in caplog.text
