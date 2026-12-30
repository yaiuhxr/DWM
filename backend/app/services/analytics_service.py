"""Comprehensive, cached e-commerce analytics service (Pandas over indexed SQL slices)."""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, asdict
from datetime import date, timedelta
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from app.core.cache import analytics_cache, dataframe_cache
from app.db.models import CustomerCluster, Dataset, MLModel, SalesRecord


@dataclass
class AnalyticsFilters:
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    brands: Optional[List[str]] = None
    states: Optional[List[str]] = None
    categories: Optional[List[str]] = None
    segments: Optional[List[str]] = None
    platforms: Optional[List[str]] = None

    def cache_key_fragment(self) -> str:
        payload = {
            "s": self.start_date.isoformat() if self.start_date else None,
            "e": self.end_date.isoformat() if self.end_date else None,
            "b": sorted(self.brands) if self.brands else None,
            "st": sorted(self.states) if self.states else None,
            "c": sorted(self.categories) if self.categories else None,
            "sg": sorted(self.segments) if self.segments else None,
            "p": sorted(self.platforms) if self.platforms else None,
        }
        return hashlib.md5(json.dumps(payload, sort_keys=True).encode()).hexdigest()[:12]

    def to_display_dict(self) -> Dict[str, Any]:
        return {
            "start_date": self.start_date.isoformat() if self.start_date else None,
            "end_date": self.end_date.isoformat() if self.end_date else None,
            "brands": self.brands or [],
            "states": self.states or [],
            "categories": self.categories or [],
            "segments": self.segments or [],
            "platforms": self.platforms or [],
        }


def get_dataset_df(db: Session, dataset: Dataset) -> pd.DataFrame:
    """Load and cache the full canonical sales DataFrame for a dataset version."""
    key = f"df:{dataset.id}:v{dataset.data_version}"

    def _load() -> pd.DataFrame:
        rows = (
            db.query(
                SalesRecord.customer_id,
                SalesRecord.customer_age,
                SalesRecord.city,
                SalesRecord.state,
                SalesRecord.order_id,
                SalesRecord.product_id,
                SalesRecord.product_name,
                SalesRecord.brand_name,
                SalesRecord.tshirt_category,
                SalesRecord.colour,
                SalesRecord.size,
                SalesRecord.quantity,
                SalesRecord.unit_price,
                SalesRecord.discount_pct,
                SalesRecord.unit_cost,
                SalesRecord.order_date,
                SalesRecord.order_status,
                SalesRecord.payment_method,
                SalesRecord.ecommerce_platform,
                SalesRecord.customer_rating,
                SalesRecord.returned_quantity,
                SalesRecord.net_quantity,
                SalesRecord.gross_sales,
                SalesRecord.discount_amount,
                SalesRecord.net_revenue,
                SalesRecord.total_cost,
                SalesRecord.profit,
            )
            .filter(SalesRecord.dataset_id == dataset.id)
            .all()
        )
        if not rows:
            return pd.DataFrame()
        cols = [
            "customer_id", "customer_age", "city", "state", "order_id", "product_id",
            "product_name", "brand_name", "tshirt_category", "colour", "size", "quantity",
            "unit_price", "discount_pct", "unit_cost", "order_date", "order_status",
            "payment_method", "ecommerce_platform", "customer_rating", "returned_quantity",
            "net_quantity", "gross_sales", "discount_amount", "net_revenue", "total_cost", "profit",
        ]
        df = pd.DataFrame(rows, columns=cols)
        df["order_date_dt"] = pd.to_datetime(df["order_date"])
        df["year"] = df["order_date_dt"].dt.year
        df["month_key"] = df["order_date_dt"].dt.strftime("%Y-%m")
        return df

    return dataframe_cache.get_or_compute(key, dataset_id=dataset.id, compute=_load)


def get_active_model(db: Session, dataset_id: str) -> Optional[MLModel]:
    return (
        db.query(MLModel)
        .filter(MLModel.dataset_id == dataset_id, MLModel.is_active.is_(True), MLModel.status == "completed")
        .order_by(MLModel.version.desc())
        .first()
    )


def get_cluster_lookup(db: Session, dataset_id: str, model_id: Optional[str]) -> Dict[str, str]:
    if not model_id:
        return {}
    key = f"cmap:{dataset_id}:{model_id}"

    def _load() -> Dict[str, str]:
        rows = (
            db.query(CustomerCluster.customer_id, CustomerCluster.segment_name)
            .filter(CustomerCluster.model_id == model_id)
            .all()
        )
        return {cid: seg for cid, seg in rows}

    return analytics_cache.get_or_compute(key, dataset_id=dataset_id, compute=_load)


def apply_filters(
    df: pd.DataFrame,
    filters: AnalyticsFilters,
    cluster_map: Optional[Dict[str, str]] = None,
) -> pd.DataFrame:
    if df.empty:
        return df
    out = df
    if filters.start_date:
        out = out.loc[out["order_date_dt"] >= pd.Timestamp(filters.start_date)]
    if filters.end_date:
        out = out.loc[out["order_date_dt"] <= pd.Timestamp(filters.end_date)]
    if filters.brands:
        out = out.loc[out["brand_name"].isin(filters.brands)]
    if filters.states:
        out = out.loc[out["state"].isin(filters.states)]
    if filters.categories:
        out = out.loc[out["tshirt_category"].isin(filters.categories)]
    if filters.platforms:
        out = out.loc[out["ecommerce_platform"].isin(filters.platforms)]
    if filters.segments and cluster_map:
        allowed_cids = {cid for cid, seg in cluster_map.items() if seg in filters.segments}
        out = out.loc[out["customer_id"].isin(allowed_cids)]
    return out


