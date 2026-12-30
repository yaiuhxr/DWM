"""K-Means Clustering & RFM Customer Segmentation Machine Learning Pipeline.

K-Means is strictly the sole ML algorithm used for customer segmentation.
All metrics, cluster profiles, centroids, and segment assignments are computed
directly from the dataset — never hardcoded or fabricated.
"""
from __future__ import annotations

import threading
import time
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import joblib
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.metrics import calinski_harabasz_score, davies_bouldin_score, silhouette_score
from sklearn.preprocessing import StandardScaler
from sqlalchemy import func, insert
from sqlalchemy.orm import Session

from app.core.cache import analytics_cache
from app.core.config import get_settings
from app.core.exceptions import ConflictError, ValidationAppError
from app.core.logging import get_logger
from app.db.models import CustomerCluster, Dataset, MLModel, SalesRecord

logger = get_logger("retailiq.ml")

# Concurrency-safe lock registry keyed by dataset_id
_TRAINING_LOCKS_GUARD = threading.Lock()
_TRAINING_LOCKS: Dict[str, threading.Lock] = {}

SEGMENT_COLORS: Dict[str, str] = {
    "Premium Customers": "#2563EB",
    "Loyal Customers": "#059669",
    "Regular Shoppers": "#0891B2",
    "Budget-Conscious Customers": "#D97706",
    "At-Risk Customers": "#DC2626",
    "Recently Acquired Customers": "#7C3AED",
    "High-Value Dormant": "#BE123C",
    "Growth Potential": "#4F46E5",
    "Core Value Shoppers": "#0D9488",
    "Occasional Buyers": "#64748B",
}


def _get_dataset_lock(dataset_id: str) -> threading.Lock:
    with _TRAINING_LOCKS_GUARD:
        lock = _TRAINING_LOCKS.get(dataset_id)
        if lock is None:
            lock = threading.Lock()
            _TRAINING_LOCKS[dataset_id] = lock
        return lock


def load_sales_df_for_ml(db: Session, dataset_id: str) -> pd.DataFrame:
    rows = (
        db.query(
            SalesRecord.customer_id,
            SalesRecord.order_id,
            SalesRecord.order_date,
            SalesRecord.order_status,
            SalesRecord.net_quantity,
            SalesRecord.net_revenue,
            SalesRecord.profit,
            SalesRecord.city,
            SalesRecord.state,
            SalesRecord.brand_name,
            SalesRecord.tshirt_category,
        )
        .filter(SalesRecord.dataset_id == dataset_id)
        .all()
    )
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame(
        rows,
        columns=[
            "customer_id",
            "order_id",
            "order_date",
            "order_status",
            "net_quantity",
            "net_revenue",
            "profit",
            "city",
            "state",
            "brand_name",
            "tshirt_category",
        ],
    )


def _safe_qcut_score(series: pd.Series, ascending: bool = True) -> pd.Series:
    """Compute 1..5 quintile scores safely even with heavy ties or tiny datasets."""
    n = len(series)
    if n == 0:
        return pd.Series(dtype=int)
    ranks = series.rank(method="first", ascending=ascending)
    try:
        bins = min(5, max(1, n))
        labels = list(range(1, bins + 1))
        scores = pd.qcut(ranks, q=bins, labels=labels)
        return scores.astype(int)
    except Exception:
        return pd.Series([3] * n, index=series.index, dtype=int)


