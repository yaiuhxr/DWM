"""Report Studio generation engine: graphical PDF (Jinja2 + Playwright + Plotly/Kaleido),
XLSX with embedded charts, CSV (formula-safe), PNG & SVG exports, plus PyMuPDF QA inspection.
"""
from __future__ import annotations

import base64
from datetime import date, datetime, timedelta, timezone
import re
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import pymupdf as fitz  # PyMuPDF for automated PDF QA verification
import openpyxl
from jinja2 import Environment, FileSystemLoader, select_autoescape
from openpyxl.chart import BarChart, Reference
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from playwright.sync_api import sync_playwright
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import NotFoundError, ValidationAppError
from app.core.logging import get_logger
from app.db.models import CustomerCluster, Dataset, MLModel, Report
from app.services.analytics_service import (
    AnalyticsFilters,
    apply_filters,
    get_active_model,
    get_brand_analytics,
    get_cluster_lookup,
    get_dataset_df,
    get_overview_analytics,
    get_product_analytics,
    get_sales_analytics,
)
from app.services.chart_renderer import build_chart_figure, fig_to_bytes, fig_to_svg_str, get_theme
from app.services.insights_service import generate_business_insights
from app.utils.file_security import safe_resolve_within
from app.utils.formatting import format_inr, format_inr_compact, safe_filename, sanitize_csv_cell

logger = get_logger("retailiq.reports")

ALL_SECTIONS = [
    {"id": "cover", "label": "Cover Page", "description": "Branding, title, dataset info, and generation metadata"},
    {"id": "executive_summary", "label": "Executive Summary", "description": "Headline KPIs, revenue trend, and key statistical findings"},
    {"id": "sales_analytics", "label": "Sales Analytics", "description": "MoM growth, geographic sales, payment & channel mix"},
    {"id": "brand_performance", "label": "Brand Performance", "description": "Brand revenue/profit, market share & comparative matrix"},
    {"id": "product_analytics", "label": "Product Analytics", "description": "Categories, size/colour demand, heatmap & SKU table"},
    {"id": "customer_intelligence", "label": "Customer Intelligence", "description": "Acquisition, retention & top customer profiles"},
    {"id": "kmeans_segmentation", "label": "K-Means Segmentation", "description": "2D/3D RFM scatter, distribution & cluster profiles"},
    {"id": "ml_evaluation", "label": "ML Evaluation & Math", "description": "Elbow, Silhouette, centroids & K-Means equations"},
    {"id": "business_insights", "label": "Business Insights", "description": "Evidence-backed insights and marketing recommendations"},
    {"id": "conclusion", "label": "Conclusion & Limitations", "description": "Strategic priorities, data & model limitations"},
]

REPORT_TEMPLATES: List[Dict[str, Any]] = [
    {
        "id": "comprehensive_bi",
        "name": "Comprehensive Business Intelligence Report",
        "description": "Full multi-page executive, sales, brand, product, customer, K-Means & insights report.",
        "sections": [s["id"] for s in ALL_SECTIONS],
        "default_orientation": "portrait",
    },
    {
        "id": "executive_sales",
        "name": "Executive Sales Report",
        "description": "Concise boardroom snapshot covering KPIs, sales trajectory, brands, and key takeaways.",
        "sections": ["cover", "executive_summary", "sales_analytics", "brand_performance", "business_insights", "conclusion"],
        "default_orientation": "portrait",
    },
    {
        "id": "customer_segmentation",
        "name": "Customer Segmentation Report",
        "description": "Deep dive into RFM behavior, customer clusters, 2D/3D plots, and retention strategies.",
        "sections": ["cover", "executive_summary", "customer_intelligence", "kmeans_segmentation", "business_insights", "conclusion"],
        "default_orientation": "landscape",
    },
    {
        "id": "brand_performance",
        "name": "Brand Performance Report",
        "description": "Side-by-side brand profitability, market share, loyalty, return rate, and growth analysis.",
        "sections": ["cover", "executive_summary", "brand_performance", "sales_analytics", "business_insights"],
        "default_orientation": "landscape",
    },
    {
        "id": "product_analytics",
        "name": "Product Analytics Report",
        "description": "SKU performance, category margins, size/colour demand heatmap, and discount analysis.",
        "sections": ["cover", "executive_summary", "product_analytics", "business_insights"],
        "default_orientation": "portrait",
    },
    {
        "id": "ml_evaluation",
        "name": "Machine Learning Evaluation Report",
        "description": "Elbow method, Silhouette score, centroids, inertia, parameters & K-Means formulation.",
        "sections": ["cover", "kmeans_segmentation", "ml_evaluation", "conclusion"],
        "default_orientation": "portrait",
    },
    {
        "id": "academic_report",
        "name": "Academic Project Report",
        "description": "Presentation-ready academic report with methodology, equations, visualizations & limitations.",
        "sections": [s["id"] for s in ALL_SECTIONS],
        "default_orientation": "portrait",
    },
]