def _completed_mask(df: pd.DataFrame) -> pd.Series:
    return df["order_status"].isin(["Completed", "Partially Returned"]) & (df["net_quantity"] > 0)


def _compute_revenue_growth(
    full_df: pd.DataFrame,
    filtered_df: pd.DataFrame,
    filters: AnalyticsFilters,
) -> Tuple[float, str]:
    """Compute honest, explicitly labeled period-over-period revenue growth."""
    if filtered_df.empty:
        return 0.0, "No data in period"

    # If user selected a date range and prior equal-length window exists in dataset, compare those.
    if filters.start_date and filters.end_date:
        span_days = (filters.end_date - filters.start_date).days + 1
        prev_end = filters.start_date - timedelta(days=1)
        prev_start = prev_end - timedelta(days=span_days - 1)
        prev_df = apply_filters(
            full_df,
            AnalyticsFilters(
                start_date=prev_start,
                end_date=prev_end,
                brands=filters.brands,
                states=filters.states,
                categories=filters.categories,
                platforms=filters.platforms,
            ),
        )
        prev_rev = float(prev_df["net_revenue"].sum()) if not prev_df.empty else 0.0
        cur_rev = float(filtered_df["net_revenue"].sum())
        if prev_rev > 0:
            return round(((cur_rev - prev_rev) / prev_rev) * 100.0, 2), f"vs prior {span_days}d window"

    # Otherwise compare latest month vs previous month inside the filtered slice
    monthly = filtered_df.groupby("month_key", as_index=False)["net_revenue"].sum().sort_values("month_key")
    if len(monthly) >= 2:
        last_rev = float(monthly.iloc[-1]["net_revenue"])
        prev_rev = float(monthly.iloc[-2]["net_revenue"])
        last_m = str(monthly.iloc[-1]["month_key"])
        prev_m = str(monthly.iloc[-2]["month_key"])
        if prev_rev > 0:
            return round(((last_rev - prev_rev) / prev_rev) * 100.0, 2), f"{last_m} vs {prev_m}"
    return 0.0, "Insufficient period history"


def get_filter_options(db: Session, dataset: Dataset) -> Dict[str, Any]:
    key = f"filters:{dataset.id}:v{dataset.data_version}"
    model = get_active_model(db, dataset.id)
    model_tag = model.id if model else "none"

    def _compute() -> Dict[str, Any]:
        df = get_dataset_df(db, dataset)
        if df.empty:
            return {
                "date_min": None, "date_max": None,
                "brands": [], "states": [], "categories": [],
                "platforms": [], "segments": [], "colours": [], "sizes": [],
            }
        segments = [p["segment_name"] for p in (model.cluster_profiles or [])] if model else []
        return {
            "date_min": df["order_date_dt"].min().date().isoformat(),
            "date_max": df["order_date_dt"].max().date().isoformat(),
            "brands": sorted(df["brand_name"].dropna().unique().tolist()),
            "states": sorted(df["state"].dropna().unique().tolist()),
            "categories": sorted(df["tshirt_category"].dropna().unique().tolist()),
            "platforms": sorted(df["ecommerce_platform"].dropna().unique().tolist()),
            "colours": sorted(df["colour"].dropna().unique().tolist()),
            "sizes": [s for s in ["XS", "S", "M", "L", "XL", "XXL"] if s in set(df["size"].unique())],
            "segments": segments,
        }

    return analytics_cache.get_or_compute(f"{key}:m{model_tag}", dataset.id, _compute)


