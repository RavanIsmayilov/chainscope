from collections.abc import Awaitable, Callable

from starlette.requests import Request
from starlette.responses import Response

_BASE_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Strict-Transport-Security": "max-age=63072000; includeSubDomains",
}

_API_CSP = "default-src 'none'"
_DOCS_CSP = "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:"
_DOCS_PATH_PREFIXES = ("/docs", "/redoc", "/openapi.json", "/static")


async def security_headers_middleware(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    response = await call_next(request)
    for key, value in _BASE_HEADERS.items():
        response.headers[key] = value
    is_docs_path = request.url.path.startswith(_DOCS_PATH_PREFIXES)
    response.headers["Content-Security-Policy"] = _DOCS_CSP if is_docs_path else _API_CSP
    return response
