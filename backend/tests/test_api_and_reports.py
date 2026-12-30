"""End-to-end API tests: analytics accuracy, empty states, insights, and graphical PDF/XLSX/CSV/SVG/PNG reports."""
from __future__ import annotations

from pathlib import Path

import openpyxl
import pymupdf as fitz
import pytest

from app.db.models import Dataset, User
from app.db.session import session_scope
from app.services.data_generator import generate_synthetic_sales_df
from app.services.data_pipeline import import_dataframe_to_dataset, map_and_clean_dataframe
from app.services.ml_pipeline import train_kmeans_model
from app.services.report_service import generate_report_artifact
from tests.conftest import auth_headers, register_user


def _seed_user_with_dataset(email: str, n_customers: int = 180, target_rows: int = 1200):
    from app.core.security import create_access_token, hash_password

    df = generate_synthetic_sales_df(n_customers=n_customers, target_rows=target_rows, seed=21)
    clean, qr = map_and_clean_dataframe(df)
    with session_scope() as db:
        u = User(email=email, full_name="Analytics Tester", password_hash=hash_password("TestPass!99"), role="analyst")
        db.add(u)
        db.commit()
        db.refresh(u)
        ds = Dataset(owner_id=u.id, name="Test Multi-Brand T-Shirts", is_synthetic=True, status="pending", currency="INR")
        db.add(ds)
        db.commit()
        db.refresh(ds)
        import_dataframe_to_dataset(db, ds, clean, qr)
        u.active_dataset_id = ds.id
        db.commit()
        mdl = train_kmeans_model(db, ds, owner_id=u.id, k_mode="manual", requested_k=5, random_state=42, n_init=10)
        token = create_access_token(u.id, u.role, u.token_version)
        return u.id, ds.id, mdl.id, token, clean


def test_health_ready_and_empty_dataset_graceful(client):
    assert client.get("/api/v1/health").status_code == 200
    ready = client.get("/api/v1/ready")
    assert ready.status_code == 200
    assert ready.json()["database"] == "connected"

    empty_user = register_user(client, "empty.ws@example.com")
    # Graceful 404, never 500
    ov = client.get("/api/v1/analytics/overview", headers=auth_headers(empty_user["access_token"]))
    assert ov.status_code == 404


def test_analytics_accuracy_and_filters(client):
    _uid, ds_id, _mid, token, clean = _seed_user_with_dataset("acc.test@example.com")
    hdrs = auth_headers(token)

    ov_resp = client.get("/api/v1/analytics/overview", headers=hdrs)
    assert ov_resp.status_code == 200
    ov = ov_resp.json()
    k = ov["kpis"]

    expected_rev = float(clean["net_revenue"].sum())
    expected_prof = float(clean["profit"].sum())
    assert k["total_revenue"] == pytest.approx(expected_rev, rel=1e-4)
    assert k["total_profit"] == pytest.approx(expected_prof, rel=1e-4)

    # Brand share sums to 100%
    brands = client.get("/api/v1/analytics/brands", headers=hdrs).json()["brands"]
    assert len(brands) == 10
    assert sum(b["market_share_pct"] for b in brands) == pytest.approx(100.0, abs=0.5)

    # Filtered brand matches exact slice
    nike_rev_expected = float(clean.loc[clean["brand_name"] == "Nike", "net_revenue"].sum())
    ov_nike = client.get("/api/v1/analytics/overview?brands=Nike", headers=hdrs).json()
    assert ov_nike["kpis"]["total_revenue"] == pytest.approx(nike_rev_expected, rel=1e-4)

    # Products pagination & sorting
    prods = client.get("/api/v1/analytics/products?page=1&page_size=10&sort_by=revenue&sort_dir=desc", headers=hdrs).json()
    assert len(prods["items"]) == 10
    revs = [p["revenue"] for p in prods["items"]]
    assert revs == sorted(revs, reverse=True)

    # Customers & profile detail
    custs = client.get("/api/v1/customers?page=1&page_size=5", headers=hdrs).json()
    assert custs["has_ml_model"] is True
    cid = custs["items"][0]["customer_id"]
    prof = client.get(f"/api/v1/customers/{cid}", headers=hdrs)
    assert prof.status_code == 200
    assert prof.json()["customer_id"] == cid

    # Automated insights contain supporting evidence
    ins = client.get("/api/v1/insights", headers=hdrs).json()
    assert len(ins["insights"]) >= 5
    for item in ins["insights"]:
        assert len(item["evidence"]) >= 2
        assert item["epistemic_note"]

    # ML endpoints
    assert client.get("/api/v1/ml/active", headers=hdrs).json()["has_model"] is True
    assert len(client.get("/api/v1/ml/scatter", headers=hdrs).json()["points"]) > 0
    assert len(client.get("/api/v1/ml/explain", headers=hdrs).json()["steps"]) == 6