def get_overview_analytics(db: Session, dataset: Dataset, filters: AnalyticsFilters) -> Dict[str, Any]:
    model = get_active_model(db, dataset.id)
    model_tag = model.id if model else "none"
    cache_key = f"overview:{dataset.id}:v{dataset.data_version}:m{model_tag}:{filters.cache_key_fragment()}"

    def _compute() -> Dict[str, Any]:
        full_df = get_dataset_df(db, dataset)
        cmap = get_cluster_lookup(db, dataset.id, model.id if model else None)
        df = apply_filters(full_df, filters, cmap)

        if df.empty:
            return _empty_overview(dataset, filters)

        non_cancel = df.loc[df["order_status"] != "Cancelled"]
        completed = df.loc[_completed_mask(df)]

        total_revenue = float(df["net_revenue"].sum())
        total_profit = float(df["profit"].sum())
        total_customers = int(df["customer_id"].nunique())
        total_orders = int(non_cancel["order_id"].nunique())
        completed_orders = int(completed["order_id"].nunique())
        total_products_sold = int(df["net_quantity"].sum())
        total_ordered_qty = int(non_cancel["quantity"].sum())
        total_returned_qty = int(non_cancel["returned_quantity"].sum())

        aov = total_revenue / max(completed_orders, 1)
        profit_margin = (total_profit / max(total_revenue, 1e-6)) * 100.0 if total_revenue > 0 else 0.0
        return_rate = (total_returned_qty / max(total_ordered_qty, 1)) * 100.0

        cust_orders = completed.groupby("customer_id")["order_id"].nunique()
        repeat_custs = int((cust_orders >= 2).sum())
        repeat_rate = (repeat_custs / max(len(cust_orders), 1)) * 100.0

        brand_rev = df.groupby("brand_name", as_index=False).agg(
            revenue=("net_revenue", "sum"),
            profit=("profit", "sum"),
            units=("net_quantity", "sum"),
            orders=("order_id", "nunique"),
        ).sort_values("revenue", ascending=False)
        best_brand = str(brand_rev.iloc[0]["brand_name"]) if not brand_rev.empty else "N/A"
        best_brand_rev = float(brand_rev.iloc[0]["revenue"]) if not brand_rev.empty else 0.0

        rev_growth, growth_label = _compute_revenue_growth(full_df, df, filters)

        # Monthly trend (revenue vs profit)
        monthly = df.groupby("month_key", as_index=False).agg(
            revenue=("net_revenue", "sum"),
            profit=("profit", "sum"),
            orders=("order_id", "nunique"),
            units=("net_quantity", "sum"),
        ).sort_values("month_key")
        monthly_trend = [
            {
                "period": str(r.month_key),
                "revenue": round(float(r.revenue), 2),
                "profit": round(float(r.profit), 2),
                "orders": int(r.orders),
                "units": int(r.units),
            }
            for r in monthly.itertuples(index=False)
        ]

        # Daily trend (last 90 days of filtered range to keep chart crisp)
        max_dt = df["order_date_dt"].max()
        daily_slice = df.loc[df["order_date_dt"] >= max_dt - pd.Timedelta(days=89)]
        daily = daily_slice.groupby(daily_slice["order_date_dt"].dt.strftime("%Y-%m-%d"), as_index=False).agg(
            revenue=("net_revenue", "sum"),
            profit=("profit", "sum"),
            orders=("order_id", "nunique"),
            units=("net_quantity", "sum"),
        )
        daily.columns = ["period", "revenue", "profit", "orders", "units"]
        daily = daily.sort_values("period")
        daily_trend = [
            {
                "period": str(r.period),
                "revenue": round(float(r.revenue), 2),
                "profit": round(float(r.profit), 2),
                "orders": int(r.orders),
                "units": int(r.units),
            }
            for r in daily.itertuples(index=False)
        ]

        # Yearly trend
        yearly = df.groupby("year", as_index=False).agg(
            revenue=("net_revenue", "sum"),
            profit=("profit", "sum"),
            orders=("order_id", "nunique"),
            units=("net_quantity", "sum"),
        ).sort_values("year")
        yearly_trend = [
            {
                "period": str(r.year),
                "revenue": round(float(r.revenue), 2),
                "profit": round(float(r.profit), 2),
                "orders": int(r.orders),
                "units": int(r.units),
            }
            for r in yearly.itertuples(index=False)
        ]

        # Brand comparison
        brand_list = [
            {
                "brand_name": str(r.brand_name),
                "revenue": round(float(r.revenue), 2),
                "profit": round(float(r.profit), 2),
                "units": int(r.units),
                "orders": int(r.orders),
                "share_pct": round((float(r.revenue) / max(total_revenue, 1e-6)) * 100.0, 2),
            }
            for r in brand_rev.itertuples(index=False)
        ]

        # Segment distribution (filtered if customers present)
        segment_dist: List[Dict[str, Any]] = []
        if model and cmap:
            df_seg = df.copy()
            df_seg["segment_name"] = df_seg["customer_id"].map(cmap).fillna("Unsegmented")
            seg_color_map = {p["segment_name"]: p["color"] for p in (model.cluster_profiles or [])}
            seg_grp = df_seg.groupby("segment_name", as_index=False).agg(
                customers=("customer_id", "nunique"),
                revenue=("net_revenue", "sum"),
                profit=("profit", "sum"),
            ).sort_values("revenue", ascending=False)
            tot_seg_c = int(seg_grp["customers"].sum())
            segment_dist = [
                {
                    "segment_name": str(r.segment_name),
                    "customers": int(r.customers),
                    "customer_share_pct": round((int(r.customers) / max(tot_seg_c, 1)) * 100.0, 2),
                    "revenue": round(float(r.revenue), 2),
                    "revenue_share_pct": round((float(r.revenue) / max(total_revenue, 1e-6)) * 100.0, 2),
                    "profit": round(float(r.profit), 2),
                    "color": seg_color_map.get(str(r.segment_name), "#64748B"),
                }
                for r in seg_grp.itertuples(index=False)
            ]

        # Top selling products
        prod_grp = df.groupby(["product_id", "product_name", "brand_name", "tshirt_category"], as_index=False).agg(
            revenue=("net_revenue", "sum"),
            profit=("profit", "sum"),
            units=("net_quantity", "sum"),
        ).sort_values("revenue", ascending=False).head(10)
        top_products = [
            {
                "product_id": str(r.product_id),
                "product_name": str(r.product_name),
                "brand_name": str(r.brand_name),
                "tshirt_category": str(r.tshirt_category),
                "revenue": round(float(r.revenue), 2),
                "profit": round(float(r.profit), 2),
                "units": int(r.units),
            }
            for r in prod_grp.itertuples(index=False)
        ]

        # Geographic sales (by state)
        geo_grp = df.groupby("state", as_index=False).agg(
            revenue=("net_revenue", "sum"),
            profit=("profit", "sum"),
            orders=("order_id", "nunique"),
            customers=("customer_id", "nunique"),
        ).sort_values("revenue", ascending=False).head(12)
        geo_sales = [
            {
                "state": str(r.state),
                "revenue": round(float(r.revenue), 2),
                "profit": round(float(r.profit), 2),
                "orders": int(r.orders),
                "customers": int(r.customers),
                "share_pct": round((float(r.revenue) / max(total_revenue, 1e-6)) * 100.0, 2),
            }
            for r in geo_grp.itertuples(index=False)
        ]

        # Payment distribution
        pay_grp = non_cancel.groupby("payment_method", as_index=False).agg(
            orders=("order_id", "nunique"),
            revenue=("net_revenue", "sum"),
        ).sort_values("revenue", ascending=False)
        payment_dist = [
            {
                "payment_method": str(r.payment_method),
                "orders": int(r.orders),
                "revenue": round(float(r.revenue), 2),
                "share_pct": round((float(r.revenue) / max(total_revenue, 1e-6)) * 100.0, 2),
            }
            for r in pay_grp.itertuples(index=False)
        ]

        # Category performance
        cat_grp = df.groupby("tshirt_category", as_index=False).agg(
            revenue=("net_revenue", "sum"),
            profit=("profit", "sum"),
            units=("net_quantity", "sum"),
            ordered_qty=("quantity", "sum"),
            returned_qty=("returned_quantity", "sum"),
        ).sort_values("revenue", ascending=False)
        category_perf = [
            {
                "category": str(r.tshirt_category),
                "revenue": round(float(r.revenue), 2),
                "profit": round(float(r.profit), 2),
                "margin_pct": round((float(r.profit) / max(float(r.revenue), 1e-6)) * 100.0, 2) if r.revenue > 0 else 0.0,
                "units": int(r.units),
                "return_rate_pct": round((int(r.returned_qty) / max(int(r.ordered_qty), 1)) * 100.0, 2),
            }
            for r in cat_grp.itertuples(index=False)
        ]

        # Monthly customer acquisition (first-ever order month in full_df, displayed inside filtered range)
        first_seen = full_df.groupby("customer_id")["order_date_dt"].min().dt.strftime("%Y-%m").rename("acq_month")
        acq_df = df[["customer_id", "month_key"]].drop_duplicates("customer_id").copy()
        acq_df["acq_month"] = acq_df["customer_id"].map(first_seen)
        if filters.start_date:
            min_m = filters.start_date.strftime("%Y-%m")
            acq_df = acq_df.loc[acq_df["acq_month"] >= min_m]
        if filters.end_date:
            max_m = filters.end_date.strftime("%Y-%m")
            acq_df = acq_df.loc[acq_df["acq_month"] <= max_m]
        acq_grp = acq_df.groupby("acq_month", as_index=False)["customer_id"].nunique().sort_values("acq_month")
        acq_grp.columns = ["period", "new_customers"]
        cum = 0
        acquisition = []
        for r in acq_grp.itertuples(index=False):
            cum += int(r.new_customers)
            acquisition.append({"period": str(r.period), "new_customers": int(r.new_customers), "cumulative": cum})

        return {
            "dataset": {
                "id": dataset.id,
                "name": dataset.name,
                "is_synthetic": dataset.is_synthetic,
                "currency": dataset.currency,
                "row_count": len(df),
            },
            "filters_applied": filters.to_display_dict(),
            "kpis": {
                "total_revenue": round(total_revenue, 2),
                "total_profit": round(total_profit, 2),
                "profit_margin_pct": round(profit_margin, 2),
                "total_customers": total_customers,
                "total_orders": total_orders,
                "completed_orders": completed_orders,
                "average_order_value": round(aov, 2),
                "total_products_sold": total_products_sold,
                "repeat_purchase_rate_pct": round(repeat_rate, 2),
                "return_rate_pct": round(return_rate, 2),
                "best_performing_brand": best_brand,
                "best_brand_revenue": round(best_brand_rev, 2),
                "revenue_growth_pct": rev_growth,
                "revenue_growth_label": growth_label,
            },
            "trends": {
                "daily": daily_trend,
                "monthly": monthly_trend,
                "yearly": yearly_trend,
            },
            "brand_comparison": brand_list,
            "segment_distribution": segment_dist,
            "top_products": top_products,
            "geo_sales": geo_sales,
            "payment_distribution": payment_dist,
            "category_performance": category_perf,
            "customer_acquisition": acquisition,
            "has_ml_model": model is not None,
        }

    return analytics_cache.get_or_compute(cache_key, dataset.id, _compute)


