"""Private storage for check-in and profile photos, on Cloudinary. Never logs the account or a photo."""

import io
import logging
from datetime import UTC, datetime, timedelta
from typing import Annotated, Protocol
from urllib.parse import unquote, urlsplit

import cloudinary.uploader
import cloudinary.utils
import requests
from fastapi import Depends

from app.core.config import get_settings
from app.core.errors import AppError

FOLDER = "wafflesome/attendance"
# Kept until replaced: the 45-day clean-up only looks at attendance.
PROFILE_FOLDER = "wafflesome/profile"
# Kept while the employee is checked against it: see services/face_photos.py.
FACE_FOLDER = "wafflesome/face"
# "authenticated" files can only be opened through a signed link.
DELIVERY_TYPE = "authenticated"
TIMEOUT_SECONDS = 20
# Someone is waiting to check in.
READ_TIMEOUT_SECONDS = 8
MAX_PHOTO_BYTES = 5 * 1024 * 1024
JPEG_START = b"\xff\xd8\xff"

logger = logging.getLogger(__name__)


class PhotoStore(Protocol):
    def upload(self, data: bytes, folder: str = FOLDER) -> str:
        """Save a JPEG and return the id to keep in the database."""

    def read(self, photo_id: str) -> bytes | None:
        """A saved photo, or None if it cannot be had. A failure is logged, not raised."""

    def delete(self, photo_id: str) -> bool:
        """Remove a saved photo. True once it is gone; a failure is logged, not raised."""

    def link(self, photo_id: str, expires_at: datetime) -> str:
        """A link that opens the photo until expires_at."""


def unavailable() -> AppError:
    return AppError(
        "PHOTO_UPLOAD_FAILED",
        "Photo storage is unavailable. Try again shortly, or tell your admin.",
        503,
    )


class CloudinaryPhotos:
    def __init__(self, url: str) -> None:
        # cloudinary://<api key>:<api secret>@<cloud name>
        parts = urlsplit(url)
        cloud_name = parts.netloc.rpartition("@")[2]
        if parts.scheme != "cloudinary" or not (parts.username and parts.password and cloud_name):
            logger.error("CLOUDINARY_URL is not in the cloudinary://key:secret@name form.")
            raise unavailable()
        self._account = {
            "cloud_name": cloud_name,
            "api_key": unquote(parts.username),
            "api_secret": unquote(parts.password),
        }

    def upload(self, data: bytes, folder: str = FOLDER) -> str:
        try:
            result = cloudinary.uploader.upload(
                io.BytesIO(data),
                type=DELIVERY_TYPE,
                resource_type="image",
                folder=folder,
                timeout=TIMEOUT_SECONDS,
                **self._account,
            )
        except Exception as error:
            # The message can hold request details, so only its type is logged.
            logger.warning("Photo upload failed: %s", type(error).__name__)
            raise unavailable() from None
        return result["public_id"]

    def link(self, photo_id: str, expires_at: datetime) -> str:
        # Signed here: nothing is sent to Cloudinary until the link is opened.
        return cloudinary.utils.private_download_url(
            photo_id,
            "jpg",
            resource_type="image",
            type=DELIVERY_TYPE,
            expires_at=int(expires_at.timestamp()),
            **self._account,
        )

    def read(self, photo_id: str) -> bytes | None:
        link = self.link(photo_id, datetime.now(UTC) + timedelta(minutes=1))
        try:
            response = requests.get(link, timeout=READ_TIMEOUT_SECONDS)
            response.raise_for_status()
        except requests.RequestException as error:
            # The message holds the signed link, so only its type is logged.
            logger.warning("Could not read a photo: %s", type(error).__name__)
            return None
        return response.content

    def delete(self, photo_id: str) -> bool:
        try:
            result = cloudinary.uploader.destroy(
                photo_id,
                type=DELIVERY_TYPE,
                invalidate=True,
                timeout=TIMEOUT_SECONDS,
                **self._account,
            )
        except Exception as error:
            logger.warning("Could not delete photo %s: %s", photo_id, type(error).__name__)
            return False
        # "not found" means an earlier run removed it.
        if result.get("result") not in ("ok", "not found"):
            logger.warning("Could not delete photo %s", photo_id)
            return False
        return True


def get_photo_store() -> PhotoStore:
    value = get_settings().cloudinary_url
    if value is None or not value.get_secret_value():
        raise unavailable()
    return CloudinaryPhotos(value.get_secret_value())


PhotoStoreDep = Annotated[PhotoStore, Depends(get_photo_store)]


def get_photo_store_if_set() -> PhotoStore | None:
    """For the job, which has other work to do when photo storage is not set up."""
    try:
        return get_photo_store()
    except AppError:
        return None


OptionalPhotoStoreDep = Annotated[PhotoStore | None, Depends(get_photo_store_if_set)]
