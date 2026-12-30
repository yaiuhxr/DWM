"""Analytics routes: overview KPIs, sales analytics, brand comparison, product analytics, filters & search."""
from __future__ import annotations

from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.routes.datasets import resolve_user_dataset
from app.core.security import get_current_user
from app.db.models import User
from app.db.session import get_db
from app.services.analytics_service import (
    AnalyticsFilters,
    get_brand_analytics,
    get_filter_options,
    get_overview_analytics,
    get_product_analytics,
    get_sales_analytics,
    global_search,
)

router = APIRouter(prefix="/analytics", tags=["Analytics"])


def _split_csv(val: Optional[str]) -> Optional[list[str]]:
    if not val:
        return None
    parts = [p.strip() for p in val.split(",") if p.strip()]
    return parts or None


def _build_filters(
    start_date: Optional[str],
    end_date: Optional[str],
    brands: Optional[str],
    states: Optional[str],
    categories: Optional[str],
    segments: Optional[str],
    platforms: Optional[str],
) -> AnalyticsFilters:
    s_dt = None
    e_dt = None
    if start_date:
        try:
            s_dt = date.fromisoformat(start_date)
        except ValueError:
            pass
    if end_date:
        try:
            e_dt = date.fromisoformat(end_date)
        except ValueError:
            pass
    return AnalyticsFilters(
        start_date=s_dt,
        end_date=e_dt,
        brands=_split_csv(brands),
        states=_split_csv(states),
        categories=_split_csv(categories),
        segments=_split_csv(segments),
        platforms=_split_csv(platforms),
    )


@router.get("/filters")
def filter_options(
    dataset_id: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ds = resolve_user_dataset(db, current_user, dataset_id)
    return {"dataset_id": ds.id, "dataset_name": ds.name, "is_synthetic": ds.is_synthetic, **get_filter_options(db, ds)}


@router.get("/overview")
def overview(
    dataset_id: Optional[str] = Query(default=None),
    start_date: Optional[str] = Query(default=None),
    end_date: Optional[str] = Query(default=None),
    brands: Optional[str] = Query(default=None),
    states: Optional[str] = Query(default=None),
    categories: Optional[str] = Query(default=None),
    segments: Optional[str] = Query(default=None),
    platforms: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ds = resolve_user_dataset(db, current_user, dataset_id)
    f = _build_filters(start_date, end_date, brands, states, categories, segments, platforms)
    return get_overview_analytics(db, ds, f)


@router.get("/sales")
def sales_analytics(
    dataset_id: Optional[str] = Query(default=None),
    start_date: Optional[str] = Query(default=None),
    end_date: Optional[str] = Query(default=None),
    brands: Optional[str] = Query(default=None),
    states: Optional[str] = Query(default=None),
    categories: Optional[str] = Query(default=None),
    segments: Optional[str] = Query(default=None),
    platforms: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ds = resolve_user_dataset(db, current_user, dataset_id)
    f = _build_filters(start_date, end_date, brands, states, categories, segments, platforms)
    return get_sales_analytics(db, ds, f)


@router.get("/brands")
def brand_analytics(
    dataset_id: Optional[str] = Query(default=None),
    start_date: Optional[str] = Query(default=None),
    end_date: Optional[str] = Query(default=None),
    brands: Optional[str] = Query(default=None),
    states: Optional[str] = Query(default=None),
    categories: Optional[str] = Query(default=None),
    segments: Optional[str] = Query(default=None),
    platforms: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ds = resolve_user_dataset(db, current_user, dataset_id)
    f = _build_filters(start_date, end_date, brands, states, categories, segments, platforms)
    return get_brand_analytics(db, ds, f)


@router.get("/products")
def product_analytics(
    dataset_id: Optional[str] = Query(default=None),
    start_date: Optional[str] = Query(default=None),
    end_date: Optional[str] = Query(default=None),
    brands: Optional[str] = Query(default=None),
    states: Optional[str] = Query(default=None),
    categories: Optional[str] = Query(default=None),
    segments: Optional[str] = Query(default=None),
    platforms: Optional[str] = Query(default=None),
    search: str = Query(default=""),
    sort_by: str = Query(default="revenue"),
    sort_dir: str = Query(default="desc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=5, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ds = resolve_user_dataset(db, current_user, dataset_id)
    f = _build_filters(start_date, end_date, brands, states, categories, segments, platforms)
    return get_product_analytics(db, ds, f, search=search, sort_by=sort_by, sort_dir=sort_dir, page=page, page_size=page_size)


@router.get("/search")
def search(
    q: str = Query(default="", min_length=1, max_length=100),
    dataset_id: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ds = resolve_user_dataset(db, current_user, dataset_id)
    return global_search(db, ds, q)
