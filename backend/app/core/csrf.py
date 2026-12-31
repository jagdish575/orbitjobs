import hmac
import re

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

CSRF_COOKIE = "jo_csrf"
CSRF_HEADER = "X-CSRF-Token"
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


class CSRFMiddleware(BaseHTTPMiddleware):
    """Double-submit cookie check on every state-changing request."""

    def __init__(
        self,
        app,
        exempt_paths: set[str] | None = None,
        exempt_patterns: tuple[str, ...] = (),
    ) -> None:
        super().__init__(app)
        self.exempt_paths = exempt_paths or set()
        self.exempt_patterns = tuple(re.compile(p) for p in exempt_patterns)

    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        if (
            request.method in SAFE_METHODS
            or path in self.exempt_paths
            or any(p.fullmatch(path) for p in self.exempt_patterns)
        ):
            return await call_next(request)
        cookie = request.cookies.get(CSRF_COOKIE, "")
        header = request.headers.get(CSRF_HEADER, "")
        if not cookie or not header or not hmac.compare_digest(cookie, header):
            return JSONResponse({"detail": "CSRF check failed", "code": "csrf"}, status_code=403)
        return await call_next(request)
