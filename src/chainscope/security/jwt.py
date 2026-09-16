import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt

from chainscope.common.errors import AuthenticationError
from chainscope.config import Settings


def create_access_token(settings: Settings, user_id: uuid.UUID) -> str:
    now = datetime.now(UTC)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "type": "access",
        "iat": now,
        "exp": now + timedelta(seconds=settings.jwt_access_token_ttl_seconds),
        "jti": str(uuid.uuid4()),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(settings: Settings, token: str) -> uuid.UUID:
    try:
        payload = jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
    except jwt.PyJWTError as exc:
        raise AuthenticationError("invalid or expired access token") from exc
    if payload.get("type") != "access":
        raise AuthenticationError("invalid token type")
    return uuid.UUID(payload["sub"])