def _empty_overview(dataset: Dataset, filters: AnalyticsFilters) -> Dict[str, Any]:
    return {
        "dataset": {
            "id": dataset.id,
            "name": dataset.name,
            "is_synthetic": dataset.is_synthetic,
            "currency": dataset.currency,
            "row_count": 0,
        },
        "filters_applied": filters.to_display_dict(),
        "kpis": {
            "total_revenue": 0.0, "total_profit": 0.0, "profit_margin_pct": 0.0,
            "total_customers": 0, "total_orders": 0, "completed_orders": 0,
            "average_order_value": 0.0, "total_products_sold": 0,
            "repeat_purchase_rate_pct": 0.0, "return_rate_pct": 0.0,
            "best_performing_brand": "N/A", "best_brand_revenue": 0.0,
            "revenue_growth_pct": 0.0, "revenue_growth_label": "No records",
        },
        "trends": {"daily": [], "monthly": [], "yearly": []},
        "brand_comparison": [], "segment_distribution": [], "top_products": [],
        "geo_sales": [], "payment_distribution": [], "category_performance": [],
        "customer_acquisition": [], "has_ml_model": False,
    }


def get_sales_analytics(db: Session, dataset: Dataset, filters: AnalyticsFilters) -> Dict[str, Any]:
    model = get_active_model(db, dataset.id)
    cache_key = f"sales:{dataset.id}:v{dataset.data_version}:m{model.id if model else 'none'}:{filters.cache_key_fragment()}"

    def _compute() -> Dict[str, Any]:
        full_df = get_dataset_df(db, dataset)
        cmap = get_cluster_lookup(db, dataset.id, model.id if model else None)
        df = apply_filters(full_df, filters, cmap)
        if df.empty:
            return {"summary": {}, "monthly": [], "by_platform": [], "by_status": [], "by_city": [], "by_state": [], "discount_impact": [], "weekday_pattern": []}

        non_cancel = df.loc[df["order_status"] != "Cancelled"]
        gross_sales = float(df["gross_sales"].sum())
        total_discount = float(df["discount_amount"].sum())
        total_revenue = float(df["net_revenue"].sum())
        total_cost = float(df["total_cost"].sum())
        total_profit = float(df["profit"].sum())

        monthly = df.groupby("month_key", as_index=False).agg(
            gross_sales=("gross_sales", "sum"),
            discount_amount=("discount_amount", "sum"),
            revenue=("net_revenue", "sum"),
            cost=("total_cost", "sum"),
            profit=("profit", "sum"),
            orders=("order_id", "nunique"),
            units=("net_quantity", "sum"),
            returned_qty=("returned_quantity", "sum"),
        ).sort_values("month_key")
        monthly["mom_growth_pct"] = monthly["revenue"].pct_change().fillna(0.0) * 100.0

        monthly_list = [
            {
                "period": str(r.month_key),
                "gross_sales": round(float(r.gross_sales), 2),
                "discount_amount": round(float(r.discount_amount), 2),
                "revenue": round(float(r.revenue), 2),
                "cost": round(float(r.cost), 2),
                "profit": round(float(r.profit), 2),
                "margin_pct": round((float(r.profit) / max(float(r.revenue), 1e-6)) * 100.0, 2) if r.revenue > 0 else 0.0,
                "orders": int(r.orders),
                "units": int(r.units),
                "returned_qty": int(r.returned_qty),
                "mom_growth_pct": round(float(r.mom_growth_pct), 2) if np.isfinite(r.mom_growth_pct) else 0.0,
            }
            for r in monthly.itertuples(index=False)
        ]

        plat = df.groupby("ecommerce_platform", as_index=False).agg(
            revenue=("net_revenue", "sum"),
            profit=("profit", "sum"),
            orders=("order_id", "nunique"),
            units=("net_quantity", "sum"),
            ordered_qty=("quantity", "sum"),
            returned_qty=("returned_quantity", "sum"),
        ).sort_values("revenue", ascending=False)
        by_platform = [
            {
                "platform": str(r.ecommerce_platform),
                "revenue": round(float(r.revenue), 2),
                "profit": round(float(r.profit), 2),
                "orders": int(r.orders),
                "units": int(r.units),
                "share_pct": round((float(r.revenue) / max(total_revenue, 1e-6)) * 100.0, 2),
                "return_rate_pct": round((int(r.returned_qty) / max(int(r.ordered_qty), 1)) * 100.0, 2),
            }
            for r in plat.itertuples(index=False)
        ]

        status_grp = df.groupby("order_status", as_index=False).agg(
            line_items=("order_id", "count"),
            orders=("order_id", "nunique"),
            revenue=("net_revenue", "sum"),
        ).sort_values("orders", ascending=False)
        by_status = [
            {
                "status": str(r.order_status),
                "line_items": int(r.line_items),
                "orders": int(r.orders),
                "revenue": round(float(r.revenue), 2),
            }
            for r in status_grp.itertuples(index=False)
        ]

        city_grp = df.groupby(["city", "state"], as_index=False).agg(
            revenue=("net_revenue", "sum"),
            profit=("profit", "sum"),
            orders=("order_id", "nunique"),
            customers=("customer_id", "nunique"),
        ).sort_values("revenue", ascending=False).head(15)
        by_city = [
            {
                "city": str(r.city),
                "state": str(r.state),
                "revenue": round(float(r.revenue), 2),
                "profit": round(float(r.profit), 2),
                "orders": int(r.orders),
                "customers": int(r.customers),
            }
            for r in city_grp.itertuples(index=False)
        ]

        state_grp = df.groupby("state", as_index=False).agg(
            revenue=("net_revenue", "sum"),
            profit=("profit", "sum"),
            orders=("order_id", "nunique"),
            customers=("customer_id", "nunique"),
        ).sort_values("revenue", ascending=False)
        by_state = [
            {
                "state": str(r.state),
                "revenue": round(float(r.revenue), 2),
                "profit": round(float(r.profit), 2),
                "orders": int(r.orders),
                "customers": int(r.customers),
            }
            for r in state_grp.itertuples(index=False)
        ]

        # Discount buckets
        nc = non_cancel.copy()
        bins = [-0.1, 0, 10, 20, 30, 100]
        labels = ["0% (Full Price)", "1–10%", "11–20%", "21–30%", "31%+"]
        nc["disc_band"] = pd.cut(nc["discount_pct"], bins=bins, labels=labels)
        dg = nc.groupby("disc_band", observed=False, as_index=False).agg(
            revenue=("net_revenue", "sum"),
            profit=("profit", "sum"),
            units=("net_quantity", "sum"),
            orders=("order_id", "nunique"),
        )
        discount_impact = [
            {
                "band": str(r.disc_band),
                "revenue": round(float(r.revenue), 2),
                "profit": round(float(r.profit), 2),
                "margin_pct": round((float(r.profit) / max(float(r.revenue), 1e-6)) * 100.0, 2) if r.revenue > 0 else 0.0,
                "units": int(r.units),
                "orders": int(r.orders),
            }
            for r in dg.itertuples(index=False)
        ]

        # Day-of-week ordering pattern
        day_order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
        wd = df.copy()
        wd["weekday"] = wd["order_date_dt"].dt.day_name()
        wg = wd.groupby("weekday", as_index=False).agg(
            revenue=("net_revenue", "sum"),
            orders=("order_id", "nunique"),
        )
        wmap = {r.weekday: (float(r.revenue), int(r.orders)) for r in wg.itertuples(index=False)}
        weekday_pattern = [
            {"day": d[:3], "full_day": d, "revenue": round(wmap.get(d, (0.0, 0))[0], 2), "orders": wmap.get(d, (0.0, 0))[1]}
            for d in day_order
        ]

        return {
            "summary": {
                "gross_sales": round(gross_sales, 2),
                "total_discount": round(total_discount, 2),
                "avg_discount_pct": round(float(non_cancel["discount_pct"].mean()) if len(non_cancel) else 0.0, 2),
                "net_revenue": round(total_revenue, 2),
                "total_cost": round(total_cost, 2),
                "total_profit": round(total_profit, 2),
                "profit_margin_pct": round((total_profit / max(total_revenue, 1e-6)) * 100.0, 2) if total_revenue > 0 else 0.0,
                "total_orders": int(non_cancel["order_id"].nunique()),
                "total_returned_units": int(non_cancel["returned_quantity"].sum()),
            },
            "monthly": monthly_list,
            "by_platform": by_platform,
            "by_status": by_status,
            "by_city": by_city,
            "by_state": by_state,
            "discount_impact": discount_impact,
            "weekday_pattern": weekday_pattern,
        }

    return analytics_cache.get_or_compute(cache_key, dataset.id, _compute)


