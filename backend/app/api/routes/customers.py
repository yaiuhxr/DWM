"""Customer Intelligence & individual RFM/purchase history routes."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import asc, desc
from sqlalchemy.orm import Session

from app.api.routes.datasets import resolve_user_dataset
from app.core.exceptions import NotFoundError
from app.core.security import get_current_user
from app.db.models import CustomerCluster, SalesRecord, User
from app.db.session import get_db
from app.services.analytics_service import get_active_model, get_dataset_df

router = APIRouter(prefix="/customers", tags=["Customer Intelligence"])


@router.get("")
def list_customers(
    dataset_id: Optional[str] = Query(default=None),
    search: str = Query(default=""),
    segment: Optional[str] = Query(default=None),
    brand: Optional[str] = Query(default=None),
    state: Optional[str] = Query(default=None),
    min_spend: Optional[float] = Query(default=None, ge=0),
    max_spend: Optional[float] = Query(default=None, ge=0),
    sort_by: str = Query(default="monetary"),
    sort_dir: str = Query(default="desc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=5, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ds = resolve_user_dataset(db, current_user, dataset_id)
    model = get_active_model(db, ds.id)

    if model:
        q = db.query(CustomerCluster).filter(CustomerCluster.model_id == model.id)
        if search.strip():
            like = f"%{search.strip()}%"
            q = q.filter(
                CustomerCluster.customer_id.ilike(like)
                | CustomerCluster.city.ilike(like)
                | CustomerCluster.state.ilike(like)
                | CustomerCluster.preferred_brand.ilike(like)
            )
        if segment:
            q = q.filter(CustomerCluster.segment_name == segment)
        if brand:
            q = q.filter(CustomerCluster.preferred_brand == brand)
        if state:
            q = q.filter(CustomerCluster.state == state)
        if min_spend is not None:
            q = q.filter(CustomerCluster.monetary >= min_spend)
        if max_spend is not None:
            q = q.filter(CustomerCluster.monetary <= max_spend)

        sort_cols = {
            "monetary": CustomerCluster.monetary,
            "frequency": CustomerCluster.frequency,
            "recency_days": CustomerCluster.recency_days,
            "avg_order_value": CustomerCluster.avg_order_value,
            "total_profit": CustomerCluster.total_profit,
            "customer_id": CustomerCluster.customer_id,
        }
        col = sort_cols.get(sort_by, CustomerCluster.monetary)
        q = q.order_by(asc(col) if sort_dir.lower() == "asc" else desc(col))

        total = q.count()
        rows = q.offset((page - 1) * page_size).limit(page_size).all()
        seg_colors = {p["segment_name"]: p["color"] for p in (model.cluster_profiles or [])}

        return {
            "dataset_id": ds.id,
            "model_version": model.version,
            "has_ml_model": True,
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": max(1, (total + page_size - 1) // page_size),
            "items": [
                {
                    "customer_id": r.customer_id,
                    "cluster_id": r.cluster_id,
                    "segment_name": r.segment_name,
                    "segment_color": seg_colors.get(r.segment_name, "#64748B"),
                    "recency_days": round(r.recency_days, 1),
                    "frequency": r.frequency,
                    "monetary": round(r.monetary, 2),
                    "total_profit": round(r.total_profit, 2),
                    "avg_order_value": round(r.avg_order_value, 2),
                    "total_units": r.total_units,
                    "r_score": r.r_score,
                    "f_score": r.f_score,
                    "m_score": r.m_score,
                    "rfm_score": r.rfm_score,
                    "city": r.city,
                    "state": r.state,
                    "preferred_brand": r.preferred_brand,
                    "preferred_category": r.preferred_category,
                    "last_purchase_date": r.last_purchase_date.isoformat() if r.last_purchase_date else None,
                }
                for r in rows
            ],
        }

    # Graceful fallback when dataset exists without a trained ML model yet
    df = get_dataset_df(db, ds)
    if df.empty:
        return {"dataset_id": ds.id, "has_ml_model": False, "total": 0, "page": 1, "page_size": page_size, "total_pages": 1, "items": []}

    comp = df.loc[df["order_status"].isin(["Completed", "Partially Returned"]) & (df["net_quantity"] > 0)]
    grp = comp.groupby("customer_id", as_index=False).agg(
        frequency=("order_id", "nunique"),
        monetary=("net_revenue", "sum"),
        total_profit=("profit", "sum"),
        total_units=("net_quantity", "sum"),
        last_purchase_date=("order_date", "max"),
        city=("city", "first"),
        state=("state", "first"),
        preferred_brand=("brand_name", "first"),
        preferred_category=("tshirt_category", "first"),
    )
    if search.strip():
        ql = search.strip().lower()
        grp = grp[grp["customer_id"].str.lower().str.contains(ql) | grp["city"].str.lower().str.contains(ql)]
    if brand:
        grp = grp[grp["preferred_brand"] == brand]
    if state:
        grp = grp[grp["state"] == state]
    grp = grp.sort_values("monetary", ascending=(sort_dir.lower() == "asc"))
    total = len(grp)
    sliced = grp.iloc[(page - 1) * page_size : page * page_size]
    return {
        "dataset_id": ds.id,
        "has_ml_model": False,
        "total": int(total),
        "page": page,
        "page_size": page_size,
        "total_pages": max(1, (total + page_size - 1) // page_size),
        "items": [
            {
                "customer_id": str(r.customer_id),
                "cluster_id": None,
                "segment_name": "Unsegmented",
                "segment_color": "#64748B",
                "recency_days": None,
                "frequency": int(r.frequency),
                "monetary": round(float(r.monetary), 2),
                "total_profit": round(float(r.total_profit), 2),
                "avg_order_value": round(float(r.monetary) / max(int(r.frequency), 1), 2),
                "total_units": int(r.total_units),
                "r_score": None,
                "f_score": None,
                "m_score": None,
                "rfm_score": "—",
                "city": str(r.city),
                "state": str(r.state),
                "preferred_brand": str(r.preferred_brand),
                "preferred_category": str(r.preferred_category),
                "last_purchase_date": str(r.last_purchase_date),
            }
            for r in sliced.itertuples(index=False)
        ],
    }


@router.get("/{customer_id}")
def get_customer_profile(
    customer_id: str,
    dataset_id: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ds = resolve_user_dataset(db, current_user, dataset_id)
    records = (
        db.query(SalesRecord)
        .filter(SalesRecord.dataset_id == ds.id, SalesRecord.customer_id == customer_id)
        .order_by(SalesRecord.order_date.desc())
        .all()
    )
    if not records:
        raise NotFoundError(f"Customer '{customer_id}' not found in this dataset.")

    model = get_active_model(db, ds.id)
    cc = (
        db.query(CustomerCluster)
        .filter(CustomerCluster.model_id == model.id, CustomerCluster.customer_id == customer_id)
        .first()
        if model
        else None
    )
    seg_colors = {p["segment_name"]: p["color"] for p in (model.cluster_profiles or [])} if model else {}

    # Brand & category preference counts + monthly spend trend
    brand_totals: dict[str, float] = {}
    cat_totals: dict[str, float] = {}
    monthly_spend: dict[str, float] = {}
    total_spend = 0.0
    total_profit = 0.0
    unique_orders = set()

    for r in records:
        if r.order_status != "Cancelled":
            unique_orders.add(r.order_id)
            total_spend += r.net_revenue
            total_profit += r.profit
            brand_totals[r.brand_name] = brand_totals.get(r.brand_name, 0.0) + r.net_revenue
            cat_totals[r.tshirt_category] = cat_totals.get(r.tshirt_category, 0.0) + r.net_revenue
            mk = r.order_date.strftime("%Y-%m")
            monthly_spend[mk] = monthly_spend.get(mk, 0.0) + r.net_revenue

    return {
        "customer_id": customer_id,
        "city": records[0].city,
        "state": records[0].state,
        "customer_age": records[0].customer_age,
        "total_spend": round(total_spend, 2),
        "total_profit": round(total_profit, 2),
        "order_count": len(unique_orders),
        "avg_order_value": round(total_spend / max(len(unique_orders), 1), 2),
        "last_purchase_date": records[0].order_date.isoformat(),
        "segment": {
            "segment_name": cc.segment_name if cc else "Unsegmented",
            "color": seg_colors.get(cc.segment_name, "#64748B") if cc else "#64748B",
            "cluster_id": cc.cluster_id if cc else None,
            "recency_days": round(cc.recency_days, 1) if cc else None,
            "frequency": cc.frequency if cc else len(unique_orders),
            "monetary": round(cc.monetary, 2) if cc else round(total_spend, 2),
            "r_score": cc.r_score if cc else None,
            "f_score": cc.f_score if cc else None,
            "m_score": cc.m_score if cc else None,
            "rfm_score": cc.rfm_score if cc else "—",
            "distance_to_centroid": round(cc.distance_to_centroid, 3) if cc else None,
        },
        "preferred_brands": [
            {"brand_name": k, "spend": round(v, 2)}
            for k, v in sorted(brand_totals.items(), key=lambda x: x[1], reverse=True)
        ],
        "preferred_categories": [
            {"category": k, "spend": round(v, 2)}
            for k, v in sorted(cat_totals.items(), key=lambda x: x[1], reverse=True)
        ],
        "monthly_trend": [
            {"period": k, "spend": round(v, 2)}
            for k, v in sorted(monthly_spend.items())
        ],
        "orders": [
            {
                "order_id": r.order_id,
                "order_date": r.order_date.isoformat(),
                "product_id": r.product_id,
                "product_name": r.product_name,
                "brand_name": r.brand_name,
                "tshirt_category": r.tshirt_category,
                "colour": r.colour,
                "size": r.size,
                "quantity": r.quantity,
                "discount_pct": r.discount_pct,
                "net_revenue": r.net_revenue,
                "order_status": r.order_status,
                "payment_method": r.payment_method,
                "ecommerce_platform": r.ecommerce_platform,
                "customer_rating": r.customer_rating,
                "returned_quantity": r.returned_quantity,
            }
            for r in records[:60]
        ],
    }
