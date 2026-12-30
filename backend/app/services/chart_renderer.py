"""Server-side Plotly + Kaleido vector SVG and high-DPI PNG chart renderer."""
from __future__ import annotations

from typing import Any, Dict, List, Optional

import plotly.graph_objects as go
from plotly.subplots import make_subplots

from app.utils.formatting import format_inr_compact

THEMES: Dict[str, Dict[str, Any]] = {
    "navy_blue": {
        "name": "Executive Navy & Blue",
        "primary": "#0F172A",
        "accent": "#2563EB",
        "secondary": "#059669",
        "muted": "#64748B",
        "border": "#E2E8F0",
        "bg_tint": "#F8FAFC",
        "palette": ["#2563EB", "#059669", "#0891B2", "#4F46E5", "#D97706", "#DC2626", "#7C3AED", "#0D9488", "#64748B", "#0F172A"],
    },
    "emerald_slate": {
        "name": "Emerald & Slate",
        "primary": "#064E3B",
        "accent": "#059669",
        "secondary": "#2563EB",
        "muted": "#64748B",
        "border": "#D1FAE5",
        "bg_tint": "#F0FDF4",
        "palette": ["#059669", "#0D9488", "#2563EB", "#0F766E", "#D97706", "#4F46E5", "#DC2626", "#0891B2", "#64748B", "#1E293B"],
    },
    "charcoal_minimal": {
        "name": "Charcoal Minimal",
        "primary": "#18181B",
        "accent": "#334155",
        "secondary": "#059669",
        "muted": "#71717A",
        "border": "#E4E4E7",
        "bg_tint": "#FAFAFA",
        "palette": ["#18181B", "#2563EB", "#059669", "#52525B", "#0891B2", "#D97706", "#DC2626", "#7C3AED", "#71717A", "#3F3F46"],
    },
    "royal_indigo": {
        "name": "Royal Indigo",
        "primary": "#1E1B4B",
        "accent": "#4F46E5",
        "secondary": "#10B981",
        "muted": "#64748B",
        "border": "#E0E7FF",
        "bg_tint": "#EEF2FF",
        "palette": ["#4F46E5", "#2563EB", "#059669", "#7C3AED", "#0891B2", "#D97706", "#DC2626", "#0D9488", "#64748B", "#1E1B4B"],
    },
}


def get_theme(theme_id: str) -> Dict[str, Any]:
    return THEMES.get(theme_id, THEMES["navy_blue"])


def _base_layout(title: str, theme: Dict[str, Any], width: int = 760, height: int = 330) -> Dict[str, Any]:
    return dict(
        title=dict(
            text=title,
            font=dict(family="Inter, Arial, sans-serif", size=13, color=theme["primary"]),
            x=0.01,
            xanchor="left",
            y=0.96,
        ),
        font=dict(family="Inter, Arial, sans-serif", size=10, color="#334155"),
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
        width=width,
        height=height,
        margin=dict(l=54, r=24, t=46, b=46),
        legend=dict(orientation="h", yanchor="bottom", y=1.01, xanchor="right", x=1.0, font=dict(size=9.5)),
        xaxis=dict(showgrid=False, linecolor="#CBD5E1", linewidth=1, tickfont=dict(size=9)),
        yaxis=dict(showgrid=True, gridcolor="#F1F5F9", linecolor="#CBD5E1", linewidth=0, tickfont=dict(size=9)),
    )


def fig_to_bytes(fig: go.Figure, fmt: str = "svg", scale: float = 2.0) -> bytes:
    if fmt == "svg":
        return fig.to_image(format="svg")
    return fig.to_image(format="png", scale=scale)


def fig_to_svg_str(fig: go.Figure) -> str:
    raw = fig.to_image(format="svg")
    return raw.decode("utf-8", errors="replace")


