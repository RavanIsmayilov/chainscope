from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from functools import partial
from pathlib import Path

import structlog
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.openapi.docs import get_redoc_html, get_swagger_ui_html
from fastapi.staticfiles import StaticFiles

from chainscope.api.errors import register_exception_handlers
from chainscope.api.middleware import request_id_middleware, request_size_limit_middleware
from chainscope.api.v1.router import api_v1_router
from chainscope.common.errors import ConfigurationError
from chainscope.config import get_settings
from chainscope.config.networks import load_networks
from chainscope.database import init_database
from chainscope.security.headers import security_headers_middleware

logger = structlog.get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    networks = load_networks(settings.networks_config_path)
    if not networks:
        logger.warning("no_networks_configured", path=settings.networks_config_path)
    app.state.networks = networks

    database = init_database(settings)
    await database.verify_ready()
    app.state.database = database

    logger.info("api_started", environment=settings.environment)
    yield
    await database.dispose()


_STATIC_DIR = Path(__file__).parent / "static"


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="ChainScope API",
        description=(
            "Read-only blockchain transaction analytics, address-monitoring, "
            "graph-exploration, and rule-based risk-detection platform."
        ),
        version="0.1.0",
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
    )

    if _STATIC_DIR.is_dir():
        app.mount("/static", StaticFiles(directory=str(_STATIC_DIR)), name="static")

    @app.get("/docs", include_in_schema=False)
    async def custom_swagger_ui_html() -> object:
        return get_swagger_ui_html(
            openapi_url=app.openapi_url,
            title=f"{app.title} - Swagger UI",
            swagger_js_url="/static/swagger-ui/swagger-ui-bundle.js",
            swagger_css_url="/static/swagger-ui/swagger-ui.css",
            swagger_favicon_url="/static/swagger-ui/favicon-32x32.png",
        )

    @app.get("/redoc", include_in_schema=False)
    async def custom_redoc_html() -> object:
        return get_redoc_html(
            openapi_url=app.openapi_url,
            title=f"{app.title} - ReDoc",
            redoc_js_url="/static/redoc/redoc.standalone.js",
            redoc_favicon_url="/static/swagger-ui/favicon-32x32.png",
        )

    app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.trusted_hosts)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_allow_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.middleware("http")(request_id_middleware)
    app.middleware("http")(security_headers_middleware)
    app.middleware("http")(
        partial(request_size_limit_middleware, max_body_bytes=settings.request_max_body_bytes)
    )

    register_exception_handlers(app)
    app.include_router(api_v1_router, prefix="/api/v1")

    return app


app = create_app()


def run() -> None:
    import uvicorn

    settings = get_settings()
    uvicorn.run("chainscope.api.app:app", host=settings.api_host, port=settings.api_port)