def compute_rfm_table(sales_df: pd.DataFrame) -> Tuple[pd.DataFrame, date, Dict[str, Any]]:
    """Aggregate completed transactions into customer-level RFM features."""
    if sales_df.empty:
        raise ValidationAppError("Dataset contains no sales records to train K-Means.")

    total_rows = len(sales_df)
    # Include Completed and Partially Returned orders where customer kept >= 1 unit and paid > 0
    valid_mask = (
        sales_df["order_status"].isin(["Completed", "Partially Returned"])
        & (sales_df["net_quantity"] > 0)
        & (sales_df["net_revenue"] > 0)
    )
    completed = sales_df.loc[valid_mask].copy()
    if completed.empty:
        raise ValidationAppError(
            "No completed revenue-generating orders found for RFM calculation."
        )

    completed["order_date_dt"] = pd.to_datetime(completed["order_date"])
    max_date = completed["order_date_dt"].max().date()
    reference_date = max_date + timedelta(days=1)

    # Customer-level RFM aggregation
    grouped = (
        completed.groupby("customer_id", as_index=False)
        .agg(
            last_purchase_dt=("order_date_dt", "max"),
            frequency=("order_id", "nunique"),
            monetary=("net_revenue", "sum"),
            total_profit=("profit", "sum"),
            total_units=("net_quantity", "sum"),
        )
    )
    grouped["recency_days"] = (pd.Timestamp(reference_date) - grouped["last_purchase_dt"]).dt.days.astype(float)
    grouped["last_purchase_date"] = grouped["last_purchase_dt"].dt.date
    grouped["monetary"] = grouped["monetary"].round(2)
    grouped["total_profit"] = grouped["total_profit"].round(2)
    grouped["avg_order_value"] = (grouped["monetary"] / grouped["frequency"].clip(lower=1)).round(2)

    # Most frequent city/state, preferred brand, preferred category
    def _mode_col(col: str) -> pd.Series:
        counts = completed.groupby(["customer_id", col], as_index=False).size()
        counts = counts.sort_values(["customer_id", "size"], ascending=[True, False])
        return counts.drop_duplicates("customer_id").set_index("customer_id")[col]

    grouped["city"] = grouped["customer_id"].map(_mode_col("city")).fillna("Unknown")
    grouped["state"] = grouped["customer_id"].map(_mode_col("state")).fillna("Unknown")
    grouped["preferred_brand"] = grouped["customer_id"].map(_mode_col("brand_name")).fillna("Unknown")
    grouped["preferred_category"] = grouped["customer_id"].map(_mode_col("tshirt_category")).fillna("Unknown")

    # RFM 1-5 quintile scores (lower recency is better => higher R score!)
    grouped["r_score"] = _safe_qcut_score(grouped["recency_days"], ascending=False)
    grouped["f_score"] = _safe_qcut_score(grouped["frequency"], ascending=True)
    grouped["m_score"] = _safe_qcut_score(grouped["monetary"], ascending=True)
    grouped["rfm_score"] = (
        grouped["r_score"].astype(str)
        + grouped["f_score"].astype(str)
        + grouped["m_score"].astype(str)
    )

    stats = {
        "total_sales_rows": int(total_rows),
        "completed_rows_used": int(len(completed)),
        "excluded_non_completed_rows": int(total_rows - len(completed)),
        "unique_customers_segmented": int(len(grouped)),
        "reference_date": reference_date.isoformat(),
        "missing_values_filled": int(grouped[["recency_days", "frequency", "monetary"]].isna().sum().sum()),
    }
    return grouped.drop(columns=["last_purchase_dt"]), reference_date, stats


