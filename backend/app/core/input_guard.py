"""Reject NUL characters before validation: PostgreSQL text columns cannot hold them."""

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

_REJECT = {
    "detail": {"code": "invalid_characters", "message": "The request contains invalid characters."}
}


class NulByteGuard(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        query = request.scope.get("query_string", b"")
        if b"%00" in query or b"\x00" in query or "\x00" in request.url.path:
            return JSONResponse(_REJECT, status_code=422)
        if request.headers.get("content-type", "").startswith("application/json"):
            body = await request.body()  # cached by Starlette for the downstream handler
            if b"\\u0000" in body or b"\x00" in body:
                return JSONResponse(_REJECT, status_code=422)
        return await call_next(request)