AVAILABLE_CHARTS = [
    {"key": "revenue_trend", "label": "Monthly Revenue vs Profit"},
    {"key": "sales_growth", "label": "MoM Sales Growth"},
    {"key": "geo_sales", "label": "Top States by Revenue"},
    {"key": "brand_revenue", "label": "Brand Revenue & Profit"},
    {"key": "brand_share", "label": "Brand Market Share"},
    {"key": "category_perf", "label": "Category Revenue vs Margin"},
    {"key": "size_colour", "label": "Size & Colour Demand"},
    {"key": "product_heatmap", "label": "Category × Size Heatmap"},
    {"key": "discount_return", "label": "Discount vs Margin"},
    {"key": "customer_acquisition", "label": "Customer Acquisition"},
    {"key": "payment_platform", "label": "Payments & Platforms"},
    {"key": "cluster_distribution", "label": "Cluster Distribution & Revenue"},
    {"key": "rfm_scatter_2d", "label": "K-Means 2D RFM Scatter"},
    {"key": "rfm_scatter_3d_proj", "label": "K-Means 3D RFM Projection"},
    {"key": "elbow_curve", "label": "Elbow Method (WCSS)"},
    {"key": "silhouette_curve", "label": "Silhouette Score Evaluation"},
]


def _jinja_env() -> Environment:
    templates_dir = Path(__file__).resolve().parent.parent / "templates"
    env = Environment(
        loader=FileSystemLoader(str(templates_dir)),
        autoescape=select_autoescape(["html", "xml"]),
    )
    env.filters["inr"] = lambda v: format_inr(v, 0)
    env.filters["inr_compact"] = format_inr_compact
    env.filters["intcomma"] = lambda v: f"{int(v or 0):,}"
    return env


def _parse_filters(config: Dict[str, Any]) -> AnalyticsFilters:
    s_dt = date.fromisoformat(config["start_date"]) if config.get("start_date") else None
    e_dt = date.fromisoformat(config["end_date"]) if config.get("end_date") else None
    return AnalyticsFilters(
        start_date=s_dt,
        end_date=e_dt,
        brands=config.get("brands") or None,
        states=config.get("states") or None,
        categories=config.get("categories") or None,
        segments=config.get("segments") or None,
    )