def build_chart_figure(
    chart_key: str,
    context: Dict[str, Any],
    theme_id: str = "navy_blue",
    width: int = 760,
    height: int = 320,
) -> Optional[go.Figure]:
    """Construct a Plotly Figure strictly from real analytics/ML context data."""
    theme = get_theme(theme_id)
    pal = theme["palette"]
    ov = context.get("overview") or {}
    sales = context.get("sales") or {}
    brands = context.get("brands") or {}
    products = context.get("products") or {}
    ml = context.get("ml_model") or {}
    scatter = context.get("scatter_points") or []

    if chart_key == "revenue_trend":
        monthly = ov.get("trends", {}).get("monthly", [])
        if not monthly:
            return None
        fig = go.Figure()
        x = [m["period"] for m in monthly]
        fig.add_trace(
            go.Scatter(
                x=x, y=[m["revenue"] for m in monthly], name="Net Revenue (₹)",
                mode="lines+markers", line=dict(color=theme["accent"], width=2.4),
                marker=dict(size=5), fill="tozeroy", fillcolor="rgba(37, 99, 235, 0.08)",
            )
        )
        fig.add_trace(
            go.Scatter(
                x=x, y=[m["profit"] for m in monthly], name="Profit (₹)",
                mode="lines+markers", line=dict(color=theme["secondary"], width=2.2),
                marker=dict(size=4.5),
            )
        )
        fig.update_layout(**_base_layout("Monthly Net Revenue vs Profit (INR)", theme, width, height))
        fig.update_yaxes(tickprefix="₹", separatethousands=True)
        fig.update_xaxes(tickangle=-35)
        return fig

    if chart_key == "sales_growth":
        monthly = sales.get("monthly", [])
        if not monthly:
            return None
        fig = go.Figure()
        x = [m["period"] for m in monthly]
        y = [m["mom_growth_pct"] for m in monthly]
        colors = [theme["secondary"] if v >= 0 else "#DC2626" for v in y]
        fig.add_trace(go.Bar(x=x, y=y, name="MoM Growth %", marker_color=colors))
        fig.update_layout(**_base_layout("Month-over-Month Revenue Growth (%)", theme, width, height))
        fig.update_yaxes(ticksuffix="%")
        fig.update_xaxes(tickangle=-35)
        return fig

    if chart_key == "geo_sales":
        geo = (ov.get("geo_sales") or [])[:10]
        if not geo:
            return None
        geo_rev = list(reversed(geo))
        fig = go.Figure(
            go.Bar(
                x=[g["revenue"] for g in geo_rev],
                y=[g["state"] for g in geo_rev],
                orientation="h",
                marker_color=theme["accent"],
                text=[format_inr_compact(g["revenue"]) for g in geo_rev],
                textposition="outside",
                textfont=dict(size=8.5, color="#334155"),
            )
        )
        layout = _base_layout("Top States by Net Revenue (INR)", theme, width, height)
        layout["margin"] = dict(l=110, r=60, t=44, b=38)
        fig.update_layout(**layout)
        fig.update_xaxes(tickprefix="₹", showgrid=True, gridcolor="#F1F5F9")
        fig.update_yaxes(showgrid=False)
        return fig

    if chart_key == "brand_revenue":
        blist = brands.get("brands") or []
        if not blist:
            return None
        fig = go.Figure()
        x = [b["brand_name"] for b in blist]
        fig.add_trace(go.Bar(x=x, y=[b["revenue"] for b in blist], name="Revenue", marker_color=theme["accent"]))
        fig.add_trace(go.Bar(x=x, y=[b["profit"] for b in blist], name="Profit", marker_color=theme["secondary"]))
        layout = _base_layout("Brand-Wise Revenue & Profit Comparison (INR)", theme, width, height)
        layout["barmode"] = "group"
        fig.update_layout(**layout)
        fig.update_yaxes(tickprefix="₹")
        fig.update_xaxes(tickangle=-22)
        return fig

    if chart_key == "brand_share":
        blist = brands.get("brands") or []
        if not blist:
            return None
        fig = go.Figure(
            go.Pie(
                labels=[b["brand_name"] for b in blist],
                values=[b["revenue"] for b in blist],
                hole=0.52,
                marker=dict(colors=pal[: len(blist)], line=dict(color="#FFFFFF", width=1.5)),
                textinfo="label+percent",
                textfont=dict(size=9),
            )
        )
        layout = _base_layout("Brand Revenue Share Within Dataset", theme, width, height)
        layout["showlegend"] = False
        layout["margin"] = dict(l=20, r=20, t=46, b=20)
        fig.update_layout(**layout)
        return fig

    if chart_key == "category_perf":
        cats = products.get("categories") or []
        if not cats:
            return None
        fig = make_subplots(specs=[[{"secondary_y": True}]])
        x = [c["category"] for c in cats]
        fig.add_trace(
            go.Bar(x=x, y=[c["revenue"] for c in cats], name="Revenue (₹)", marker_color=theme["accent"]),
            secondary_y=False,
        )
        fig.add_trace(
            go.Scatter(
                x=x, y=[c["margin_pct"] for c in cats], name="Margin %",
                mode="lines+markers", line=dict(color=theme["secondary"], width=2.2), marker=dict(size=6),
            ),
            secondary_y=True,
        )
        layout = _base_layout("T-Shirt Category Revenue vs Profit Margin", theme, width, height)
        layout["margin"] = dict(l=58, r=52, t=46, b=42)
        fig.update_layout(**layout)
        fig.update_yaxes(title_text="Revenue (₹)", tickprefix="₹", secondary_y=False, showgrid=True, gridcolor="#F1F5F9")
        fig.update_yaxes(title_text="Margin %", ticksuffix="%", secondary_y=True, showgrid=False)
        return fig

    if chart_key == "size_colour":
        sizes = products.get("sizes") or []
        colours = (products.get("colours") or [])[:8]
        if not sizes and not colours:
            return None
        fig = make_subplots(rows=1, cols=2, subplot_titles=("Units Sold by Size", "Top Colours by Units"))
        if sizes:
            fig.add_trace(
                go.Bar(x=[s["size"] for s in sizes], y=[s["units"] for s in sizes], marker_color=theme["accent"], name="Sizes"),
                row=1, col=1,
            )
        if colours:
            fig.add_trace(
                go.Bar(x=[c["colour"] for c in colours], y=[c["units"] for c in colours], marker_color=theme["secondary"], name="Colours"),
                row=1, col=2,
            )
        layout = _base_layout("Size & Colour Demand Distribution", theme, width, height)
        layout["showlegend"] = False
        layout["margin"] = dict(l=46, r=20, t=54, b=52)
        fig.update_layout(**layout)
        fig.update_xaxes(tickangle=-25, row=1, col=2)
        return fig

    if chart_key == "product_heatmap":
        hm = products.get("heatmap") or {}
        if not hm or not hm.get("rows"):
            return None
        fig = go.Figure(
            go.Heatmap(
                z=hm["values"],
                x=hm["cols"],
                y=hm["rows"],
                colorscale=[[0, "#F1F5F9"], [0.5, "#60A5FA"], [1, theme["primary"]]],
                text=hm["values"],
                texttemplate="%{text}",
                textfont=dict(size=9),
                showscale=True,
            )
        )
        layout = _base_layout("Category × Size Unit Demand Heatmap", theme, width, height)
        layout["margin"] = dict(l=90, r=40, t=46, b=40)
        fig.update_layout(**layout)
        return fig

    if chart_key == "discount_return":
        disc = sales.get("discount_impact") or []
        if not disc:
            return None
        fig = make_subplots(specs=[[{"secondary_y": True}]])
        x = [d["band"] for d in disc]
        fig.add_trace(go.Bar(x=x, y=[d["revenue"] for d in disc], name="Revenue (₹)", marker_color=theme["accent"]), secondary_y=False)
        fig.add_trace(
            go.Scatter(x=x, y=[d["margin_pct"] for d in disc], name="Margin %", mode="lines+markers", line=dict(color="#D97706", width=2.3)),
            secondary_y=True,
        )
        layout = _base_layout("Discount Band vs Revenue & Profit Margin", theme, width, height)
        layout["margin"] = dict(l=58, r=52, t=46, b=42)
        fig.update_layout(**layout)
        fig.update_yaxes(tickprefix="₹", secondary_y=False, showgrid=True, gridcolor="#F1F5F9")
        fig.update_yaxes(ticksuffix="%", secondary_y=True, showgrid=False)
        return fig

    if chart_key == "customer_acquisition":
        acq = ov.get("customer_acquisition") or []
        if not acq:
            return None
        fig = make_subplots(specs=[[{"secondary_y": True}]])
        x = [a["period"] for a in acq]
        fig.add_trace(go.Bar(x=x, y=[a["new_customers"] for a in acq], name="New Customers", marker_color=theme["accent"]), secondary_y=False)
        fig.add_trace(
            go.Scatter(x=x, y=[a["cumulative"] for a in acq], name="Cumulative", mode="lines", line=dict(color=theme["secondary"], width=2.2)),
            secondary_y=True,
        )
        layout = _base_layout("Monthly Customer Acquisition & Cumulative Base", theme, width, height)
        layout["margin"] = dict(l=50, r=54, t=46, b=46)
        fig.update_layout(**layout)
        fig.update_xaxes(tickangle=-35)
        fig.update_yaxes(secondary_y=False, showgrid=True, gridcolor="#F1F5F9")
        fig.update_yaxes(secondary_y=True, showgrid=False)
        return fig

    if chart_key == "payment_platform":
        pays = ov.get("payment_distribution") or []
        plats = sales.get("by_platform") or []
        if not pays and not plats:
            return None
        fig = make_subplots(
            rows=1, cols=2,
            specs=[[{"type": "domain"}, {"type": "xy"}]],
            subplot_titles=("Payment Method Share", "Revenue by Platform (₹)"),
        )
        if pays:
            fig.add_trace(
                go.Pie(
                    labels=[p["payment_method"] for p in pays],
                    values=[p["revenue"] for p in pays],
                    hole=0.48,
                    marker=dict(colors=pal[: len(pays)]),
                    textinfo="label+percent",
                    textfont=dict(size=8.5),
                ),
                row=1, col=1,
            )
        if plats:
            fig.add_trace(
                go.Bar(
                    x=[p["platform"] for p in plats],
                    y=[p["revenue"] for p in plats],
                    marker_color=theme["accent"],
                ),
                row=1, col=2,
            )
        layout = _base_layout("Payment Methods & E-Commerce Channel Mix", theme, width, height)
        layout["showlegend"] = False
        layout["margin"] = dict(l=30, r=24, t=54, b=52)
        fig.update_layout(**layout)
        fig.update_xaxes(tickangle=-22, row=1, col=2)
        fig.update_yaxes(tickprefix="₹", row=1, col=2)
        return fig

    if chart_key == "cluster_distribution":
        profiles = ml.get("cluster_profiles") or []
        if not profiles:
            return None
        fig = make_subplots(
            rows=1, cols=2,
            specs=[[{"type": "domain"}, {"type": "xy"}]],
            subplot_titles=("Customer Share by Segment", "Revenue Contribution (₹)"),
        )
        fig.add_trace(
            go.Pie(
                labels=[p["segment_name"] for p in profiles],
                values=[p["customer_count"] for p in profiles],
                hole=0.5,
                marker=dict(colors=[p["color"] for p in profiles], line=dict(color="#FFFFFF", width=1.5)),
                textinfo="percent",
                textfont=dict(size=9),
            ),
            row=1, col=1,
        )
        fig.add_trace(
            go.Bar(
                x=[p["segment_name"].replace(" Customers", "").replace(" Shoppers", "") for p in profiles],
                y=[p["total_revenue"] for p in profiles],
                marker_color=[p["color"] for p in profiles],
            ),
            row=1, col=2,
        )
        layout = _base_layout("K-Means Segment Distribution & Revenue Contribution", theme, width, height)
        layout["showlegend"] = False
        layout["margin"] = dict(l=24, r=24, t=54, b=58)
        fig.update_layout(**layout)
        fig.update_xaxes(tickangle=-20, row=1, col=2)
        fig.update_yaxes(tickprefix="₹", row=1, col=2)
        return fig

    if chart_key == "rfm_scatter_2d":
        if not scatter or not ml:
            return None
        fig = go.Figure()
        by_seg: Dict[str, List[Dict[str, Any]]] = {}
        color_map = {p["segment_name"]: p["color"] for p in (ml.get("cluster_profiles") or [])}
        for pt in scatter:
            by_seg.setdefault(pt["segment_name"], []).append(pt)
        for seg, pts in by_seg.items():
            fig.add_trace(
                go.Scatter(
                    x=[p["recency_days"] for p in pts],
                    y=[p["monetary"] for p in pts],
                    mode="markers",
                    name=seg,
                    marker=dict(size=4.5, opacity=0.68, color=color_map.get(seg, "#64748B")),
                )
            )
        centroids = ml.get("centroids") or []
        if centroids:
            fig.add_trace(
                go.Scatter(
                    x=[c["recency_days"] for c in centroids],
                    y=[c["monetary"] for c in centroids],
                    mode="markers",
                    name="Centroids",
                    marker=dict(size=12, color="#0F172A", symbol="diamond", line=dict(color="#FFFFFF", width=1.6)),
                )
            )
        layout = _base_layout("K-Means RFM Clusters (Recency vs Monetary + Centroids)", theme, width, height)
        layout["legend"] = dict(orientation="h", yanchor="top", y=-0.27, xanchor="center", x=0.5, font=dict(size=8.5))
        layout["margin"] = dict(l=64, r=22, t=44, b=88)
        fig.update_layout(**layout)
        fig.update_xaxes(title_text="Recency (Days Since Last Order)")
        fig.update_yaxes(title_text="Monetary Spend (₹)", tickprefix="₹")
        return fig

    if chart_key == "rfm_scatter_3d_proj":
        if not scatter or not ml:
            return None
        fig = go.Figure()
        by_seg: Dict[str, List[Dict[str, Any]]] = {}
        color_map = {p["segment_name"]: p["color"] for p in (ml.get("cluster_profiles") or [])}
        for pt in scatter[:1200]:
            by_seg.setdefault(pt["segment_name"], []).append(pt)
        for seg, pts in by_seg.items():
            fig.add_trace(
                go.Scatter3d(
                    x=[p["recency_days"] for p in pts],
                    y=[p["frequency"] for p in pts],
                    z=[p["monetary"] for p in pts],
                    mode="markers",
                    name=seg,
                    marker=dict(size=2.8, opacity=0.72, color=color_map.get(seg, "#64748B")),
                )
            )
        centroids = ml.get("centroids") or []
        if centroids:
            fig.add_trace(
                go.Scatter3d(
                    x=[c["recency_days"] for c in centroids],
                    y=[c["frequency"] for c in centroids],
                    z=[c["monetary"] for c in centroids],
                    mode="markers",
                    name="Centroids",
                    marker=dict(size=7, color="#0F172A", symbol="diamond"),
                )
            )
        fig.update_layout(
            title=dict(text="3D RFM Cluster Space Projection (Static High-Res View)", font=dict(size=12, color=theme["primary"]), x=0.02),
            paper_bgcolor="#FFFFFF",
            width=width,
            height=height + 56,
            margin=dict(l=16, r=16, t=42, b=36),
            scene=dict(
                xaxis_title="Recency (d)",
                yaxis_title="Frequency",
                zaxis_title="Monetary (₹)",
                camera=dict(eye=dict(x=1.85, y=1.75, z=1.3)),
            ),
            legend=dict(orientation="h", yanchor="top", y=-0.03, xanchor="center", x=0.5, font=dict(size=8.2)),
        )
        return fig

    if chart_key == "elbow_curve":
        elbow = ml.get("elbow_data") or []
        if not elbow:
            return None
        sel_k = ml.get("selected_k")
        fig = go.Figure()
        fig.add_trace(
            go.Scatter(
                x=[e["k"] for e in elbow],
                y=[e["inertia"] for e in elbow],
                mode="lines+markers",
                name="WCSS Inertia",
                line=dict(color=theme["accent"], width=2.4),
                marker=dict(size=7),
            )
        )
        if sel_k:
            match = next((e for e in elbow if e["k"] == sel_k), None)
            if match:
                fig.add_trace(
                    go.Scatter(
                        x=[sel_k], y=[match["inertia"]], mode="markers+text",
                        name=f"Selected K={sel_k}",
                        text=[f"K={sel_k}"], textposition="top right",
                        marker=dict(size=12, color=theme["secondary"], line=dict(color="#FFFFFF", width=1.5)),
                    )
                )
        layout = _base_layout("Elbow Method — Inertia (WCSS) vs K", theme, width, height)
        fig.update_layout(**layout)
        fig.update_xaxes(title_text="Number of Clusters (K)", dtick=1)
        fig.update_yaxes(title_text="Inertia (WCSS)")
        return fig

    if chart_key == "silhouette_curve":
        elbow = ml.get("elbow_data") or []
        if not elbow:
            return None
        rec_k = ml.get("recommended_k")
        fig = go.Figure()
        fig.add_trace(
            go.Bar(
                x=[e["k"] for e in elbow],
                y=[e["silhouette"] for e in elbow],
                marker_color=[theme["secondary"] if e["k"] == rec_k else theme["accent"] for e in elbow],
                text=[f"{e['silhouette']:.3f}" for e in elbow],
                textposition="outside",
                textfont=dict(size=9),
                name="Silhouette Score",
            )
        )
        layout = _base_layout("Silhouette Score Evaluation Across Candidate K", theme, width, height)
        fig.update_layout(**layout)
        fig.update_xaxes(title_text="Number of Clusters (K)", dtick=1)
        fig.update_yaxes(title_text="Silhouette Score", range=[0, max(0.7, max(e["silhouette"] for e in elbow) + 0.12)])
        return fig

    return None
