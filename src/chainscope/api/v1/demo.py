import secrets

from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from chainscope.cli.seed import reset_demo_data
from chainscope.config import Settings, get_settings
from chainscope.security.dependencies import get_db_session

router = APIRouter(prefix="/demo", tags=["demo"], include_in_schema=False)


@router.get("/reset")
async def reset(
    authorization: str = Header(default=""),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> dict:
    """Called once a day by Vercel Cron, which only sends GET requests."""
    if not settings.demo:
        raise HTTPException(status.HTTP_404_NOT_FOUND)
    expected = f"Bearer {settings.cron_secret}"
    if not settings.cron_secret or not secrets.compare_digest(authorization.encode(), expected.encode()):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED)
    await reset_demo_data(session)
    return {"status": "reset"}