def _handle_outliers(
    features_df: pd.DataFrame, method: str = "winsorize_iqr"
) -> Tuple[np.ndarray, bool, Dict[str, Any]]:
    """Apply reproducible outlier capping / optional log1p transform prior to StandardScaler."""
    raw = features_df[["recency_days", "frequency", "monetary"]].astype(float).copy()
    raw = raw.fillna(raw.median(numeric_only=True))
    use_log = False
    capped_counts: Dict[str, int] = {}
    bounds: Dict[str, Dict[str, float]] = {}

    if method == "log1p_iqr":
        use_log = True
        transformed = np.log1p(raw.clip(lower=0))
        for col in ("recency_days", "frequency", "monetary"):
            q1 = float(transformed[col].quantile(0.25))
            q3 = float(transformed[col].quantile(0.75))
            iqr = max(q3 - q1, 1e-6)
            low, high = q1 - 1.5 * iqr, q3 + 1.5 * iqr
            capped_counts[col] = int(((transformed[col] < low) | (transformed[col] > high)).sum())
            bounds[col] = {"low": round(low, 4), "high": round(high, 4)}
            transformed[col] = transformed[col].clip(low, high)
        return transformed.to_numpy(dtype=float), use_log, {"method": method, "capped": capped_counts, "bounds": bounds}

    if method == "clip_p99":
        for col in ("recency_days", "frequency", "monetary"):
            low = float(raw[col].quantile(0.01))
            high = float(raw[col].quantile(0.99))
            capped_counts[col] = int(((raw[col] < low) | (raw[col] > high)).sum())
            bounds[col] = {"low": round(low, 2), "high": round(high, 2)}
            raw[col] = raw[col].clip(low, high)
        return raw.to_numpy(dtype=float), use_log, {"method": method, "capped": capped_counts, "bounds": bounds}

    if method == "none":
        return raw.to_numpy(dtype=float), use_log, {"method": "none", "capped": {"recency_days": 0, "frequency": 0, "monetary": 0}, "bounds": {}}

    # Default: winsorize_iqr
    for col in ("recency_days", "frequency", "monetary"):
        q1 = float(raw[col].quantile(0.25))
        q3 = float(raw[col].quantile(0.75))
        iqr = max(q3 - q1, 1e-6)
        low = max(0.0, q1 - 1.5 * iqr)
        high = q3 + 1.5 * iqr
        capped_counts[col] = int(((raw[col] < low) | (raw[col] > high)).sum())
        bounds[col] = {"low": round(low, 2), "high": round(high, 2)}
        raw[col] = raw[col].clip(low, high)
    return raw.to_numpy(dtype=float), use_log, {"method": "winsorize_iqr", "capped": capped_counts, "bounds": bounds}


def _find_elbow_k(elbow_rows: List[Dict[str, Any]]) -> int:
    """Knee point via maximum perpendicular distance from line connecting min-K to max-K inertia."""
    if len(elbow_rows) <= 2:
        return elbow_rows[0]["k"]
    ks = np.array([r["k"] for r in elbow_rows], dtype=float)
    inertias = np.array([r["inertia"] for r in elbow_rows], dtype=float)
    # Normalize to [0, 1]
    kn = (ks - ks.min()) / max(ks.max() - ks.min(), 1e-9)
    in_ = (inertias - inertias.min()) / max(inertias.max() - inertias.min(), 1e-9)
    p1 = np.array([kn[0], in_[0]])
    p2 = np.array([kn[-1], in_[-1]])
    line_vec = p2 - p1
    line_len = np.linalg.norm(line_vec)
    if line_len == 0:
        return int(ks[0])
    dists = []
    for i in range(len(ks)):
        vec = np.array([kn[i], in_[i]]) - p1
        # 2D scalar cross product (avoids NumPy 2.x 2D np.cross deprecation)
        cross_mag = abs(float(line_vec[0] * vec[1] - line_vec[1] * vec[0]))
        dists.append(cross_mag / line_len)
    best_idx = int(np.argmax(dists))
    return int(ks[best_idx])


