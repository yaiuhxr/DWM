"""Health and readiness endpoints."""
from __future__ import annotations

from fastapi import APIRouter

from app.core.cache import analytics_cache, dataframe_cache
from app.core.config import get_settings
from app.db.session import check_db_connection

router = APIRouter(tags=["System Health"])


@router.get("/health")
def health_check():
    settings = get_settings()
    return {
        "status": "ok",
        "service": settings.app_name,
        "version": settings.app_version,
        "environment": settings.environment,
    }


@router.get("/ready")
def readiness_check():
    settings = get_settings()
    db_ok = check_db_connection()
    return {
        "status": "ready" if db_ok else "degraded",
        "database": "connected" if db_ok else "unreachable",
        "dialect": "sqlite" if settings.is_sqlite else "postgresql",
        "cache": {
            "analytics": analytics_cache.stats(),
            "dataframes": dataframe_cache.stats(),
        },
    }
