from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from chainscope.config import Settings, get_settings
from chainscope.schemas.auth import (
    LoginRequest,
    LogoutRequest,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)
from chainscope.security.auth_service import AuthService
from chainscope.security.dependencies import get_current_user, get_db_session
from chainscope.security.rate_limit import enforce_auth_rate_limit
from chainscope.services.audit_service import AuditService

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserResponse)
async def register(
    request: Request,
    body: RegisterRequest,
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> UserResponse:
    enforce_auth_rate_limit(request)
    service = AuthService(session, settings)
    user = await service.register(body.email, body.password, body.display_name)
    await AuditService(session).record(None, user.id, "user.register", "user", str(user.id))
    return UserResponse.model_validate(user)


@router.post("/login", response_model=TokenResponse)
async def login(
    request: Request,
    body: LoginRequest,
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> TokenResponse:
    enforce_auth_rate_limit(request)
    service = AuthService(session, settings)
    user, tokens = await service.login(body.email, body.password)
    await AuditService(session).record(None, user.id, "user.login", "user", str(user.id))
    return TokenResponse(access_token=tokens.access_token, refresh_token=tokens.refresh_token)


@router.post("/refresh", response_model=TokenResponse)
async def refresh(
    body: RefreshRequest,
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> TokenResponse:
    service = AuthService(session, settings)
    tokens = await service.refresh(body.refresh_token)
    return TokenResponse(access_token=tokens.access_token, refresh_token=tokens.refresh_token)


@router.post("/logout")
async def logout(
    body: LogoutRequest,
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> dict:
    service = AuthService(session, settings)
    await service.logout(body.refresh_token)
    return {"status": "logged_out"}


@router.get("/me", response_model=UserResponse)
async def me(current_user=Depends(get_current_user)) -> UserResponse:
    return UserResponse.model_validate(current_user)