def _assign_segment_names(centroids_df: pd.DataFrame) -> Dict[int, Tuple[str, str, str]]:
    """Assign unique, interpretable business segment names strictly from actual centroid RFM values.

    Returns {cluster_id: (segment_name, description, color_hex)}.
    """
    k = len(centroids_df)
    # Compute standardized z-scores across centroids for fair relative comparison
    z = pd.DataFrame(index=centroids_df.index)
    for col in ("recency_days", "frequency", "monetary"):
        std = float(centroids_df[col].std(ddof=0))
        mean = float(centroids_df[col].mean())
        z[col] = (centroids_df[col] - mean) / std if std > 1e-9 else 0.0

    # Value score = high F, high M, low R
    value_score = z["frequency"] + z["monetary"] - z["recency_days"]
    used_names: set[str] = set()
    assigned: Dict[int, Tuple[str, str, str]] = {}

    descriptions = {
        "Premium Customers": "Highest spending and purchase frequency with very recent orders.",
        "Loyal Customers": "Consistent repeat buyers generating strong recurring revenue.",
        "Regular Shoppers": "Steady mid-tier shoppers with balanced recency and spend.",
        "Budget-Conscious Customers": "Lower average spend and modest frequency; responsive to value pricing.",
        "At-Risk Customers": "Longest gap since last completed purchase; prime win-back candidates.",
        "Recently Acquired Customers": "Low recency with fewer orders so far; ideal for onboarding retention.",
        "High-Value Dormant": "Previously strong spenders now showing extended inactivity.",
        "Growth Potential": "Moderately active buyers with room to expand order frequency and basket size.",
        "Core Value Shoppers": "Reliable baseline revenue contributors with moderate order intervals.",
        "Occasional Buyers": "Infrequent shoppers with low cumulative spend.",
    }

    # Priority matching order ensures each key archetype gets its best-fitting cluster
    remaining = set(centroids_df["cluster_id"].astype(int).tolist())

    def _pick(name: str, score_fn) -> None:
        if not remaining or name in used_names:
            return
        best_cid = max(remaining, key=score_fn)
        row_idx = centroids_df.index[centroids_df["cluster_id"] == best_cid][0]
        assigned[best_cid] = (name, descriptions[name], SEGMENT_COLORS[name])
        used_names.add(name)
        remaining.remove(best_cid)

    # Map cluster_id -> z row
    z_by_cid = {
        int(centroids_df.loc[i, "cluster_id"]): z.loc[i]
        for i in centroids_df.index
    }
    vs_by_cid = {
        int(centroids_df.loc[i, "cluster_id"]): float(value_score.loc[i])
        for i in centroids_df.index
    }

    if k == 2:
        _pick("Premium Customers", lambda c: vs_by_cid[c])
        _pick("At-Risk Customers", lambda c: -vs_by_cid[c])
    elif k == 3:
        _pick("Premium Customers", lambda c: vs_by_cid[c])
        _pick("At-Risk Customers", lambda c: z_by_cid[c]["recency_days"])
        _pick("Regular Shoppers", lambda c: 0)
    elif k == 4:
        _pick("Premium Customers", lambda c: vs_by_cid[c])
        _pick("At-Risk Customers", lambda c: z_by_cid[c]["recency_days"] - 0.2 * z_by_cid[c]["monetary"])
        _pick("Loyal Customers", lambda c: z_by_cid[c]["frequency"] + 0.6 * z_by_cid[c]["monetary"] - 0.4 * z_by_cid[c]["recency_days"])
        _pick("Budget-Conscious Customers", lambda c: -z_by_cid[c]["monetary"])
    elif k == 5:
        _pick("Premium Customers", lambda c: vs_by_cid[c])
        _pick("At-Risk Customers", lambda c: z_by_cid[c]["recency_days"] - 0.15 * z_by_cid[c]["frequency"])
        _pick("Loyal Customers", lambda c: z_by_cid[c]["frequency"] + 0.7 * z_by_cid[c]["monetary"] - 0.5 * z_by_cid[c]["recency_days"])
        _pick("Recently Acquired Customers", lambda c: -z_by_cid[c]["recency_days"] - 0.9 * z_by_cid[c]["frequency"])
        _pick("Budget-Conscious Customers", lambda c: -z_by_cid[c]["monetary"])
    else:
        _pick("Premium Customers", lambda c: vs_by_cid[c])
        _pick("At-Risk Customers", lambda c: z_by_cid[c]["recency_days"] - 0.1 * z_by_cid[c]["monetary"])
        _pick("Loyal Customers", lambda c: z_by_cid[c]["frequency"] + 0.75 * z_by_cid[c]["monetary"] - 0.5 * z_by_cid[c]["recency_days"])
        _pick("Recently Acquired Customers", lambda c: -z_by_cid[c]["recency_days"] - 0.95 * z_by_cid[c]["frequency"])
        _pick("Budget-Conscious Customers", lambda c: -z_by_cid[c]["monetary"] - 0.25 * z_by_cid[c]["frequency"])
        _pick("Regular Shoppers", lambda c: -abs(vs_by_cid[c]))

    extras = ["High-Value Dormant", "Growth Potential", "Core Value Shoppers", "Occasional Buyers"]
    for extra in extras:
        if not remaining:
            break
        if extra == "High-Value Dormant":
            _pick(extra, lambda c: z_by_cid[c]["recency_days"] + z_by_cid[c]["monetary"])
        elif extra == "Growth Potential":
            _pick(extra, lambda c: -z_by_cid[c]["recency_days"] + 0.4 * z_by_cid[c]["monetary"])
        else:
            _pick(extra, lambda c: -vs_by_cid[c])

    # Safety fallback for unusually large K (up to 12)
    idx_extra = 1
    for cid in sorted(remaining):
        name = f"Segment {idx_extra}"
        assigned[cid] = (name, "Data-derived behavioral cluster from K-Means RFM centroids.", "#64748B")
        idx_extra += 1

    return assigned