def get_brand_analytics(db: Session, dataset: Dataset, filters: AnalyticsFilters) -> Dict[str, Any]:
    model = get_active_model(db, dataset.id)
    cache_key = f"brands:{dataset.id}:v{dataset.data_version}:m{model.id if model else 'none'}:{filters.cache_key_fragment()}"

    def _compute() -> Dict[str, Any]:
        full_df = get_dataset_df(db, dataset)
        cmap = get_cluster_lookup(db, dataset.id, model.id if model else None)
        df = apply_filters(full_df, filters, cmap)
        if df.empty:
            return {"brands": [], "monthly_by_brand": [], "category_matrix": []}

        total_rev = float(df["net_revenue"].sum())
        max_dt = df["order_date_dt"].max()
        mid_dt = df["order_date_dt"].min() + (max_dt - df["order_date_dt"].min()) / 2

        brands_out: List[Dict[str, Any]] = []
        for brand, g in df.groupby("brand_name"):
            nc = g.loc[g["order_status"] != "Cancelled"]
            comp = g.loc[_completed_mask(g)]
            rev = float(g["net_revenue"].sum())
            prof = float(g["profit"].sum())
            units = int(g["net_quantity"].sum())
            ord_qty = int(nc["quantity"].sum())
            ret_qty = int(nc["returned_quantity"].sum())
            orders = int(nc["order_id"].nunique())
            customers = int(g["customer_id"].nunique())
            cust_ord = comp.groupby("customer_id")["order_id"].nunique()
            loyalty_pct = (int((cust_ord >= 2).sum()) / max(len(cust_ord), 1)) * 100.0
            asp = rev / max(units, 1)
            avg_rating = float(nc["customer_rating"].dropna().mean()) if nc["customer_rating"].notna().any() else None

            # Period growth (second half vs first half of filtered span)
            h1 = float(g.loc[g["order_date_dt"] <= mid_dt, "net_revenue"].sum())
            h2 = float(g.loc[g["order_date_dt"] > mid_dt, "net_revenue"].sum())
            growth_pct = ((h2 - h1) / h1 * 100.0) if h1 > 0 else 0.0

            top_prods = (
                g.groupby(["product_id", "product_name"], as_index=False)
                .agg(revenue=("net_revenue", "sum"), units=("net_quantity", "sum"))
                .sort_values("revenue", ascending=False)
                .head(3)
            )
            top_cat = str(g.groupby("tshirt_category")["net_revenue"].sum().idxmax())
            top_colour = str(g.groupby("colour")["net_quantity"].sum().idxmax()) if units > 0 else "N/A"
            top_size = str(g.groupby("size")["net_quantity"].sum().idxmax()) if units > 0 else "N/A"

            brands_out.append(
                {
                    "brand_name": str(brand),
                    "revenue": round(rev, 2),
                    "profit": round(prof, 2),
                    "margin_pct": round((prof / max(rev, 1e-6)) * 100.0, 2) if rev > 0 else 0.0,
                    "market_share_pct": round((rev / max(total_rev, 1e-6)) * 100.0, 2),
                    "units_sold": units,
                    "orders": orders,
                    "customers": customers,
                    "asp": round(asp, 2),
                    "avg_discount_pct": round(float(nc["discount_pct"].mean()) if len(nc) else 0.0, 2),
                    "loyalty_rate_pct": round(loyalty_pct, 2),
                    "return_rate_pct": round((ret_qty / max(ord_qty, 1)) * 100.0, 2),
                    "avg_rating": round(avg_rating, 2) if avg_rating is not None else None,
                    "growth_pct": round(growth_pct, 2),
                    "top_category": top_cat,
                    "top_colour": top_colour,
                    "top_size": top_size,
                    "top_products": [
                        {"product_id": str(r.product_id), "product_name": str(r.product_name), "revenue": round(float(r.revenue), 2), "units": int(r.units)}
                        for r in top_prods.itertuples(index=False)
                    ],
                }
            )
        brands_out.sort(key=lambda b: b["revenue"], reverse=True)

        # Monthly revenue pivot for multi-brand comparison chart
        piv = df.pivot_table(index="month_key", columns="brand_name", values="net_revenue", aggfunc="sum", fill_value=0.0).sort_index()
        monthly_by_brand = [
            {"period": str(idx), **{str(col): round(float(piv.loc[idx, col]), 2) for col in piv.columns}}
            for idx in piv.index
        ]

        # Brand x Category matrix
        cat_piv = df.pivot_table(index="brand_name", columns="tshirt_category", values="net_revenue", aggfunc="sum", fill_value=0.0)
        category_matrix = [
            {"brand_name": str(idx), **{str(col): round(float(cat_piv.loc[idx, col]), 2) for col in cat_piv.columns}}
            for idx in cat_piv.index
        ]

        return {
            "brands": brands_out,
            "monthly_by_brand": monthly_by_brand,
            "category_matrix": category_matrix,
        }

    return analytics_cache.get_or_compute(cache_key, dataset.id, _compute)


