"""Automated statistical & rule-based business insights engine.

Every generated insight includes concrete numerical evidence derived directly
from the active dataset and trained K-Means model, explicitly distinguishing
observed statistical associations from proven causal relationships.
"""
from __future__ import annotations

from typing import Any, Dict, List

import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from app.core.cache import analytics_cache
from app.db.models import Dataset
from app.services.analytics_service import AnalyticsFilters, get_active_model, get_dataset_df
from app.utils.formatting import format_inr, format_inr_compact


def generate_business_insights(db: Session, dataset: Dataset) -> Dict[str, Any]:
    model = get_active_model(db, dataset.id)
    model_tag = model.id if model else "none"
    key = f"insights:{dataset.id}:v{dataset.data_version}:m{model_tag}"

    def _compute() -> Dict[str, Any]:
        df = get_dataset_df(db, dataset)
        if df.empty:
            return {"insights": [], "summary": {"total": 0, "high_priority": 0, "opportunities": 0, "alerts": 0}, "dataset_id": dataset.id}

        insights: List[Dict[str, Any]] = []
        idx = 1

        def _add(
            category: str,
            severity: str,  # info | opportunity | warning | positive
            title: str,
            description: str,
            evidence: List[Dict[str, str]],
            recommendation: str,
            epistemic_note: str = "Observed correlation in historical records; validate with controlled A/B testing before assuming causation.",
        ) -> None:
            nonlocal idx
            insights.append(
                {
                    "id": f"INS-{idx:03d}",
                    "category": category,
                    "severity": severity,
                    "title": title,
                    "description": description,
                    "evidence": evidence,
                    "recommendation": recommendation,
                    "epistemic_note": epistemic_note,
                }
            )
            idx += 1

        nc = df.loc[df["order_status"] != "Cancelled"]
        tot_rev = float(df["net_revenue"].sum())
        tot_prof = float(df["profit"].sum())
        overall_margin = (tot_prof / max(tot_rev, 1e-6)) * 100.0 if tot_rev > 0 else 0.0
        overall_ret_rate = (int(nc["returned_quantity"].sum()) / max(int(nc["quantity"].sum()), 1)) * 100.0

        # 1. Top revenue-generating brand
        b_grp = df.groupby("brand_name", as_index=False).agg(
            revenue=("net_revenue", "sum"),
            profit=("profit", "sum"),
            units=("net_quantity", "sum"),
        ).sort_values("revenue", ascending=False)
        if not b_grp.empty:
            top_b = b_grp.iloc[0]
            share = (float(top_b["revenue"]) / max(tot_rev, 1e-6)) * 100.0
            b_margin = (float(top_b["profit"]) / max(float(top_b["revenue"]), 1e-6)) * 100.0
            runner_up = b_grp.iloc[1] if len(b_grp) > 1 else None
            gap_note = f" leading {runner_up['brand_name']} by {format_inr_compact(float(top_b['revenue']) - float(runner_up['revenue']))}" if runner_up is not None else ""
            _add(
                category="Brand Performance",
                severity="positive",
                title=f"{top_b['brand_name']} leads dataset revenue with {share:.1f}% share",
                description=f"{top_b['brand_name']} generated {format_inr_compact(top_b['revenue'])} across {int(top_b['units']):,} net units,{gap_note}.",
                evidence=[
                    {"label": "Brand Revenue", "value": format_inr(top_b["revenue"])},
                    {"label": "Market Share", "value": f"{share:.1f}%"},
                    {"label": "Profit Margin", "value": f"{b_margin:.1f}%"},
                ],
                recommendation=f"Maintain hero SKU stock depth for {top_b['brand_name']} ahead of peak months and benchmark its pricing against lower-share brands.",
                epistemic_note="Descriptive aggregation of realized net sales in the uploaded dataset.",
            )

        # 2. Highest profit segment (K-Means)
        if model and model.cluster_profiles:
            profs = sorted(model.cluster_profiles, key=lambda p: p["total_profit"], reverse=True)
            top_seg = profs[0]
            _add(
                category="Customer Segments",
                severity="positive",
                title=f"{top_seg['segment_name']} drive {top_seg['profit_share_pct']:.1f}% of total profit",
                description=f"Although representing {top_seg['customer_share_pct']:.1f}% of active customers ({top_seg['customer_count']:,} buyers), {top_seg['segment_name']} contribute {format_inr_compact(top_seg['total_revenue'])} in revenue and {format_inr_compact(top_seg['total_profit'])} in profit.",
                evidence=[
                    {"label": "Customers", "value": f"{top_seg['customer_count']:,} ({top_seg['customer_share_pct']:.1f}%)"},
                    {"label": "Revenue Share", "value": f"{top_seg['revenue_share_pct']:.1f}%"},
                    {"label": "Avg Monetary", "value": format_inr(top_seg["avg_monetary"])},
                ],
                recommendation="Protect retention in this cluster with VIP early-access drops, priority support, and zero unnecessary blanket discounting.",
                epistemic_note=f"Derived from K-Means model v{model.version} (K={model.selected_k}, Silhouette={model.silhouette_score:.3f}).",
            )

            # 3. At-Risk / inactive customers
            at_risk = next((p for p in model.cluster_profiles if "At-Risk" in p["segment_name"] or "Dormant" in p["segment_name"]), None)
            if at_risk and at_risk["customer_count"] > 0:
                _add(
                    category="Customer Retention",
                    severity="warning",
                    title=f"{at_risk['customer_count']:,} customers flagged in {at_risk['segment_name']}",
                    description=f"This segment averages {at_risk['avg_recency_days']:.0f} days since their last completed order, representing {format_inr_compact(at_risk['total_revenue'])} in historical revenue at churn risk.",
                    evidence=[
                        {"label": "Avg Recency", "value": f"{at_risk['avg_recency_days']:.0f} days"},
                        {"label": "Segment Share", "value": f"{at_risk['customer_share_pct']:.1f}%"},
                        {"label": "Top Brand Affinity", "value": str(at_risk["top_brand"])},
                    ],
                    recommendation=f"Run a targeted win-back sequence highlighting new {at_risk['top_brand']} {at_risk['top_category']} arrivals with a limited-time comeback offer.",
                    epistemic_note="Inactivity is observed from order recency; churn causes are not recorded in transaction logs.",
                )

            # 4. Recently Acquired onboarding opportunity
            recent_seg = next((p for p in model.cluster_profiles if "Recently Acquired" in p["segment_name"]), None)
            if recent_seg and recent_seg["customer_count"] > 0:
                _add(
                    category="Customer Retention",
                    severity="opportunity",
                    title=f"{recent_seg['customer_count']:,} newly acquired buyers ready for repeat conversion",
                    description=f"Recent buyers average {recent_seg['avg_recency_days']:.0f} days since purchase with {recent_seg['avg_frequency']:.2f} orders—strong timing for a second-order habit nudge.",
                    evidence=[
                        {"label": "Avg Recency", "value": f"{recent_seg['avg_recency_days']:.0f} days"},
                        {"label": "Avg Orders", "value": f"{recent_seg['avg_frequency']:.2f}"},
                        {"label": "Avg Order Value", "value": format_inr(recent_seg["avg_order_value"])},
                    ],
                    recommendation="Automate a day-14 post-delivery cross-sell email featuring top-rated essentials and a modest second-purchase credit.",
                )

        # 5. High-volume, low-margin products
        p_grp = df.groupby(["product_id", "product_name", "brand_name"], as_index=False).agg(
            revenue=("net_revenue", "sum"),
            profit=("profit", "sum"),
            units=("net_quantity", "sum"),
            ordered_qty=("quantity", "sum"),
            returned_qty=("returned_quantity", "sum"),
            avg_disc=("discount_pct", "mean"),
        )
        if not p_grp.empty:
            p_grp["margin_pct"] = np.where(p_grp["revenue"] > 0, (p_grp["profit"] / p_grp["revenue"]) * 100.0, 0.0)
            p_grp["return_rate_pct"] = np.where(p_grp["ordered_qty"] > 0, (p_grp["returned_qty"] / p_grp["ordered_qty"]) * 100.0, 0.0)
            unit_q70 = float(p_grp["units"].quantile(0.70))
            low_margin_hits = p_grp.loc[(p_grp["units"] >= unit_q70) & (p_grp["margin_pct"] < overall_margin * 0.65)].sort_values("units", ascending=False)
            if not low_margin_hits.empty:
                lm = low_margin_hits.iloc[0]
                _add(
                    category="Profitability",
                    severity="warning",
                    title=f"High-volume SKU {lm['product_id']} delivers below-average margin",
                    description=f"{lm['product_name']} sold {int(lm['units']):,} net units (top 30% volume) at a {lm['margin_pct']:.1f}% margin versus the {overall_margin:.1f}% dataset average.",
                    evidence=[
                        {"label": "Units Sold", "value": f"{int(lm['units']):,}"},
                        {"label": "SKU Margin", "value": f"{lm['margin_pct']:.1f}%"},
                        {"label": "Dataset Avg Margin", "value": f"{overall_margin:.1f}%"},
                        {"label": "Avg Discount", "value": f"{lm['avg_disc']:.1f}%"},
                    ],
                    recommendation="Audit supplier cost or tighten promotional discount ceilings on this SKU; bundle it with higher-margin Polo or Graphic tees.",
                    epistemic_note="Margin gap reflects both unit cost structure and realized discount levels in observed orders.",
                )

            # 6. Unusually high return rate SKU (statistical > mean + 2 std or >= 1.8x overall)
            ret_mean = float(p_grp["return_rate_pct"].mean())
            ret_std = float(p_grp["return_rate_pct"].std(ddof=0))
            threshold = max(overall_ret_rate * 1.8, ret_mean + 1.8 * ret_std)
            high_ret = p_grp.loc[(p_grp["ordered_qty"] >= 30) & (p_grp["return_rate_pct"] >= threshold)].sort_values("return_rate_pct", ascending=False)
            if not high_ret.empty:
                hr = high_ret.iloc[0]
                _add(
                    category="Returns & Quality",
                    severity="warning",
                    title=f"Elevated return rate ({hr['return_rate_pct']:.1f}%) on {hr['product_id']}",
                    description=f"{hr['product_name']} returned {int(hr['returned_qty']):,} of {int(hr['ordered_qty']):,} ordered units—well above the {overall_ret_rate:.1f}% catalog average.",
                    evidence=[
                        {"label": "SKU Return Rate", "value": f"{hr['return_rate_pct']:.1f}%"},
                        {"label": "Catalog Avg", "value": f"{overall_ret_rate:.1f}%"},
                        {"label": "Returned Units", "value": f"{int(hr['returned_qty']):,} / {int(hr['ordered_qty']):,}"},
                    ],
                    recommendation="Inspect size-chart accuracy, fabric GSM descriptions, and buyer review comments for fit mismatch before scaling ad spend.",
                    epistemic_note="Statistical outlier detected (>1.8σ above SKU return rate mean); root cause requires QA/review inspection.",
                )

        # 7. Discount effectiveness / margin correlation
        if len(nc) > 30:
            corr = float(nc[["discount_pct", "profit"]].corr().iloc[0, 1]) if nc["discount_pct"].std() > 0 else 0.0
            full_price = nc.loc[nc["discount_pct"] <= 10]
            heavy_disc = nc.loc[nc["discount_pct"] >= 25]
            if not full_price.empty and not heavy_disc.empty:
                fp_m = float(full_price["profit"].sum()) / max(float(full_price["net_revenue"].sum()), 1e-6) * 100.0
                hd_m = float(heavy_disc["profit"].sum()) / max(float(heavy_disc["net_revenue"].sum()), 1e-6) * 100.0
                _add(
                    category="Pricing & Discounts",
                    severity="opportunity",
                    title=f"Orders with ≥25% discount yield {fp_m - hd_m:.1f} pp lower margin",
                    description=f"Full/low-discount orders (≤10%) achieve {fp_m:.1f}% net margin compared with {hd_m:.1f}% on heavily discounted orders (Pearson r={corr:.2f} between discount % and line profit).",
                    evidence=[
                        {"label": "≤10% Disc Margin", "value": f"{fp_m:.1f}%"},
                        {"label": "≥25% Disc Margin", "value": f"{hd_m:.1f}%"},
                        {"label": "Correlation (r)", "value": f"{corr:.2f}"},
                    ],
                    recommendation="Reserve steep discounts (>25%) strictly for slow-moving inventory and At-Risk win-back cohorts rather than full-catalog promotions.",
                    epistemic_note="Observed correlation; price elasticity should be validated with holdout cohorts before changing promo policy.",
                )

        # 8. Popular sizes & colours
        sz_grp = df.groupby("size")["net_quantity"].sum().sort_values(ascending=False)
        cl_grp = df.groupby("colour")["net_quantity"].sum().sort_values(ascending=False)
        if not sz_grp.empty and not cl_grp.empty:
            tot_u = max(int(sz_grp.sum()), 1)
            top2_sz = sz_grp.head(2)
            top2_cl = cl_grp.head(2)
            sz_share = (int(top2_sz.sum()) / tot_u) * 100.0
            cl_share = (int(top2_cl.sum()) / tot_u) * 100.0
            _add(
                category="Assortment",
                severity="info",
                title=f"Sizes {', '.join(top2_sz.index)} capture {sz_share:.1f}% of unit demand",
                description=f"Together with top colours {', '.join(top2_cl.index)} ({cl_share:.1f}% of units sold), core neutral essentials dominate inventory velocity.",
                evidence=[
                    {"label": "Top 2 Sizes", "value": f"{', '.join(top2_sz.index)} ({sz_share:.1f}%)"},
                    {"label": "Top 2 Colours", "value": f"{', '.join(top2_cl.index)} ({cl_share:.1f}%)"},
                    {"label": "Total Net Units", "value": f"{tot_u:,}"},
                ],
                recommendation="Weight replenishment buy-plans toward core size curves and neutrals to minimize stockouts and end-of-season markdowns.",
                epistemic_note="Inventory demand share reflects realized sales and may understate unmet demand from prior stockouts.",
            )

        # 9. Month-over-Month sales performance
        monthly = df.groupby("month_key", as_index=False)["net_revenue"].sum().sort_values("month_key")
        if len(monthly) >= 2:
            last_m, last_rev = str(monthly.iloc[-1]["month_key"]), float(monthly.iloc[-1]["net_revenue"])
            prev_m, prev_rev = str(monthly.iloc[-2]["month_key"]), float(monthly.iloc[-2]["net_revenue"])
            mom = ((last_rev - prev_rev) / max(prev_rev, 1e-6)) * 100.0
            peak_row = monthly.loc[monthly["net_revenue"].idxmax()]
            _add(
                category="Sales Momentum",
                severity="positive" if mom >= 0 else "warning",
                title=f"Latest month ({last_m}) changed {mom:+.1f}% MoM vs {prev_m}",
                description=f"Revenue moved from {format_inr_compact(prev_rev)} in {prev_m} to {format_inr_compact(last_rev)} in {last_m}. Historical peak month in the dataset is {peak_row['month_key']} ({format_inr_compact(peak_row['net_revenue'])}).",
                evidence=[
                    {"label": f"{last_m} Revenue", "value": format_inr_compact(last_rev)},
                    {"label": "MoM Delta", "value": f"{mom:+.1f}%"},
                    {"label": "Peak Month", "value": f"{peak_row['month_key']} ({format_inr_compact(peak_row['net_revenue'])})"},
                ],
                recommendation="Align paid acquisition budgets and warehouse staffing 3–4 weeks ahead of historically peak seasonal months.",
                epistemic_note="Month-over-month variation mixes seasonality, promotions, and underlying demand trends.",
            )

        # 10. Repeat purchase / payment insight
        comp = df.loc[df["order_status"].isin(["Completed", "Partially Returned"]) & (df["net_quantity"] > 0)]
        if not comp.empty:
            cust_ord = comp.groupby("customer_id")["order_id"].nunique()
            one_timers = int((cust_ord == 1).sum())
            rep_rate = (int((cust_ord >= 2).sum()) / max(len(cust_ord), 1)) * 100.0
            cod = nc.loc[nc["payment_method"].str.lower().str.contains("cash")]
            non_cod = nc.loc[~nc["payment_method"].str.lower().str.contains("cash")]
            if not cod.empty and not non_cod.empty:
                cod_ret = (int(cod["returned_quantity"].sum()) / max(int(cod["quantity"].sum()), 1)) * 100.0
                pre_ret = (int(non_cod["returned_quantity"].sum()) / max(int(non_cod["quantity"].sum()), 1)) * 100.0
                _add(
                    category="Operations & Payments",
                    severity="opportunity",
                    title=f"Repeat rate stands at {rep_rate:.1f}% ({one_timers:,} single-order buyers)",
                    description=f"Converting one-time buyers represents major upside. Additionally, COD orders show a {cod_ret:.1f}% return rate compared with {pre_ret:.1f}% for prepaid payments.",
                    evidence=[
                        {"label": "Repeat Rate", "value": f"{rep_rate:.1f}%"},
                        {"label": "COD Return Rate", "value": f"{cod_ret:.1f}%"},
                        {"label": "Prepaid Return Rate", "value": f"{pre_ret:.1f}%"},
                    ],
                    recommendation="Offer a small ₹50–₹75 prepaid/UPI checkout incentive and convert single-order customers via post-purchase loyalty enrollment.",
                    epistemic_note="Comparison shows observed return-rate association across payment methods, not guaranteed causal savings.",
                )

        summary = {
            "total": len(insights),
            "high_priority": sum(1 for i in insights if i["severity"] == "warning"),
            "opportunities": sum(1 for i in insights if i["severity"] == "opportunity"),
            "positive": sum(1 for i in insights if i["severity"] == "positive"),
            "alerts": sum(1 for i in insights if i["severity"] == "warning"),
        }
        return {"dataset_id": dataset.id, "model_version": model.version if model else None, "insights": insights, "summary": summary}

    return analytics_cache.get_or_compute(key, dataset.id, _compute)