def train_kmeans_model(
    db: Session,
    dataset: Dataset,
    owner_id: str,
    requested_k: Optional[int] = None,
    k_mode: str = "auto",
    max_k: int = 8,
    outlier_method: str = "winsorize_iqr",
    random_state: int = 42,
    n_init: int = 20,
    max_iter: int = 300,
    progress_cb: Optional[Callable[[int, str], None]] = None,
) -> MLModel:
    """Execute end-to-end K-Means RFM pipeline with versioning, evaluation & persistence."""
    lock = _get_dataset_lock(dataset.id)
    if not lock.acquire(blocking=False):
        raise ConflictError("A K-Means training job is already running for this dataset. Please wait.")

    t0 = time.perf_counter()
    try:
        if progress_cb:
            progress_cb(10, "Loading completed transactions and engineering RFM features...")

        sales_df = load_sales_df_for_ml(db, dataset.id)
        rfm_df, reference_date, rfm_stats = compute_rfm_table(sales_df)
        n_customers = len(rfm_df)
        if n_customers < 6:
            raise ValidationAppError(
                f"At least 6 active customers are required for K-Means segmentation (found {n_customers})."
            )

        if progress_cb:
            progress_cb(25, "Handling outliers and scaling features with StandardScaler...")

        X_processed, used_log, outlier_summary = _handle_outliers(rfm_df, method=outlier_method)
        scaler = StandardScaler()
        X_scaled = scaler.fit_transform(X_processed)

        # Evaluate Elbow & Silhouette across candidate K values
        k_upper = max(3, min(max_k, 10, n_customers - 1))
        if requested_k is not None and requested_k > k_upper:
            k_upper = min(requested_k, n_customers - 1, 12)

        eval_sample_idx = None
        if n_customers > 5000:
            rng = np.random.default_rng(random_state)
            eval_sample_idx = rng.choice(n_customers, size=5000, replace=False)

        elbow_rows: List[Dict[str, Any]] = []
        k_candidates = list(range(2, k_upper + 1))
        for idx, k_val in enumerate(k_candidates):
            km_eval = KMeans(
                n_clusters=k_val,
                init="k-means++",
                n_init=10,
                max_iter=max_iter,
                random_state=random_state,
                algorithm="lloyd",
            )
            labels_eval = km_eval.fit_predict(X_scaled)
            if eval_sample_idx is not None:
                sil = float(silhouette_score(X_scaled[eval_sample_idx], labels_eval[eval_sample_idx]))
            else:
                sil = float(silhouette_score(X_scaled, labels_eval))
            ch = float(calinski_harabasz_score(X_scaled, labels_eval))
            db_idx = float(davies_bouldin_score(X_scaled, labels_eval))
            elbow_rows.append(
                {
                    "k": int(k_val),
                    "inertia": round(float(km_eval.inertia_), 2),
                    "silhouette": round(sil, 4),
                    "calinski_harabasz": round(ch, 2),
                    "davies_bouldin": round(db_idx, 4),
                }
            )
            if progress_cb:
                pct = 30 + int(((idx + 1) / len(k_candidates)) * 35)
                progress_cb(pct, f"Evaluating K={k_val} (Silhouette: {sil:.3f})...")

        elbow_k = _find_elbow_k(elbow_rows)
        # Recommend best silhouette among K >= 3 for actionable marketing granularity (fallback to K=2 if only option)
        sil_candidates = [r for r in elbow_rows if r["k"] >= 3] or elbow_rows
        best_sil_row = max(sil_candidates, key=lambda r: r["silhouette"])
        recommended_k = int(best_sil_row["k"])

        # Choose final K
        if k_mode == "manual" and requested_k is not None:
            selected_k = max(2, min(int(requested_k), min(12, n_customers - 1)))
        else:
            selected_k = recommended_k

        if progress_cb:
            progress_cb(72, f"Training final K-Means model (K={selected_k}, n_init={n_init})...")

        final_km = KMeans(
            n_clusters=selected_k,
            init="k-means++",
            n_init=n_init,
            max_iter=max_iter,
            random_state=random_state,
            algorithm="lloyd",
        )
        labels = final_km.fit_predict(X_scaled)

        # Compute exact evaluation metrics on final model
        if eval_sample_idx is not None:
            final_sil = float(silhouette_score(X_scaled[eval_sample_idx], labels[eval_sample_idx]))
        else:
            final_sil = float(silhouette_score(X_scaled, labels))
        final_ch = float(calinski_harabasz_score(X_scaled, labels))
        final_db = float(davies_bouldin_score(X_scaled, labels))

        # 2D PCA projection purely for visual scatter clarity
        pca = PCA(n_components=2, random_state=random_state)
        X_pca = pca.fit_transform(X_scaled)

        # Euclidean distance from each point to its assigned centroid in standardized RFM space
        dists = np.linalg.norm(X_scaled - final_km.cluster_centers_[labels], axis=1)

        rfm_df["cluster_id"] = labels.astype(int)
        rfm_df["recency_scaled"] = X_scaled[:, 0].round(4)
        rfm_df["frequency_scaled"] = X_scaled[:, 1].round(4)
        rfm_df["monetary_scaled"] = X_scaled[:, 2].round(4)
        rfm_df["distance_to_centroid"] = dists.round(4)
        rfm_df["pca_x"] = X_pca[:, 0].round(4)
        rfm_df["pca_y"] = X_pca[:, 1].round(4)

        # Inverse-transform centroids into original human-readable units
        centroids_unscaled = scaler.inverse_transform(final_km.cluster_centers_)
        if used_log:
            centroids_orig = np.expm1(np.maximum(centroids_unscaled, 0))
        else:
            centroids_orig = centroids_unscaled

        # Compute true empirical means per cluster as well for profiling
        centroid_rows_df = pd.DataFrame(
            {
                "cluster_id": list(range(selected_k)),
                "recency_days": [float(c[0]) for c in centroids_orig],
                "frequency": [float(c[1]) for c in centroids_orig],
                "monetary": [float(c[2]) for c in centroids_orig],
            }
        )
        name_map = _assign_segment_names(centroid_rows_df)

        total_revenue = float(rfm_df["monetary"].sum())
        total_profit = float(rfm_df["total_profit"].sum())

        centroids_payload: List[Dict[str, Any]] = []
        profiles_payload: List[Dict[str, Any]] = []

        for cid in range(selected_k):
            seg_name, seg_desc, seg_color = name_map[cid]
            sub = rfm_df.loc[rfm_df["cluster_id"] == cid]
            cust_cnt = int(len(sub))
            rev_sum = float(sub["monetary"].sum())
            prof_sum = float(sub["total_profit"].sum())
            top_brand = str(sub["preferred_brand"].mode().iloc[0]) if not sub.empty else "N/A"
            top_cat = str(sub["preferred_category"].mode().iloc[0]) if not sub.empty else "N/A"
            top_state = str(sub["state"].mode().iloc[0]) if not sub.empty else "N/A"

            centroids_payload.append(
                {
                    "cluster_id": cid,
                    "segment_name": seg_name,
                    "color": seg_color,
                    "recency_days": round(float(centroids_orig[cid][0]), 2),
                    "frequency": round(float(centroids_orig[cid][1]), 2),
                    "monetary": round(float(centroids_orig[cid][2]), 2),
                    "recency_scaled": round(float(final_km.cluster_centers_[cid][0]), 4),
                    "frequency_scaled": round(float(final_km.cluster_centers_[cid][1]), 4),
                    "monetary_scaled": round(float(final_km.cluster_centers_[cid][2]), 4),
                }
            )
            profiles_payload.append(
                {
                    "cluster_id": cid,
                    "segment_name": seg_name,
                    "description": seg_desc,
                    "color": seg_color,
                    "customer_count": cust_cnt,
                    "customer_share_pct": round((cust_cnt / max(n_customers, 1)) * 100.0, 2),
                    "total_revenue": round(rev_sum, 2),
                    "revenue_share_pct": round((rev_sum / max(total_revenue, 1e-6)) * 100.0, 2),
                    "total_profit": round(prof_sum, 2),
                    "profit_share_pct": round((prof_sum / max(total_profit, 1e-6)) * 100.0, 2) if total_profit > 0 else 0.0,
                    "avg_recency_days": round(float(sub["recency_days"].mean()), 1) if cust_cnt else 0.0,
                    "avg_frequency": round(float(sub["frequency"].mean()), 2) if cust_cnt else 0.0,
                    "avg_monetary": round(float(sub["monetary"].mean()), 2) if cust_cnt else 0.0,
                    "avg_order_value": round(float(sub["avg_order_value"].mean()), 2) if cust_cnt else 0.0,
                    "top_brand": top_brand,
                    "top_category": top_cat,
                    "top_state": top_state,
                    "recommended_action": _segment_action(seg_name),
                }
            )

        # Sort profiles by average revenue contribution descending for clean display
        profiles_payload.sort(key=lambda p: p["total_revenue"], reverse=True)
        rfm_df["segment_name"] = rfm_df["cluster_id"].map(lambda c: name_map[int(c)][0])

        # Determine next version number atomically
        current_max_v = db.query(func.max(MLModel.version)).filter(MLModel.dataset_id == dataset.id).scalar() or 0
        next_version = int(current_max_v) + 1

        settings = get_settings()
        artifact_file = settings.models_dir / f"kmeans_{dataset.id}_v{next_version}.joblib"
        joblib.dump(
            {
                "kmeans": final_km,
                "scaler": scaler,
                "pca": pca,
                "used_log": used_log,
                "feature_names": ["recency_days", "frequency", "monetary"],
                "segment_names": {k: v[0] for k, v in name_map.items()},
                "random_state": random_state,
                "version": next_version,
            },
            artifact_file,
        )

        training_ms = round((time.perf_counter() - t0) * 1000.0, 2)

        if progress_cb:
            progress_cb(88, "Persisting model metadata and customer cluster assignments...")

        # Deactivate prior models for this dataset
        db.query(MLModel).filter(MLModel.dataset_id == dataset.id, MLModel.is_active.is_(True)).update(
            {"is_active": False}
        )

        ml_model = MLModel(
            dataset_id=dataset.id,
            owner_id=owner_id,
            version=next_version,
            algorithm="K-Means",
            is_active=True,
            status="completed",
            selected_k=selected_k,
            recommended_k=recommended_k,
            k_mode=k_mode,
            outlier_method=outlier_method,
            random_state=random_state,
            n_init=n_init,
            max_iter=max_iter,
            inertia=round(float(final_km.inertia_), 2),
            silhouette_score=round(final_sil, 4),
            calinski_harabasz=round(final_ch, 2),
            davies_bouldin=round(final_db, 4),
            iterations_run=int(final_km.n_iter_),
            training_time_ms=training_ms,
            customer_count=n_customers,
            reference_date=reference_date,
            artifact_path=str(artifact_file),
            scaler_params={
                "features": ["recency_days", "frequency", "monetary"],
                "mean": [round(float(m), 4) for m in scaler.mean_],
                "scale": [round(float(s), 4) for s in scaler.scale_],
                "pca_explained_variance_ratio": [round(float(v), 4) for v in pca.explained_variance_ratio_],
            },
            elbow_data=elbow_rows,
            centroids=centroids_payload,
            cluster_profiles=profiles_payload,
            preprocessing_summary={
                **rfm_stats,
                "outlier_handling": outlier_summary,
                "elbow_detected_k": elbow_k,
                "silhouette_best_k": recommended_k,
                "used_log1p_transform": used_log,
                "silhouette_sampled": eval_sample_idx is not None,
            },
        )
        db.add(ml_model)
        db.flush()

        # Bulk-insert customer cluster assignments
        assign_rows = []
        for row in rfm_df.itertuples(index=False):
            assign_rows.append(
                {
                    "model_id": ml_model.id,
                    "dataset_id": dataset.id,
                    "customer_id": str(row.customer_id),
                    "cluster_id": int(row.cluster_id),
                    "segment_name": str(row.segment_name),
                    "recency_days": float(row.recency_days),
                    "frequency": int(row.frequency),
                    "monetary": float(row.monetary),
                    "r_score": int(row.r_score),
                    "f_score": int(row.f_score),
                    "m_score": int(row.m_score),
                    "rfm_score": str(row.rfm_score),
                    "recency_scaled": float(row.recency_scaled),
                    "frequency_scaled": float(row.frequency_scaled),
                    "monetary_scaled": float(row.monetary_scaled),
                    "distance_to_centroid": float(row.distance_to_centroid),
                    "pca_x": float(row.pca_x),
                    "pca_y": float(row.pca_y),
                    "city": str(row.city)[:100],
                    "state": str(row.state)[:100],
                    "preferred_brand": str(row.preferred_brand)[:80],
                    "preferred_category": str(row.preferred_category)[:60],
                    "total_profit": float(row.total_profit),
                    "avg_order_value": float(row.avg_order_value),
                    "total_units": int(row.total_units),
                    "last_purchase_date": row.last_purchase_date,
                }
            )
        for i in range(0, len(assign_rows), 1500):
            db.execute(insert(CustomerCluster), assign_rows[i : i + 1500])

        db.commit()
        db.refresh(ml_model)
        analytics_cache.invalidate_dataset(dataset.id)

        if progress_cb:
            progress_cb(
                100,
                f"Model v{next_version} trained (K={selected_k}, Silhouette={final_sil:.3f}) in {training_ms:.0f} ms.",
            )
        return ml_model
    except Exception:
        db.rollback()
        raise
    finally:
        lock.release()


def _segment_action(segment_name: str) -> str:
    actions = {
        "Premium Customers": "Offer early-access drops, VIP loyalty perks, and curated bundle recommendations.",
        "Loyal Customers": "Reward consistency with tiered points, referral bonuses, and multi-pack offers.",
        "Regular Shoppers": "Cross-sell higher-margin Polo and Oversized styles via personalized email nudges.",
        "Budget-Conscious Customers": "Target with seasonal clearance bundles and free-shipping thresholds to raise AOV.",
        "At-Risk Customers": "Trigger automated win-back campaigns with time-bound 10–15% comeback incentives.",
        "Recently Acquired Customers": "Send second-order welcome incentives within 21 days to build repeat habits.",
        "High-Value Dormant": "Prioritize high-touch re-engagement highlighting new releases in their preferred brand.",
        "Growth Potential": "Test personalized style recommendations and category expansion promos.",
    }
    return actions.get(segment_name, "Monitor engagement cadence and tailor category offers to cluster centroid.")