def get_product_analytics(
    db: Session,
    dataset: Dataset,
    filters: AnalyticsFilters,
    search: str = "",
    sort_by: str = "revenue",
    sort_dir: str = "desc",
    page: int = 1,
    page_size: int = 20,
) -> Dict[str, Any]:
    model = get_active_model(db, dataset.id)
    summary_key = f"products_sum:{dataset.id}:v{dataset.data_version}:m{model.id if model else 'none'}:{filters.cache_key_fragment()}"

    def _compute_all() -> Dict[str, Any]:
        full_df = get_dataset_df(db, dataset)
        cmap = get_cluster_lookup(db, dataset.id, model.id if model else None)
        df = apply_filters(full_df, filters, cmap)
        if df.empty:
            return {"categories": [], "sizes": [], "colours": [], "products": [], "heatmap": []}

        nc = df.loc[df["order_status"] != "Cancelled"]
        tot_rev = float(df["net_revenue"].sum())
        tot_units = int(df["net_quantity"].sum())

        # Category breakdown
        cat_g = df.groupby("tshirt_category", as_index=False).agg(
            revenue=("net_revenue", "sum"),
            profit=("profit", "sum"),
            units=("net_quantity", "sum"),
            ordered_qty=("quantity", "sum"),
            returned_qty=("returned_quantity", "sum"),
            avg_discount=("discount_pct", "mean"),
            avg_rating=("customer_rating", "mean"),
        ).sort_values("revenue", ascending=False)
        categories = [
            {
                "category": str(r.tshirt_category),
                "revenue": round(float(r.revenue), 2),
                "profit": round(float(r.profit), 2),
                "margin_pct": round((float(r.profit) / max(float(r.revenue), 1e-6)) * 100.0, 2) if r.revenue > 0 else 0.0,
                "share_pct": round((float(r.revenue) / max(tot_rev, 1e-6)) * 100.0, 2),
                "units": int(r.units),
                "return_rate_pct": round((int(r.returned_qty) / max(int(r.ordered_qty), 1)) * 100.0, 2),
                "avg_discount_pct": round(float(r.avg_discount) if pd.notna(r.avg_discount) else 0.0, 2),
                "avg_rating": round(float(r.avg_rating), 2) if pd.notna(r.avg_rating) else None,
            }
            for r in cat_g.itertuples(index=False)
        ]

        # Sizes
        size_order = ["XS", "S", "M", "L", "XL", "XXL"]
        sg = df.groupby("size", as_index=False).agg(
            units=("net_quantity", "sum"),
            revenue=("net_revenue", "sum"),
            ordered_qty=("quantity", "sum"),
            returned_qty=("returned_quantity", "sum"),
        )
        sg["ord"] = sg["size"].apply(lambda s: size_order.index(s) if s in size_order else 99)
        sg = sg.sort_values("ord")
        sizes = [
            {
                "size": str(r.size),
                "units": int(r.units),
                "share_pct": round((int(r.units) / max(tot_units, 1)) * 100.0, 2),
                "revenue": round(float(r.revenue), 2),
                "return_rate_pct": round((int(r.returned_qty) / max(int(r.ordered_qty), 1)) * 100.0, 2),
            }
            for r in sg.itertuples(index=False)
        ]

        # Colours
        cg = df.groupby("colour", as_index=False).agg(
            units=("net_quantity", "sum"),
            revenue=("net_revenue", "sum"),
            profit=("profit", "sum"),
        ).sort_values("units", ascending=False)
        colours = [
            {
                "colour": str(r.colour),
                "units": int(r.units),
                "share_pct": round((int(r.units) / max(tot_units, 1)) * 100.0, 2),
                "revenue": round(float(r.revenue), 2),
                "profit": round(float(r.profit), 2),
            }
            for r in cg.itertuples(index=False)
        ]

        # Heatmap: Size x Category units
        hm_piv = df.pivot_table(index="tshirt_category", columns="size", values="net_quantity", aggfunc="sum", fill_value=0)
        ordered_cols = [s for s in size_order if s in hm_piv.columns] + [s for s in hm_piv.columns if s not in size_order]
        heatmap = {
            "rows": [str(i) for i in hm_piv.index],
            "cols": [str(c) for c in ordered_cols],
            "values": [[int(hm_piv.loc[r, c]) for c in ordered_cols] for r in hm_piv.index],
        }

        # Product table
        pg = df.groupby(["product_id", "product_name", "brand_name", "tshirt_category"], as_index=False).agg(
            units=("net_quantity", "sum"),
            ordered_qty=("quantity", "sum"),
            returned_qty=("returned_quantity", "sum"),
            revenue=("net_revenue", "sum"),
            profit=("profit", "sum"),
            avg_price=("unit_price", "mean"),
            avg_discount=("discount_pct", "mean"),
            avg_rating=("customer_rating", "mean"),
            orders=("order_id", "nunique"),
        )
        # Top size & colour per product
        top_sz = df.groupby(["product_id", "size"], as_index=False)["net_quantity"].sum().sort_values(["product_id", "net_quantity"], ascending=[True, False]).drop_duplicates("product_id").set_index("product_id")["size"]
        top_cl = df.groupby(["product_id", "colour"], as_index=False)["net_quantity"].sum().sort_values(["product_id", "net_quantity"], ascending=[True, False]).drop_duplicates("product_id").set_index("product_id")["colour"]

        products_list = []
        for r in pg.itertuples(index=False):
            rev = float(r.revenue)
            prof = float(r.profit)
            ord_q = int(r.ordered_qty)
            ret_q = int(r.returned_qty)
            products_list.append(
                {
                    "product_id": str(r.product_id),
                    "product_name": str(r.product_name),
                    "brand_name": str(r.brand_name),
                    "tshirt_category": str(r.tshirt_category),
                    "units": int(r.units),
                    "orders": int(r.orders),
                    "revenue": round(rev, 2),
                    "profit": round(prof, 2),
                    "margin_pct": round((prof / max(rev, 1e-6)) * 100.0, 2) if rev > 0 else 0.0,
                    "avg_price": round(float(r.avg_price), 2),
                    "avg_discount_pct": round(float(r.avg_discount), 2),
                    "return_rate_pct": round((ret_q / max(ord_q, 1)) * 100.0, 2),
                    "avg_rating": round(float(r.avg_rating), 2) if pd.notna(r.avg_rating) else None,
                    "top_size": str(top_sz.get(r.product_id, "N/A")),
                    "top_colour": str(top_cl.get(r.product_id, "N/A")),
                }
            )

        return {"categories": categories, "sizes": sizes, "colours": colours, "products": products_list, "heatmap": heatmap}

    bundle = analytics_cache.get_or_compute(summary_key, dataset.id, _compute_all)

    items = bundle["products"]
    if search:
        q = search.strip().lower()
        items = [
            p for p in items
            if q in p["product_id"].lower()
            or q in p["product_name"].lower()
            or q in p["brand_name"].lower()
            or q in p["tshirt_category"].lower()
        ]

    allowed_sorts = {"revenue", "profit", "units", "margin_pct", "return_rate_pct", "avg_rating", "avg_discount_pct", "avg_price", "product_name"}
    key_name = sort_by if sort_by in allowed_sorts else "revenue"
    reverse = sort_dir.lower() != "asc"
    items_sorted = sorted(items, key=lambda x: (x.get(key_name) is not None, x.get(key_name) or 0), reverse=reverse)

    total = len(items_sorted)
    start = (page - 1) * page_size
    paginated = items_sorted[start : start + page_size]

    return {
        "categories": bundle["categories"],
        "sizes": bundle["sizes"],
        "colours": bundle["colours"],
        "heatmap": bundle["heatmap"],
        "items": paginated,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": max(1, (total + page_size - 1) // page_size),
    }


