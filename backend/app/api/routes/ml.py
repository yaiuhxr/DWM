"""K-Means Machine Learning training, model versioning, scatter data, and math explanation routes."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.routes.datasets import resolve_user_dataset
from app.core.exceptions import NotFoundError
from app.core.security import get_current_user
from app.db.models import AuditLog, CustomerCluster, Dataset, MLModel, User
from app.db.session import get_db
from app.schemas import TrainMLRequest
from app.services.analytics_service import get_active_model
from app.services.job_service import create_job, submit_job
from app.services.ml_pipeline import train_kmeans_model

router = APIRouter(prefix="/ml", tags=["Machine Learning (K-Means)"])


def _serialize_model(m: MLModel) -> dict:
    return {
        "id": m.id,
        "dataset_id": m.dataset_id,
        "version": m.version,
        "algorithm": m.algorithm,
        "is_active": m.is_active,
        "status": m.status,
        "selected_k": m.selected_k,
        "recommended_k": m.recommended_k,
        "k_mode": m.k_mode,
        "outlier_method": m.outlier_method,
        "random_state": m.random_state,
        "n_init": m.n_init,
        "max_iter": m.max_iter,
        "inertia": m.inertia,
        "silhouette_score": m.silhouette_score,
        "calinski_harabasz": m.calinski_harabasz,
        "davies_bouldin": m.davies_bouldin,
        "iterations_run": m.iterations_run,
        "training_time_ms": m.training_time_ms,
        "customer_count": m.customer_count,
        "reference_date": m.reference_date.isoformat() if m.reference_date else None,
        "scaler_params": m.scaler_params,
        "elbow_data": m.elbow_data or [],
        "centroids": m.centroids or [],
        "cluster_profiles": m.cluster_profiles or [],
        "preprocessing_summary": m.preprocessing_summary or {},
        "created_at": m.created_at.isoformat(),
    }


@router.get("/active")
def get_active_ml_model(
    dataset_id: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ds = resolve_user_dataset(db, current_user, dataset_id)
    model = get_active_model(db, ds.id)
    if not model:
        return {"has_model": False, "dataset_id": ds.id, "model": None}
    return {"has_model": True, "dataset_id": ds.id, "model": _serialize_model(model)}


@router.get("/models")
def list_ml_models(
    dataset_id: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ds = resolve_user_dataset(db, current_user, dataset_id)
    models = (
        db.query(MLModel)
        .filter(MLModel.dataset_id == ds.id, MLModel.owner_id == current_user.id)
        .order_by(MLModel.version.desc())
        .all()
    )
    return {"dataset_id": ds.id, "models": [_serialize_model(m) for m in models]}


@router.post("/models/{model_id}/activate")
def activate_ml_model(
    model_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    model = db.query(MLModel).filter(MLModel.id == model_id, MLModel.owner_id == current_user.id).first()
    if not model:
        raise NotFoundError("ML model version not found.")
    db.query(MLModel).filter(MLModel.dataset_id == model.dataset_id).update({"is_active": False})
    model.is_active = True
    db.commit()
    from app.core.cache import analytics_cache
    analytics_cache.invalidate_dataset(model.dataset_id)
    return {"success": True, "model": _serialize_model(model)}


@router.post("/train", status_code=status.HTTP_202_ACCEPTED)
def trigger_training(
    payload: TrainMLRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ds = resolve_user_dataset(db, current_user, payload.dataset_id)
    label = f"Auto K (max {payload.max_k})" if payload.k_mode == "auto" else f"K={payload.requested_k}"
    job = create_job(
        db=db,
        owner_id=current_user.id,
        dataset_id=ds.id,
        job_type="ml_training",
        title=f"Train K-Means RFM ({label}) — {ds.name}",
        payload=payload.model_dump(),
    )

    def _worker(wdb: Session, progress):
        ds_w = wdb.query(Dataset).filter(Dataset.id == ds.id, Dataset.owner_id == current_user.id).first()
        mdl = train_kmeans_model(
            db=wdb,
            dataset=ds_w,
            owner_id=current_user.id,
            requested_k=payload.requested_k,
            k_mode=payload.k_mode,
            max_k=payload.max_k,
            outlier_method=payload.outlier_method,
            random_state=payload.random_state,
            n_init=payload.n_init,
            max_iter=payload.max_iter,
            progress_cb=progress,
        )
        wdb.add(
            AuditLog(
                owner_id=current_user.id,
                action="ml.train",
                entity_type="ml_model",
                entity_id=mdl.id,
                details={"version": mdl.version, "k": mdl.selected_k, "silhouette": mdl.silhouette_score},
            )
        )
        wdb.commit()
        return {
            "model_id": mdl.id,
            "version": mdl.version,
            "selected_k": mdl.selected_k,
            "silhouette_score": mdl.silhouette_score,
            "inertia": mdl.inertia,
            "training_time_ms": mdl.training_time_ms,
        }

    submit_job(job.id, _worker)
    return {"success": True, "job_id": job.id, "dataset_id": ds.id}


@router.get("/scatter")
def get_scatter_points(
    dataset_id: Optional[str] = Query(default=None),
    model_id: Optional[str] = Query(default=None),
    limit: int = Query(default=2500, ge=50, le=5000),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ds = resolve_user_dataset(db, current_user, dataset_id)
    if model_id:
        model = db.query(MLModel).filter(MLModel.id == model_id, MLModel.owner_id == current_user.id).first()
    else:
        model = get_active_model(db, ds.id)
    if not model:
        return {"has_model": False, "points": [], "centroids": []}

    rows = (
        db.query(CustomerCluster)
        .filter(CustomerCluster.model_id == model.id)
        .limit(limit)
        .all()
    )
    seg_colors = {p["segment_name"]: p["color"] for p in (model.cluster_profiles or [])}
    points = [
        {
            "customer_id": r.customer_id,
            "cluster_id": r.cluster_id,
            "segment_name": r.segment_name,
            "color": seg_colors.get(r.segment_name, "#64748B"),
            "recency_days": round(r.recency_days, 1),
            "frequency": r.frequency,
            "monetary": round(r.monetary, 2),
            "recency_scaled": r.recency_scaled,
            "frequency_scaled": r.frequency_scaled,
            "monetary_scaled": r.monetary_scaled,
            "pca_x": r.pca_x,
            "pca_y": r.pca_y,
            "rfm_score": r.rfm_score,
            "preferred_brand": r.preferred_brand,
            "state": r.state,
            "distance_to_centroid": r.distance_to_centroid,
        }
        for r in rows
    ]
    return {
        "has_model": True,
        "model_id": model.id,
        "version": model.version,
        "total_customers": model.customer_count,
        "returned_points": len(points),
        "centroids": model.centroids or [],
        "cluster_profiles": model.cluster_profiles or [],
        "points": points,
    }


@router.get("/explain")
def explain_kmeans():
    """Return structured mathematical explanation of the K-Means clustering algorithm."""
    return {
        "algorithm": "K-Means Clustering (Lloyd's Algorithm with k-means++ initialization)",
        "features": [
            {"name": "Recency (R)", "definition": "Days elapsed between dataset reference date (max order date + 1 day) and customer's last completed order."},
            {"name": "Frequency (F)", "definition": "Count of unique completed (or partially retained) orders placed by the customer."},
            {"name": "Monetary (M)", "definition": "Total net revenue (INR) spent by the customer after discounts and returns."},
        ],
        "steps": [
            {
                "step": 1,
                "title": "Feature Scaling (StandardScaler)",
                "formula": "zᵢ,ⱼ = (xᵢ,ⱼ − μⱼ) / σⱼ",
                "explanation": "Because Monetary spans thousands of INR while Frequency counts orders (1–20), z-score standardization gives each RFM dimension equal weight in Euclidean distance.",
            },
            {
                "step": 2,
                "title": "Centroid Initialization (k-means++)",
                "formula": "P(cₖ = x) ∝ D(x)² / Σₓ' D(x')²",
                "explanation": "Initial centroids are sampled probabilistically far apart to avoid poor local minima. RetailIQ executes multiple independent restarts (n_init) using a fixed random seed for reproducibility.",
            },
            {
                "step": 3,
                "title": "Cluster Assignment (Euclidean Distance)",
                "formula": "cᵢ = arg minₖ || zᵢ − μₖ ||₂² = arg minₖ Σⱼ (zᵢ,ⱼ − μₖ,ⱼ)²",
                "explanation": "Each customer vector zᵢ is assigned to the nearest cluster centroid μₖ minimizing squared Euclidean distance.",
            },
            {
                "step": 4,
                "title": "Centroid Recalculation",
                "formula": "μₖ = (1 / |Cₖ|) Σ_{zᵢ ∈ Cₖ} zᵢ",
                "explanation": "Every centroid shifts to the arithmetic mean of all customer vectors currently belonging to its cluster.",
            },
            {
                "step": 5,
                "title": "Objective Function (WCSS Inertia) & Convergence",
                "formula": "J = Σₖ₌₁ᴷ Σ_{zᵢ ∈ Cₖ} || zᵢ − μₖ ||₂²",
                "explanation": "Steps 3 and 4 repeat until cluster assignments stop changing or centroid shift falls below tolerance (1e−4), guaranteeing monotonic reduction of inertia.",
            },
            {
                "step": 6,
                "title": "Optimal K Validation (Elbow & Silhouette)",
                "formula": "s(i) = (b(i) − a(i)) / max(a(i), b(i))",
                "explanation": "Elbow Method detects diminishing returns in inertia (WCSS), while Silhouette Score evaluates intra-cluster cohesion a(i) against nearest-cluster separation b(i) across [-1, 1].",
            },
        ],
    }
