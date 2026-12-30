"""RetailIQ FastAPI Application Entrypoint."""
from __future__ import annotations

import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.router import api_router
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import get_logger, request_id_ctx, setup_logging
from app.core.rate_limit import RateLimitMiddleware
from app.db import models  # noqa: F401
from app.db.base import Base
from app.db.session import get_engine, session_scope
from app.services.bootstrap import bootstrap_application
from app.services.job_service import recover_stale_jobs, shutdown_executor

settings = get_settings()
setup_logging(debug=settings.debug)
logger = get_logger("retailiq.app")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    logger.info("Starting %s v%s (%s)", settings.app_name, settings.app_version, settings.environment)
    # Ensure secret key resolves cleanly at startup
    settings.resolve_secret_key()
    # Ensure schema exists for zero-config local SQLite/dev runs (PostgreSQL uses Alembic upgrade head in Docker)
    if settings.environment.lower() != "testing":
        if settings.is_sqlite:
            Base.metadata.create_all(bind=get_engine())
        else:
            # Safe fallback if tables weren't pre-migrated yet; Docker CMD runs alembic upgrade head first
            Base.metadata.create_all(bind=get_engine())
        recovered = recover_stale_jobs()
        if recovered:
            logger.info("Recovered %d interrupted background job(s).", recovered)
        with session_scope() as db:
            bootstrap_application(db)
    yield
    shutdown_executor()
    logger.info("Shutting down %s", settings.app_name)


def create_app() -> FastAPI:
    app = FastAPI(
        title="RetailIQ API",
        description=(
            "Production-oriented REST API for RetailIQ — AI-Powered Customer Segmentation (K-Means RFM) "
            "& Multi-Brand T-Shirt E-Commerce Sales Analytics Platform."
        ),
        version=settings.app_version,
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    register_exception_handlers(app)

    # CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
        expose_headers=["Content-Disposition", "X-Request-ID"],
    )

    # Proxy-aware sliding-window rate limiting
    app.add_middleware(RateLimitMiddleware)

    # Security headers & request correlation ID middleware
    @app.middleware("http")
    async def request_context_and_security_headers(request: Request, call_next):
        rid = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:16]
        token = request_id_ctx.set(rid)
        t0 = time.perf_counter()
        try:
            response = await call_next(request)
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            response.headers["X-Request-ID"] = rid
            response.headers["X-Response-Time-Ms"] = f"{elapsed_ms:.1f}"
            response.headers["X-Content-Type-Options"] = "nosniff"
            response.headers["X-Frame-Options"] = "SAMEORIGIN"
            response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
            if settings.environment.lower() == "production":
                response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
            if not request.url.path.endswith("/preview"):
                response.headers["Content-Security-Policy"] = (
                    "default-src 'self'; "
                    "script-src 'self' 'unsafe-inline' 'unsafe-eval'; "
                    "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
                    "font-src 'self' data: https://fonts.gstatic.com; "
                    "img-src 'self' data: blob:; "
                    "connect-src 'self' https: http:; "
                    "frame-src 'self' blob: data:;"
                )
            return response
        finally:
            request_id_ctx.reset(token)

    app.include_router(api_router, prefix=settings.api_prefix)

    # Optional single-container production SPA serving (when frontend dist is mounted/copied to frontend_dist_dir)
    dist_dir = Path(settings.frontend_dist_dir).resolve()
    index_file = dist_dir / "index.html"
    if index_file.is_file():
        assets_dir = dist_dir / "assets"
        if assets_dir.is_dir():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="static-assets")

        @app.get("/{full_path:path}", include_in_schema=False)
        def serve_spa(full_path: str):
            # Never shadow API or OpenAPI documentation routes
            if full_path.startswith(("api/", "docs", "redoc", "openapi.json")):
                return JSONResponse(status_code=404, content={"detail": "Not found"})
            candidate = (dist_dir / full_path).resolve()
            try:
                candidate.relative_to(dist_dir)
                if full_path and candidate.is_file():
                    return FileResponse(str(candidate))
            except ValueError:
                pass
            return FileResponse(str(index_file))
    else:
        @app.get("/", include_in_schema=False)
        def root():
            return JSONResponse(
                {
                    "name": settings.app_name,
                    "version": settings.app_version,
                    "docs": "/docs",
                    "health": f"{settings.api_prefix}/health",
                }
            )

    return app


app = create_app()
