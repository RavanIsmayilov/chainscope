from fastapi import APIRouter

from chainscope.api.v1.addresses import router as addresses_router
from chainscope.api.v1.alerts import router as alerts_router
from chainscope.api.v1.analytics import router as analytics_router
from chainscope.api.v1.audit import router as audit_router
from chainscope.api.v1.auth import router as auth_router
from chainscope.api.v1.blocks import router as blocks_router
from chainscope.api.v1.demo import router as demo_router
from chainscope.api.v1.health import router as health_router
from chainscope.api.v1.investigations import router as investigations_router
from chainscope.api.v1.networks import router as networks_router
from chainscope.api.v1.risk import router as risk_router
from chainscope.api.v1.search import router as search_router
from chainscope.api.v1.transactions import router as transactions_router
from chainscope.api.v1.watchlists import router as watchlists_router
from chainscope.api.v1.webhooks import router as webhooks_router
from chainscope.api.v1.workspaces import router as workspaces_router

api_v1_router = APIRouter()
api_v1_router.include_router(health_router)
api_v1_router.include_router(auth_router)
api_v1_router.include_router(workspaces_router)
api_v1_router.include_router(networks_router)
api_v1_router.include_router(blocks_router)
api_v1_router.include_router(transactions_router)
api_v1_router.include_router(addresses_router)
api_v1_router.include_router(watchlists_router)
api_v1_router.include_router(risk_router)
api_v1_router.include_router(alerts_router)
api_v1_router.include_router(webhooks_router)
api_v1_router.include_router(investigations_router)
api_v1_router.include_router(search_router)
api_v1_router.include_router(analytics_router)
api_v1_router.include_router(audit_router)
api_v1_router.include_router(demo_router)
