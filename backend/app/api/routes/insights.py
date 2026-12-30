"""Automated Business Insights routes."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.routes.datasets import resolve_user_dataset
from app.core.cache import analytics_cache
from app.core.security import get_current_user
from app.db.models import User
from app.db.session import get_db
from app.services.insights_service import generate_business_insights

router = APIRouter(prefix="/insights", tags=["Business Insights"])


@router.get("")
def get_insights(
    dataset_id: Optional[str] = Query(default=None),
    refresh: bool = Query(default=False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ds = resolve_user_dataset(db, current_user, dataset_id)
    if refresh:
        analytics_cache.invalidate_dataset(ds.id)
    return generate_business_insights(db, ds)
