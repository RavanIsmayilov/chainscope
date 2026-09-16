from fastapi import APIRouter, Request

from chainscope.database import get_database

router = APIRouter(tags=["health"])


@router.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@router.get("/ready")
async def ready(request: Request) -> dict:
    database = get_database()
    await database.verify_ready()
    return {"status": "ready", "networks": sorted(request.app.state.networks.keys())}
