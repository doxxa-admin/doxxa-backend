import logging
from secrets import compare_digest

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.config import settings

logger = logging.getLogger(__name__)

HEADER_NAME = "X-App-Backend"

# Paths that should not require the secret (interactive docs + health)
_OPEN_PATHS = {
    "/",
    "/health",
    "/docs",
    "/docs/oauth2-redirect",
    "/redoc",
    "/openapi.json",
}


class AppBackendSecretMiddleware(BaseHTTPMiddleware):
    """Reject requests that don't carry the shared `X-App-Backend` secret.

    No-op when `APP_BACKEND_SECRET` is unset/empty — useful for local dev and tests
    that don't need to exercise this layer.
    """

    async def dispatch(self, request: Request, call_next):
        expected = settings.app_backend_secret

        # Disabled when no secret configured
        if not expected:
            return await call_next(request)

        # CORS preflights never carry the secret header.
        if request.method == "OPTIONS":
            return await call_next(request)

        if request.url.path in _OPEN_PATHS:
            return await call_next(request)

        provided = request.headers.get(HEADER_NAME, "")
        if not provided or not compare_digest(provided, expected):
            return JSONResponse(
                status_code=401,
                content={"detail": "Invalid or missing app secret"},
            )

        return await call_next(request)
