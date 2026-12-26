"""Password hashing and login tokens."""

from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import Argon2Error, InvalidHashError

from app.core.config import get_jwt_secret

ACCESS_TOKEN_LIFETIME = timedelta(minutes=15)
REFRESH_TOKEN_LIFETIME = timedelta(days=7)
_ALGORITHM = "HS256"

_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    return _hasher.hash(password)


# Checked when the phone number is unknown, so both failures take about as long.
_UNUSED_HASH = hash_password("no account has this password 1")


def verify_password(password_hash: str | None, password: str) -> bool:
    try:
        _hasher.verify(password_hash or _UNUSED_HASH, password)
    except (Argon2Error, InvalidHashError):
        return False
    return password_hash is not None


def create_token(kind: str, user_id: int, token_version: int) -> str:
    """kind is "access" or "refresh"."""
    lifetime = ACCESS_TOKEN_LIFETIME if kind == "access" else REFRESH_TOKEN_LIFETIME
    now = datetime.now(UTC)
    claims = {
        "sub": str(user_id),
        "ver": token_version,
        "typ": kind,
        "iat": now,
        "exp": now + lifetime,
    }
    return jwt.encode(claims, get_jwt_secret(), algorithm=_ALGORITHM)


def read_token(token: str, kind: str) -> tuple[int, int] | None:
    """(user id, token version), or None if the token is invalid, expired or the wrong kind."""
    try:
        claims = jwt.decode(
            token,
            get_jwt_secret(),
            algorithms=[_ALGORITHM],
            options={"require": ["exp", "sub", "ver", "typ"]},
        )
        if claims["typ"] != kind:
            return None
        return int(claims["sub"]), int(claims["ver"])
    except (jwt.InvalidTokenError, ValueError, TypeError):
        return None
