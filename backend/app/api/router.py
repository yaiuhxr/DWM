"""Aggregated API v1 router."""
from __future__ import annotations

from fastapi import APIRouter

from app.api.routes import analytics, auth, customers, datasets, health, insights, jobs, ml, reports

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(datasets.router)
api_router.include_router(analytics.router)
api_router.include_router(customers.router)
api_router.include_router(ml.router)
api_router.include_router(insights.router)
api_router.include_router(reports.router)
api_router.include_router(jobs.router)
