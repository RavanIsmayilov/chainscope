import hashlib
import secrets
import uuid
from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from chainscope.common.errors import AuthenticationError
from chainscope.common.types import utc_now
from chainscope.config import Settings
from chainscope.models.user import RefreshToken, User
from chainscope.repositories.user import UserRepository
from chainscope.security.jwt import create_access_token
from chainscope.security.password import hash_password, verify_password


def _hash_refresh_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class TokenPair:
    access_token: str
    refresh_token: str


class AuthService:
    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self._session = session
        self._settings = settings
        self._users = UserRepository(session)

    async def register(self, email: str, password: str, display_name: str) -> User:
        existing = await self._users.get_by_email(email)
        if existing is not None:
            raise AuthenticationError("email already registered")
        user = User(
            email=email.lower(),
            password_hash=hash_password(password),
            display_name=display_name,
            is_active=True,
        )
        self._session.add(user)
        await self._session.flush()
        return user

    async def login(self, email: str, password: str) -> tuple[User, TokenPair]:
        user = await self._users.get_by_email(email.lower())
        if user is None or not user.is_active or not verify_password(password, user.password_hash):
            raise AuthenticationError("invalid credentials")
        tokens = await self._issue_token_pair(user.id)
        return user, tokens

    async def _issue_token_pair(self, user_id: uuid.UUID) -> TokenPair:
        access_token = create_access_token(self._settings, user_id)
        refresh_value = secrets.token_urlsafe(48)
        now = utc_now()
        refresh_token = RefreshToken(
            user_id=user_id,
            token_hash=_hash_refresh_token(refresh_value),
            issued_at=now,
            expires_at=now + timedelta(seconds=self._settings.jwt_refresh_token_ttl_seconds),
        )
        self._session.add(refresh_token)
        await self._session.flush()
        return TokenPair(access_token=access_token, refresh_token=refresh_value)

    async def refresh(self, refresh_value: str) -> TokenPair:
        token_hash = _hash_refresh_token(refresh_value)
        record = await self._users.get_refresh_token_by_hash(token_hash)
        if record is None or record.revoked_at is not None or record.expires_at < utc_now():
            raise AuthenticationError("invalid refresh token")
        record.revoked_at = utc_now()
        new_pair = await self._issue_token_pair(record.user_id)
        latest = await self._users.get_refresh_token_by_hash(
            _hash_refresh_token(new_pair.refresh_token)
        )
        if latest is not None:
            record.replaced_by_id = latest.id
        await self._session.flush()
        return new_pair

    async def logout(self, refresh_value: str) -> None:
        token_hash = _hash_refresh_token(refresh_value)
        record = await self._users.get_refresh_token_by_hash(token_hash)
        if record is not None and record.revoked_at is None:
            record.revoked_at = utc_now()
            await self._session.flush()

    async def revoke_all_for_user(self, user_id: uuid.UUID) -> None:
        await self._users.revoke_all_refresh_tokens(user_id)
        await self._session.flush()
