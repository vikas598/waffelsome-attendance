"""Field rules shared by several requests."""

import re
from typing import Annotated

from pydantic import AfterValidator, BaseModel, Field, StringConstraints

PASSWORD_MAX_LENGTH = 128


def normalize_phone(value: str) -> str:
    """Indian numbers only: 10 digits, or +91 and 10 digits. Stored as +91XXXXXXXXXX."""
    cleaned = re.sub(r"[\s-]", "", value)
    if re.fullmatch(r"[0-9]{10}", cleaned):
        return f"+91{cleaned}"
    if re.fullmatch(r"\+91[0-9]{10}", cleaned):
        return cleaned
    raise ValueError("Enter a 10-digit Indian phone number, with or without +91.")


def check_new_password(value: str) -> str:
    if (
        len(value) < 8
        or not any(char.isalpha() for char in value)
        or not any(char.isdigit() for char in value)
    ):
        raise ValueError("Use at least 8 characters, with a letter and a number.")
    return value


Phone = Annotated[str, Field(max_length=20), AfterValidator(normalize_phone)]
NewPassword = Annotated[
    str, Field(max_length=PASSWORD_MAX_LENGTH), AfterValidator(check_new_password)
]
FullName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


class Message(BaseModel):
    message: str