def _load_logo_data_uri(logo_id: Optional[str], owner_id: str) -> Optional[str]:
    if not logo_id:
        return None
    settings = get_settings()
    safe_id = safe_filename(logo_id, default="")
    if not safe_id.startswith(f"{owner_id[:8]}_"):
        return None
    candidate = safe_resolve_within(settings.logos_dir, settings.logos_dir / safe_id)
    if not candidate.exists():
        return None
    ext = candidate.suffix.lower().lstrip(".")
    mime = "image/jpeg" if ext in ("jpg", "jpeg") else f"image/{ext}"
    b64 = base64.b64encode(candidate.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def _build_report_context(db: Session, dataset: Dataset, config: Dict[str, Any], owner_id: str) -> Dict[str, Any]:
    filters = _parse_filters(config)
    overview = get_overview_analytics(db, dataset, filters)
    sales = get_sales_analytics(db, dataset, filters)
    brands = get_brand_analytics(db, dataset, filters)
    products = get_product_analytics(db, dataset, filters, page=1, page_size=25)
    insights_bundle = generate_business_insights(db, dataset)
    model = get_active_model(db, dataset.id)

    ml_dict: Optional[Dict[str, Any]] = None
    scatter_points: List[Dict[str, Any]] = []
    top_customers: List[Dict[str, Any]] = []

    if model:
        ml_dict = {
            "id": model.id,
            "version": model.version,
            "selected_k": model.selected_k,
            "recommended_k": model.recommended_k,
            "random_state": model.random_state,
            "n_init": model.n_init,
            "inertia": model.inertia,
            "silhouette_score": model.silhouette_score,
            "calinski_harabasz": model.calinski_harabasz,
            "davies_bouldin": model.davies_bouldin,
            "iterations_run": model.iterations_run,
            "training_time_ms": model.training_time_ms,
            "customer_count": model.customer_count,
            "elbow_data": model.elbow_data or [],
            "centroids": model.centroids or [],
            "cluster_profiles": model.cluster_profiles or [],
        }
        q = db.query(CustomerCluster).filter(CustomerCluster.model_id == model.id)
        if filters.segments:
            q = q.filter(CustomerCluster.segment_name.in_(filters.segments))
        rows = q.order_by(CustomerCluster.monetary.desc()).limit(1500).all()
        scatter_points = [
            {
                "customer_id": r.customer_id,
                "segment_name": r.segment_name,
                "recency_days": r.recency_days,
                "frequency": r.frequency,
                "monetary": r.monetary,
                "pca_x": r.pca_x,
                "pca_y": r.pca_y,
            }
            for r in rows
        ]
        top_customers = [
            {
                "customer_id": r.customer_id,
                "city": r.city or "Unknown",
                "state": r.state or "Unknown",
                "segment_name": r.segment_name,
                "rfm_score": r.rfm_score,
                "recency_days": r.recency_days,
                "frequency": r.frequency,
                "monetary": r.monetary,
                "preferred_brand": r.preferred_brand or "N/A",
            }
            for r in rows[:12]
        ]

    dmin = filters.start_date.isoformat() if filters.start_date else (dataset.date_min.isoformat() if dataset.date_min else "N/A")
    dmax = filters.end_date.isoformat() if filters.end_date else (dataset.date_max.isoformat() if dataset.date_max else "N/A")
    tpl = next((t for t in REPORT_TEMPLATES if t["id"] == config.get("template_id")), REPORT_TEMPLATES[0])
    requested_sections = config.get("sections") or tpl["sections"]
    valid_ids = {s["id"] for s in ALL_SECTIONS}
    ordered_sections = [s for s in requested_sections if s in valid_ids]
    if not ordered_sections:
        ordered_sections = list(tpl["sections"])

    return {
        "title": config.get("title") or "RetailIQ Business Intelligence Report",
        "subtitle": config.get("subtitle"),
        "template_name": tpl["name"],
        "orientation": config.get("orientation", "portrait"),
        "theme_id": config.get("theme", "navy_blue"),
        "theme": get_theme(config.get("theme", "navy_blue")),
        "sections": ordered_sections,
        "ordered_body_sections": [s for s in ordered_sections if s != "cover"],
        "dataset": {
            "id": dataset.id,
            "name": dataset.name,
            "is_synthetic": dataset.is_synthetic,
            "data_version": dataset.data_version,
        },
        "filters": filters.to_display_dict(),
        "period_label": f"{dmin} to {dmax}",
        "prepared_by": config.get("prepared_by") or "RetailIQ Analytics",
        "generated_at": datetime.now(timezone.utc).strftime("%d %b %Y, %H:%M UTC"),
        "logo_data_uri": _load_logo_data_uri(config.get("logo_id"), owner_id),
        "overview": overview,
        "kpis": overview["kpis"],
        "sales": sales,
        "brands": brands,
        "products": products,
        "ml_model": ml_dict,
        "scatter_points": scatter_points,
        "top_customers": top_customers,
        "insights_list": insights_bundle.get("insights", []),
    }


def _render_charts_for_sections(context: Dict[str, Any], progress_cb=None) -> Dict[str, str]:
    """Render SVG charts (and base64 PNG for 3D projection) strictly for selected sections."""
    needed: List[str] = []
    sec_set = set(context["sections"])
    if "executive_summary" in sec_set or "sales_analytics" in sec_set:
        needed.append("revenue_trend")
    if "sales_analytics" in sec_set:
        needed.extend(["sales_growth", "geo_sales", "payment_platform"])
    if "brand_performance" in sec_set:
        needed.extend(["brand_revenue", "brand_share"])
    if "product_analytics" in sec_set:
        needed.extend(["category_perf", "size_colour", "product_heatmap", "discount_return"])
    if "customer_intelligence" in sec_set:
        needed.append("customer_acquisition")
    if "kmeans_segmentation" in sec_set and context.get("ml_model"):
        needed.extend(["cluster_distribution", "rfm_scatter_2d", "rfm_scatter_3d_proj"])
    if "ml_evaluation" in sec_set and context.get("ml_model"):
        needed.extend(["elbow_curve", "silhouette_curve"])

    wide = 940 if context["orientation"] == "landscape" else 760
    half = 470 if context["orientation"] == "landscape" else 520

    charts_out: Dict[str, str] = {}
    unique_needed = list(dict.fromkeys(needed))
    for i, ckey in enumerate(unique_needed):
        if progress_cb:
            pct = 20 + int(((i + 1) / max(len(unique_needed), 1)) * 42)
            progress_cb(pct, f"Rendering visualization: {ckey.replace('_', ' ')}...")
        w = half if ckey in ("sales_growth", "geo_sales", "size_colour", "discount_return", "rfm_scatter_2d", "rfm_scatter_3d_proj", "elbow_curve", "silhouette_curve") else wide
        h = 310 if ckey in ("revenue_trend", "brand_revenue", "cluster_distribution", "product_heatmap") else 270
        fig = build_chart_figure(ckey, context, theme_id=context["theme_id"], width=w, height=h)
        if fig is None:
            continue
        try:
            if ckey == "rfm_scatter_3d_proj":
                png_b = fig_to_bytes(fig, fmt="png", scale=2.0)
                charts_out[ckey] = "data:image/png;base64," + base64.b64encode(png_b).decode("ascii")
            else:
                charts_out[ckey] = fig_to_svg_str(fig)
        except Exception as exc:
            logger.warning("Chart %s failed to render: %s", ckey, exc)
    return charts_out


def render_html_preview(db: Session, dataset: Dataset, config: Dict[str, Any], owner_id: str) -> str:
    """Render an interactive HTML preview of the report (uses fast SVG charts)."""
    context = _build_report_context(db, dataset, config, owner_id)
    context["charts"] = _render_charts_for_sections(context)
    template = _jinja_env().get_template("report_template.html")
    return template.render(**context)


def _html_to_pdf_playwright(html_content: str, output_path: Path, orientation: str = "portrait", timeout_s: int = 180) -> None:
    """Render HTML to selectable, vector-sharp PDF using Playwright headless Chromium (with Chrome fallback)."""
    timeout_ms = timeout_s * 1000
    with sync_playwright() as p:
        browser = None
        try:
            try:
                browser = p.chromium.launch(headless=True)
            except Exception:
                # Fallback to system Google Chrome / Edge on Windows when Playwright bundled chromium is absent
                try:
                    browser = p.chromium.launch(headless=True, channel="chrome")
                except Exception:
                    browser = p.chromium.launch(headless=True, channel="msedge")

            page = browser.new_page()
            page.set_content(html_content, wait_until="load", timeout=timeout_ms)
            page.emulate_media(media="print")
            page.pdf(
                path=str(output_path),
                format="A4",
                landscape=(orientation == "landscape"),
                print_background=True,
                prefer_css_page_size=True,
            )
        finally:
            if browser:
                browser.close()


def run_pdf_qa_checks(pdf_path: Path, context: Dict[str, Any]) -> Dict[str, Any]:
    """Inspect generated PDF using PyMuPDF for validity, page count, text searchability, blanks, and charts."""
    checks: Dict[str, Any] = {
        "valid_pdf": False,
        "page_count": 0,
        "blank_pages": [],
        "selectable_chars": 0,
        "charts_embedded": len(context.get("charts") or {}),
        "dataset_name_present": False,
        "page_numbering_present": False,
        "warnings": [],
    }
    if not pdf_path.exists() or pdf_path.stat().st_size < 100:
        checks["warnings"].append("Generated PDF file is missing or unexpectedly small.")
        return checks
    raw_head = pdf_path.read_bytes()[:5]
    if raw_head != b"%PDF-":
        checks["warnings"].append("PDF header signature invalid.")
        return checks

    doc = fitz.open(str(pdf_path))
    try:
        checks["valid_pdf"] = True
        checks["page_count"] = doc.page_count
        all_text_parts = []
        for idx, page in enumerate(doc):
            txt = page.get_text("text") or ""
            all_text_parts.append(txt)
            if len(txt.strip()) < 15 and len(page.get_images()) == 0 and len(page.get_drawings()) < 5:
                checks["blank_pages"].append(idx + 1)
        full_text = "\n".join(all_text_parts)
        checks["selectable_chars"] = len(full_text)
        checks["dataset_name_present"] = context["dataset"]["name"][:25] in full_text
        checks["page_numbering_present"] = bool(re.search(r"Page\s+\d+\s+of\s+\d+", full_text)) or doc.page_count == 1
        if checks["blank_pages"]:
            checks["warnings"].append(f"Detected potential blank page(s): {checks['blank_pages']}")
        if checks["selectable_chars"] < 100:
            checks["warnings"].append("Low selectable text count detected.")
    finally:
        doc.close()
    checks["passed"] = checks["valid_pdf"] and not checks["blank_pages"] and checks["page_count"] >= 1
    return checks


def _build_xlsx_report(db: Session, dataset: Dataset, context: Dict[str, Any], output_path: Path) -> None:
    """Create professionally formatted Excel workbook with native charts & filtered analytical sheets."""
    wb = openpyxl.Workbook()
    header_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True, size=10)
    title_font = Font(color="0F172A", bold=True, size=14)
    zebra_fill = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid")

    def _style_sheet(ws, headers: List[str], rows: List[List[Any]], title: str) -> None:
        ws.append([title])
        ws["A1"].font = title_font
        ws.append([f"Dataset: {dataset.name} | Period: {context['period_label']} | Synthetic Demo: {'Yes' if dataset.is_synthetic else 'No'}"])
        ws.append([])
        ws.append(headers)
        hdr_row = 4
        for col_idx in range(1, len(headers) + 1):
            c = ws.cell(row=hdr_row, column=col_idx)
            c.fill = header_fill
            c.font = header_font
            c.alignment = Alignment(horizontal="center" if col_idx > 1 else "left", vertical="center")
        for r_idx, r_data in enumerate(rows, start=5):
            sanitized = [sanitize_csv_cell(v) for v in r_data]
            ws.append(sanitized)
            if r_idx % 2 == 0:
                for col_idx in range(1, len(headers) + 1):
                    ws.cell(row=r_idx, column=col_idx).fill = zebra_fill
        # Auto-size columns reasonably
        for col_idx in range(1, len(headers) + 1):
            col_letter = get_column_letter(col_idx)
            ws.column_dimensions[col_letter].width = max(14, min(32, len(str(headers[col_idx - 1])) + 6))
        ws.freeze_panes = "A5"

    # 1. Executive Summary
    ws1 = wb.active
    ws1.title = "Executive Summary"
    k = context["kpis"]
    kpi_rows = [
        ["Total Net Revenue (INR)", k["total_revenue"]],
        ["Total Profit (INR)", k["total_profit"]],
        ["Profit Margin (%)", k["profit_margin_pct"]],
        ["Active Customers", k["total_customers"]],
        ["Total Orders", k["total_orders"]],
        ["Average Order Value (INR)", k["average_order_value"]],
        ["Net Units Sold", k["total_products_sold"]],
        ["Repeat Purchase Rate (%)", k["repeat_purchase_rate_pct"]],
        ["Return Rate (%)", k["return_rate_pct"]],
        ["Best-Performing Brand", k["best_performing_brand"]],
        ["Revenue Growth (%)", k["revenue_growth_pct"]],
    ]
    _style_sheet(ws1, ["Metric", "Value"], kpi_rows, context["title"])

    # 2. Brand Performance + Native Bar Chart
    ws2 = wb.create_sheet("Brand Performance")
    brand_rows = [
        [b["brand_name"], b["revenue"], b["profit"], b["margin_pct"], b["market_share_pct"], b["units_sold"], b["asp"], b["loyalty_rate_pct"], b["return_rate_pct"], b["growth_pct"]]
        for b in context["brands"]["brands"]
    ]
    _style_sheet(
        ws2,
        ["Brand", "Revenue (INR)", "Profit (INR)", "Margin %", "Share %", "Units", "ASP (INR)", "Loyalty %", "Return %", "Growth %"],
        brand_rows,
        "Brand Performance Comparison",
    )
    if brand_rows:
        chart = BarChart()
        chart.title = "Brand Revenue vs Profit (INR)"
        chart.y_axis.title = "INR"
        data_ref = Reference(ws2, min_col=2, max_col=3, min_row=4, max_row=4 + len(brand_rows))
        cats_ref = Reference(ws2, min_col=1, min_row=5, max_row=4 + len(brand_rows))
        chart.add_data(data_ref, titles_from_data=True)
        chart.set_categories(cats_ref)
        chart.width = 22
        chart.height = 11
        ws2.add_chart(chart, f"A{len(brand_rows) + 7}")

    # 3. Monthly Trends + Chart
    ws3 = wb.create_sheet("Monthly Trends")
    m_rows = [
        [m["period"], m["revenue"], m["profit"], m["orders"], m["units"]]
        for m in context["overview"]["trends"]["monthly"]
    ]
    _style_sheet(ws3, ["Month", "Revenue (INR)", "Profit (INR)", "Orders", "Units"], m_rows, "Monthly Sales Trend")
    if m_rows:
        chart2 = BarChart()
        chart2.title = "Monthly Net Revenue & Profit"
        d_ref = Reference(ws3, min_col=2, max_col=3, min_row=4, max_row=4 + len(m_rows))
        c_ref = Reference(ws3, min_col=1, min_row=5, max_row=4 + len(m_rows))
        chart2.add_data(d_ref, titles_from_data=True)
        chart2.set_categories(c_ref)
        chart2.width = 24
        chart2.height = 11
        ws3.add_chart(chart2, f"A{len(m_rows) + 7}")

    # 4. Product Performance
    ws4 = wb.create_sheet("Products")
    p_rows = [
        [p["product_id"], p["product_name"], p["brand_name"], p["tshirt_category"], p["units"], p["revenue"], p["profit"], p["margin_pct"], p["return_rate_pct"], p["avg_rating"]]
        for p in context["products"]["items"]
    ]
    _style_sheet(
        ws4,
        ["Product ID", "Product Name", "Brand", "Category", "Units", "Revenue (INR)", "Profit (INR)", "Margin %", "Return %", "Rating"],
        p_rows,
        "Top T-Shirt Products",
    )

    # 5. Customer Segments
    ml = context.get("ml_model")
    if ml and ml.get("cluster_profiles"):
        ws5 = wb.create_sheet("K-Means Segments")
        s_rows = [
            [p["segment_name"], p["customer_count"], p["customer_share_pct"], p["avg_recency_days"], p["avg_frequency"], p["avg_monetary"], p["total_revenue"], p["revenue_share_pct"], p["top_brand"]]
            for p in ml["cluster_profiles"]
        ]
        _style_sheet(
            ws5,
            ["Segment", "Customers", "Cust Share %", "Avg Recency (d)", "Avg Freq", "Avg Monetary (INR)", "Total Revenue (INR)", "Rev Share %", "Top Brand"],
            s_rows,
            f"K-Means Segments (v{ml['version']}, K={ml['selected_k']}, Silhouette={ml['silhouette_score']:.3f})",
        )

    # 6. Filtered Raw Data sample (capped at 10,000 rows for snappy XLSX download)
    ws6 = wb.create_sheet("Filtered Sales Data")
    df_full = get_dataset_df(db, dataset)
    model = get_active_model(db, dataset.id)
    cmap = get_cluster_lookup(db, dataset.id, model.id if model else None)
    df_f = apply_filters(df_full, _parse_filters(context["filters"]), cmap).head(10000)
    raw_headers = ["order_date", "order_id", "customer_id", "city", "state", "brand_name", "product_id", "tshirt_category", "colour", "size", "quantity", "unit_price", "discount_pct", "net_revenue", "profit", "order_status", "payment_method", "ecommerce_platform"]
    raw_rows = [[str(getattr(r, h)) if h == "order_date" else getattr(r, h) for h in raw_headers] for r in df_f.itertuples(index=False)]
    _style_sheet(ws6, raw_headers, raw_rows, "Filtered Sales Records (up to 10,000 rows)")

    wb.save(str(output_path))