def test_graphical_pdf_xlsx_csv_svg_png_exports_and_qa(client):
    uid, ds_id, mid, token, _clean = _seed_user_with_dataset("pdf.test@example.com")
    other = register_user(client, "other.viewer@example.com")

    # Test real PDF generation directly (synchronous for deterministic CI verification) + QA inspection
    from app.db.models import Report

    with session_scope() as db:
        pdf_rep = Report(
            owner_id=uid,
            dataset_id=ds_id,
            model_id=mid,
            title="QA Comprehensive BI Report",
            template_id="comprehensive_bi",
            export_format="pdf",
            orientation="portrait",
            theme="navy_blue",
            config={
                "title": "QA Comprehensive BI Report",
                "template_id": "comprehensive_bi",
                "export_format": "pdf",
                "orientation": "portrait",
                "theme": "navy_blue",
                "sections": ["cover", "executive_summary", "brand_performance", "kmeans_segmentation", "ml_evaluation", "business_insights", "conclusion"],
            },
        )
        db.add(pdf_rep)
        db.commit()
        db.refresh(pdf_rep)
        pdf_id = pdf_rep.id

        res_pdf = generate_report_artifact(db, pdf_id)
        assert res_pdf["page_count"] >= 4
        assert res_pdf["qa_passed"] is True

        db.refresh(pdf_rep)
        assert Path(pdf_rep.file_path).exists()
        assert Path(pdf_rep.file_path).read_bytes()[:5] == b"%PDF-"
        doc = fitz.open(pdf_rep.file_path)
        full_text = "\n".join(p.get_text("text") for p in doc)
        doc.close()
        assert "RetailIQ" in full_text
        assert "Test Multi-Brand T-Shirts" in full_text
        assert "Silhouette" in full_text

    # Owner downloads PDF cleanly; other user blocked (404)
    dl_ok = client.get(f"/api/v1/reports/{pdf_id}/download", headers=auth_headers(token))
    assert dl_ok.status_code == 200
    assert dl_ok.content[:5] == b"%PDF-"
    assert client.get(f"/api/v1/reports/{pdf_id}/download", headers=auth_headers(other["access_token"])).status_code == 404

    # XLSX workbook with native chart
    with session_scope() as db:
        x_rep = Report(owner_id=uid, dataset_id=ds_id, model_id=mid, title="QA Excel", template_id="executive_sales", export_format="xlsx", config={"title": "QA Excel", "export_format": "xlsx"})
        db.add(x_rep)
        db.commit()
        db.refresh(x_rep)
        generate_report_artifact(db, x_rep.id)
        db.refresh(x_rep)
        wb = openpyxl.load_workbook(x_rep.file_path)
        assert "Executive Summary" in wb.sheetnames
        assert "Brand Performance" in wb.sheetnames
        assert len(wb["Brand Performance"]._charts) >= 1

        # CSV export
        c_rep = Report(owner_id=uid, dataset_id=ds_id, model_id=mid, title="QA CSV", template_id="executive_sales", export_format="csv", config={"title": "QA CSV", "export_format": "csv"})
        db.add(c_rep)
        db.commit()
        db.refresh(c_rep)
        generate_report_artifact(db, c_rep.id)
        db.refresh(c_rep)
        assert Path(c_rep.file_path).stat().st_size > 1000

        # SVG chart export
        s_rep = Report(owner_id=uid, dataset_id=ds_id, model_id=mid, title="QA SVG", template_id="executive_sales", export_format="svg", config={"title": "QA SVG", "export_format": "svg", "chart_key": "brand_revenue"})
        db.add(s_rep)
        db.commit()
        db.refresh(s_rep)
        generate_report_artifact(db, s_rep.id)
        db.refresh(s_rep)
        assert b"<svg" in Path(s_rep.file_path).read_bytes()
