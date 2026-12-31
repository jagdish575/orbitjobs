from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api import (
    admin,
    admin_auth,
    admin_console,
    alerts,
    auth,
    candidate,
    candidate_jobs,
    companies,
    email,
    employer,
    employer_jobs,
    health,
    jobs,
    me,
    media,
    public,
    resumes,
    team,
)
from app.core.config import get_settings
from app.core.csrf import CSRFMiddleware
from app.core.input_guard import NulByteGuard
from app.core.logging import configure_logging

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
}


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging()
    app = FastAPI(
        title="JobOrbit AI API",
        version="0.1.0",
        docs_url="/api/docs" if settings.ENV != "production" else None,
        openapi_url="/api/openapi.json" if settings.ENV != "production" else None,
    )
    app.add_middleware(
        CSRFMiddleware,
        exempt_paths={email.UNSUBSCRIBE_PATH},
        # The page-view beacon changes nothing a visitor owns and carries no session.
        exempt_patterns=(r"/api/jobs/[^/]+/view",),
    )
    app.add_middleware(NulByteGuard)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.FRONTEND_ORIGIN],
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Content-Type", "X-CSRF-Token"],
    )

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        for key, value in SECURITY_HEADERS.items():
            response.headers.setdefault(key, value)
        if settings.secure_cookies:
            response.headers.setdefault(
                "Strict-Transport-Security", "max-age=63072000; includeSubDomains"
            )
        return response

    for module in (
        health,
        auth,
        me,
        candidate,
        candidate_jobs,
        resumes,
        email,
        employer,
        employer_jobs,
        team,
        media,
        jobs,
        companies,
        public,
        admin,
        admin_auth,
        admin_console,
        alerts,
    ):
        app.include_router(module.router, prefix="/api")
    return app


app = create_app()
