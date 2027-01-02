"""Compares two photos of a face, with Amazon Rekognition. Never logs the keys or a photo."""

import logging
from dataclasses import dataclass
from functools import lru_cache
from typing import Annotated, Protocol

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError
from fastapi import Depends

from app.core.config import get_settings

# Someone is waiting at the door, so one short attempt.
CONNECT_SECONDS = 3
READ_SECONDS = 8
# Amazon's way of saying it found no face, or could not open the picture.
UNUSABLE = ("InvalidParameterException", "InvalidImageFormatException", "ImageTooLargeException")

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Comparison:
    # In the new photo. The approved one was looked at by an admin.
    faces: int
    # Out of 100. Means nothing unless there is exactly one face.
    similarity: float | None


class FaceMatcher(Protocol):
    def compare(self, approved: bytes, photo: bytes) -> Comparison | None:
        """How alike the faces are, or None if the service gave no answer."""


class Rekognition:
    def __init__(self, key_id: str, secret: str, region: str) -> None:
        self.client = boto3.client(
            "rekognition",
            region_name=region,
            aws_access_key_id=key_id,
            aws_secret_access_key=secret,
            config=Config(
                connect_timeout=CONNECT_SECONDS,
                read_timeout=READ_SECONDS,
                retries={"total_max_attempts": 1},
            ),
        )

    def compare(self, approved: bytes, photo: bytes) -> Comparison | None:
        try:
            answer = self.client.compare_faces(
                SourceImage={"Bytes": approved},
                TargetImage={"Bytes": photo},
                # Every face is wanted, however different: the app applies its own limit.
                SimilarityThreshold=0,
            )
        except ClientError as error:
            code = error.response.get("Error", {}).get("Code", "unknown")
            if code in UNUSABLE:
                return Comparison(0, None)
            # The message can hold account details, so only the code is logged.
            logger.warning("Face comparison refused: %s", code)
            return None
        except BotoCoreError as error:
            logger.warning("Face comparison failed: %s", type(error).__name__)
            return None
        matches = answer.get("FaceMatches", [])
        faces = len(matches) + len(answer.get("UnmatchedFaces", []))
        return Comparison(faces, matches[0]["Similarity"] if matches else None)


@lru_cache(maxsize=1)
def _rekognition(key_id: str, secret: str, region: str) -> Rekognition:
    # Building a client is slow, and one is safe to share between requests.
    return Rekognition(key_id, secret, region)


def get_face_matcher() -> FaceMatcher | None:
    """None until both keys are set, and then no check-in is compared."""
    settings = get_settings()
    # A pasted key often brings a space or a new line with it.
    key_id, secret = (
        value.get_secret_value().strip() if value else ""
        for value in (settings.aws_access_key_id, settings.aws_secret_access_key)
    )
    if not (key_id and secret):
        return None
    return _rekognition(key_id, secret, settings.aws_region)


FaceMatcherDep = Annotated[FaceMatcher | None, Depends(get_face_matcher)]