def global_search(db: Session, dataset: Dataset, query: str) -> Dict[str, Any]:
    q = (query or "").strip().lower()
    if len(q) < 2:
        return {"brands": [], "products": [], "customers": []}
    df = get_dataset_df(db, dataset)
    if df.empty:
        return {"brands": [], "products": [], "customers": []}

    brands = [b for b in sorted(df["brand_name"].unique().tolist()) if q in b.lower()][:5]
    prod_df = df[["product_id", "product_name", "brand_name", "tshirt_category"]].drop_duplicates("product_id")
    prod_hits = prod_df[
        prod_df["product_id"].str.lower().str.contains(q, regex=False)
        | prod_df["product_name"].str.lower().str.contains(q, regex=False)
        | prod_df["brand_name"].str.lower().str.contains(q, regex=False)
    ].head(6)
    products = [
        {
            "product_id": str(r.product_id),
            "product_name": str(r.product_name),
            "brand_name": str(r.brand_name),
            "tshirt_category": str(r.tshirt_category),
        }
        for r in prod_hits.itertuples(index=False)
    ]

    cust_df = df[["customer_id", "city", "state"]].drop_duplicates("customer_id")
    cust_hits = cust_df[
        cust_df["customer_id"].str.lower().str.contains(q, regex=False)
        | cust_df["city"].str.lower().str.contains(q, regex=False)
    ].head(6)
    customers = [
        {"customer_id": str(r.customer_id), "city": str(r.city), "state": str(r.state)}
        for r in cust_hits.itertuples(index=False)
    ]
    return {"brands": brands, "products": products, "customers": customers}
