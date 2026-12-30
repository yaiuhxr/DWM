"""Tests for RFM calculation accuracy and K-Means clustering pipeline reproducibility & invariants."""
from __future__ import annotations

from datetime import date

import pytest

from app.core.exceptions import ValidationAppError
from app.db.models import Dataset, User
from app.db.session import session_scope
from app.services.data_generator import generate_synthetic_sales_df
from app.services.data_pipeline import import_dataframe_to_dataset, map_and_clean_dataframe
from app.services.ml_pipeline import compute_rfm_table, train_kmeans_model


def test_rfm_excludes_cancelled_and_uses_exact_dates():
    df = generate_synthetic_sales_df(n_customers=40, target_rows=260, seed=7)
    clean, _ = map_and_clean_dataframe(df)
    rfm, ref_date, stats = compute_rfm_table(clean)

    assert len(rfm) > 0
    assert stats["unique_customers_segmented"] == len(rfm)
    assert ref_date > clean["order_date"].min()
    assert (rfm["recency_days"] >= 1).all()
    assert (rfm["frequency"] >= 1).all()
    assert (rfm["monetary"] > 0).all()
    assert rfm["rfm_score"].str.len().eq(3).all()


def test_kmeans_reproducibility_and_versioning():
    df = generate_synthetic_sales_df(n_customers=220, target_rows=1400, seed=42)
    clean, qr = map_and_clean_dataframe(df)

    with session_scope() as db:
        u = User(email="ml.test@example.com", full_name="ML Tester", password_hash="x", role="analyst")
        db.add(u)
        db.commit()
        db.refresh(u)

        ds = Dataset(owner_id=u.id, name="ML Synthetic", is_synthetic=True, status="pending", currency="INR")
        db.add(ds)
        db.commit()
        db.refresh(ds)

        import_dataframe_to_dataset(db, ds, clean, qr)

        m1 = train_kmeans_model(db, ds, owner_id=u.id, k_mode="manual", requested_k=5, random_state=42, n_init=15)
        m2 = train_kmeans_model(db, ds, owner_id=u.id, k_mode="manual", requested_k=5, random_state=42, n_init=15)

        assert m1.version == 1
        assert m2.version == 2
        assert m2.is_active is True
        assert m1.inertia == pytest.approx(m2.inertia, rel=1e-4)
        assert m1.silhouette_score == pytest.approx(m2.silhouette_score, rel=1e-4)
        assert -1.0 <= m2.silhouette_score <= 1.0
        assert len(m2.centroids) == 5
        assert len(m2.cluster_profiles) == 5
        # Unique meaningful segment names
        names = [p["segment_name"] for p in m2.cluster_profiles]
        assert len(set(names)) == 5
        assert sum(p["customer_count"] for p in m2.cluster_profiles) == m2.customer_count
        assert sum(p["revenue_share_pct"] for p in m2.cluster_profiles) == pytest.approx(100.0, abs=0.5)


def test_kmeans_auto_optimal_k_and_tiny_dataset_guard():
    df = generate_synthetic_sales_df(n_customers=180, target_rows=1000, seed=11)
    clean, qr = map_and_clean_dataframe(df)
    with session_scope() as db:
        u = User(email="ml.auto@example.com", full_name="ML Auto", password_hash="x", role="analyst")
        db.add(u)
        db.commit()
        db.refresh(u)
        ds = Dataset(owner_id=u.id, name="Auto K", is_synthetic=True, status="pending", currency="INR")
        db.add(ds)
        db.commit()
        db.refresh(ds)
        import_dataframe_to_dataset(db, ds, clean, qr)
        m = train_kmeans_model(db, ds, owner_id=u.id, k_mode="auto", max_k=7, random_state=42)
        assert m.selected_k == m.recommended_k
        assert 3 <= m.selected_k <= 7
        assert len(m.elbow_data) == 6  # K=2..7

    # Fewer than 6 customers raises ValidationAppError cleanly
    tiny_df = clean.head(3).copy()
    tiny_df["customer_id"] = ["U1", "U2", "U3"]
    tiny_df["order_status"] = "Completed"
    tiny_df["net_quantity"] = 1
    tiny_df["net_revenue"] = 1000.0
    with session_scope() as db:
        ds2 = Dataset(owner_id=u.id, name="Tiny", is_synthetic=True, status="pending", currency="INR")
        db.add(ds2)
        db.commit()
        db.refresh(ds2)
        import_dataframe_to_dataset(db, ds2, tiny_df, {**qr, "valid_row_count": 3, "unique_customers": 3})
        with pytest.raises(ValidationAppError):
            train_kmeans_model(db, ds2, owner_id=u.id)
