from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from chainscope.common.errors import (
    AuthenticationError,
    AuthorizationError,
    ChainScopeError,
    ConflictError,
    CsvImportError,
    GraphLimitExceededError,
    NotFoundError,
    RuleConfigurationError,
    ValidationFailedError,
    WebhookDestinationError,
    WorkspaceIsolationError,
)

_STATUS_MAP: list[tuple[type[ChainScopeError], int]] = [
    (NotFoundError, status.HTTP_404_NOT_FOUND),
    (AuthenticationError, status.HTTP_401_UNAUTHORIZED),
    (WorkspaceIsolationError, status.HTTP_403_FORBIDDEN),
    (AuthorizationError, status.HTTP_403_FORBIDDEN),
    (ConflictError, status.HTTP_409_CONFLICT),
    (ValidationFailedError, status.HTTP_422_UNPROCESSABLE_CONTENT),
    (RuleConfigurationError, status.HTTP_422_UNPROCESSABLE_CONTENT),
    (CsvImportError, status.HTTP_422_UNPROCESSABLE_CONTENT),
    (GraphLimitExceededError, status.HTTP_400_BAD_REQUEST),
    (WebhookDestinationError, status.HTTP_400_BAD_REQUEST),
]


def _status_for(exc: ChainScopeError) -> int:
    for exc_type, code in _STATUS_MAP:
        if isinstance(exc, exc_type):
            return code
    return status.HTTP_400_BAD_REQUEST


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(ChainScopeError)
    async def _handle_chainscope_error(request: Request, exc: ChainScopeError) -> JSONResponse:
        request_id = getattr(request.state, "request_id", None)
        return JSONResponse(
            status_code=_status_for(exc),
            content={
                "error": {
                    "code": exc.__class__.__name__,
                    "message": str(exc),
                    "request_id": request_id,
                }
            },
        )