def _build_csv_export(db: Session, dataset: Dataset, config: Dict[str, Any], output_path: Path) -> None:
    df_full = get_dataset_df(db, dataset)
    model = get_active_model(db, dataset.id)
    cmap = get_cluster_lookup(db, dataset.id, model.id if model else None)
    df_f = apply_filters(df_full, _parse_filters(config), cmap).copy()
    if "order_date_dt" in df_f.columns:
        df_f = df_f.drop(columns=["order_date_dt", "year", "month_key"])
    for col in df_f.select_dtypes(include=["object", "string"]).columns:
        df_f[col] = df_f[col].apply(sanitize_csv_cell)
    df_f.to_csv(str(output_path), index=False, encoding="utf-8")


def generate_report_artifact(
    db: Session,
    report_id: str,
    progress_cb: Optional[Callable[[int, str], None]] = None,
) -> Dict[str, Any]:
    """Execute persistent report artifact build (PDF/XLSX/CSV/PNG/SVG)."""
    settings = get_settings()
    report = db.query(Report).filter(Report.id == report_id).first()
    if not report:
        raise NotFoundError("Report record not found.")

    dataset = db.query(Dataset).filter(Dataset.id == report.dataset_id, Dataset.owner_id == report.owner_id).first()
    if not dataset:
        raise NotFoundError("Associated dataset no longer exists.")

    config = report.config or {}
    report.status = "running"
    report.progress = 5
    db.commit()

    try:
        if progress_cb:
            progress_cb(10, "Computing dataset snapshot analytics...")
        context = _build_report_context(db, dataset, config, report.owner_id)
        safe_base = safe_filename(report.title, "retailiq_report")
        ext = report.export_format.lower()
        out_name = f"{safe_base}_{report.id[:8]}.{ext}"
        out_path = safe_resolve_within(settings.reports_dir, settings.reports_dir / out_name)

        qa_summary: Dict[str, Any] = {}
        page_count = 0

        if ext == "pdf":
            charts = _render_charts_for_sections(context, progress_cb=progress_cb)
            context["charts"] = charts
            if progress_cb:
                progress_cb(68, "Composing print-optimized HTML report...")
            html_content = _jinja_env().get_template("report_template.html").render(**context)
            if progress_cb:
                progress_cb(78, "Rendering vector PDF via headless Chromium...")
            _html_to_pdf_playwright(
                html_content,
                out_path,
                orientation=report.orientation,
                timeout_s=settings.report_timeout_seconds,
            )
            if progress_cb:
                progress_cb(92, "Running automated PDF quality assurance checks...")
            qa_summary = run_pdf_qa_checks(out_path, context)
            page_count = int(qa_summary.get("page_count", 0))

        elif ext == "xlsx":
            if progress_cb:
                progress_cb(45, "Building multi-sheet Excel workbook with charts...")
            _build_xlsx_report(db, dataset, context, out_path)
            qa_summary = {"valid_file": out_path.exists(), "format": "xlsx"}

        elif ext == "csv":
            if progress_cb:
                progress_cb(55, "Exporting formula-safe filtered CSV data...")
            _build_csv_export(db, dataset, config, out_path)
            qa_summary = {"valid_file": out_path.exists(), "format": "csv"}

        elif ext in ("png", "svg"):
            ckey = config.get("chart_key") or "revenue_trend"
            if progress_cb:
                progress_cb(50, f"Rendering {ckey} as high-resolution {ext.upper()}...")
            fig = build_chart_figure(ckey, context, theme_id=report.theme, width=1080, height=540)
            if fig is None:
                raise ValidationAppError(f"Chart '{ckey}' cannot be rendered for the selected dataset or filters.")
            data = fig_to_bytes(fig, fmt=ext, scale=2.5)
            out_path.write_bytes(data)
            qa_summary = {"valid_file": True, "format": ext, "chart_key": ckey, "bytes": len(data)}

        else:
            raise ValidationAppError(f"Unsupported export format: {ext}")

        report.status = "completed"
        report.progress = 100
        report.file_path = str(out_path)
        report.file_name = out_name
        report.file_size_bytes = out_path.stat().st_size if out_path.exists() else 0
        report.page_count = page_count
        report.qa_summary = qa_summary
        report.dataset_snapshot_version = dataset.data_version
        report.expires_at = datetime.now(timezone.utc) + timedelta(days=settings.report_retention_days)
        report.completed_at = datetime.now(timezone.utc)
        report.error_message = None
        db.commit()

        if progress_cb:
            progress_cb(100, f"Report ready ({report.file_size_bytes / 1024:.1f} KB).")
        return {
            "report_id": report.id,
            "file_name": report.file_name,
            "file_size_bytes": report.file_size_bytes,
            "page_count": page_count,
            "qa_passed": qa_summary.get("passed", qa_summary.get("valid_file", True)),
        }
    except Exception as exc:
        report.status = "failed"
        report.error_message = str(exc)[:300]
        report.completed_at = datetime.now(timezone.utc)
        db.commit()
        raise


def cleanup_expired_reports(db: Session) -> int:
    """Remove expired report artifacts from disk according to configured retention policy."""
    now = datetime.now(timezone.utc)
    expired = db.query(Report).filter(Report.expires_at.is_not(None), Report.expires_at < now).all()
    count = 0
    for r in expired:
        if r.file_path:
            try:
                p = Path(r.file_path)
                if p.exists():
                    p.unlink()
            except Exception:
                pass
            r.file_path = None
        db.delete(r)
        count += 1
    if count:
        db.commit()
    return count
