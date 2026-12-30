"""Normalized relational SQLAlchemy 2.0 models (PostgreSQL & SQLite compatible)."""
from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def _uuid() -> str:
    return uuid.uuid4().hex


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False, default="analyst")  # admin | analyst | viewer
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    token_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    active_dataset_id: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    datasets: Mapped[List["Dataset"]] = relationship(
        "Dataset", back_populates="owner", cascade="all, delete-orphan"
    )


class RevokedToken(Base):
    __tablename__ = "revoked_tokens"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    jti: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    user_id: Mapped[str] = mapped_column(String(32), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    revoked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class Dataset(Base):
    __tablename__ = "datasets"
    __table_args__ = (
        Index("ix_datasets_owner_created", "owner_id", "created_at"),
        Index("ix_datasets_owner_hash", "owner_id", "file_hash"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    owner_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(180), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    source_filename: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    file_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="ready")  # pending|importing|ready|failed
    row_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    raw_row_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    duplicate_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    invalid_row_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    unique_customers: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    unique_orders: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    unique_brands: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    date_min: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    date_max: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    currency: Mapped[str] = mapped_column(String(8), nullable=False, default="INR")
    quality_report: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    data_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    owner: Mapped["User"] = relationship("User", back_populates="datasets")
    sales_records: Mapped[List["SalesRecord"]] = relationship(
        "SalesRecord", back_populates="dataset", cascade="all, delete-orphan"
    )
    ml_models: Mapped[List["MLModel"]] = relationship(
        "MLModel", back_populates="dataset", cascade="all, delete-orphan"
    )


class SalesRecord(Base):
    __tablename__ = "sales_records"
    __table_args__ = (
        Index("ix_sales_ds_date", "dataset_id", "order_date"),
        Index("ix_sales_ds_brand", "dataset_id", "brand_name"),
        Index("ix_sales_ds_category", "dataset_id", "tshirt_category"),
        Index("ix_sales_ds_customer", "dataset_id", "customer_id"),
        Index("ix_sales_ds_state", "dataset_id", "state"),
        Index("ix_sales_ds_order", "dataset_id", "order_id"),
        Index("ix_sales_ds_product", "dataset_id", "product_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    dataset_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    customer_id: Mapped[str] = mapped_column(String(64), nullable=False)
    customer_age: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    city: Mapped[str] = mapped_column(String(100), nullable=False)
    state: Mapped[str] = mapped_column(String(100), nullable=False)
    order_id: Mapped[str] = mapped_column(String(64), nullable=False)
    product_id: Mapped[str] = mapped_column(String(64), nullable=False)
    product_name: Mapped[str] = mapped_column(String(180), nullable=False, default="")
    brand_name: Mapped[str] = mapped_column(String(80), nullable=False)
    tshirt_category: Mapped[str] = mapped_column(String(60), nullable=False)
    colour: Mapped[str] = mapped_column(String(40), nullable=False)
    size: Mapped[str] = mapped_column(String(16), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_price: Mapped[float] = mapped_column(Float, nullable=False)
    discount_pct: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    unit_cost: Mapped[float] = mapped_column(Float, nullable=False)
    order_date: Mapped[date] = mapped_column(Date, nullable=False)
    order_status: Mapped[str] = mapped_column(String(32), nullable=False)
    payment_method: Mapped[str] = mapped_column(String(40), nullable=False)
    ecommerce_platform: Mapped[str] = mapped_column(String(60), nullable=False)
    customer_rating: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    returned_quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    # Derived canonical columns persisted for fast SQL reporting and auditability
    net_quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    gross_sales: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    discount_amount: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    net_revenue: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    total_cost: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    profit: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)

    dataset: Mapped["Dataset"] = relationship("Dataset", back_populates="sales_records")


class MLModel(Base):
    __tablename__ = "ml_models"
    __table_args__ = (
        UniqueConstraint("dataset_id", "version", name="uq_ml_models_dataset_version"),
        Index("ix_ml_models_ds_active", "dataset_id", "is_active"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    dataset_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    owner_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    algorithm: Mapped[str] = mapped_column(String(40), nullable=False, default="K-Means")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="completed")
    selected_k: Mapped[int] = mapped_column(Integer, nullable=False)
    recommended_k: Mapped[int] = mapped_column(Integer, nullable=False)
    k_mode: Mapped[str] = mapped_column(String(16), nullable=False, default="auto")  # auto | manual
    outlier_method: Mapped[str] = mapped_column(String(24), nullable=False, default="winsorize_iqr")
    random_state: Mapped[int] = mapped_column(Integer, nullable=False, default=42)
    n_init: Mapped[int] = mapped_column(Integer, nullable=False, default=20)
    max_iter: Mapped[int] = mapped_column(Integer, nullable=False, default=300)
    inertia: Mapped[float] = mapped_column(Float, nullable=False)
    silhouette_score: Mapped[float] = mapped_column(Float, nullable=False)
    calinski_harabasz: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    davies_bouldin: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    iterations_run: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    training_time_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    customer_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    reference_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    artifact_path: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    scaler_params: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    elbow_data: Mapped[Optional[List[Dict[str, Any]]]] = mapped_column(JSON, nullable=True)
    centroids: Mapped[Optional[List[Dict[str, Any]]]] = mapped_column(JSON, nullable=True)
    cluster_profiles: Mapped[Optional[List[Dict[str, Any]]]] = mapped_column(JSON, nullable=True)
    preprocessing_summary: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    dataset: Mapped["Dataset"] = relationship("Dataset", back_populates="ml_models")
    assignments: Mapped[List["CustomerCluster"]] = relationship(
        "CustomerCluster", back_populates="model", cascade="all, delete-orphan"
    )


class CustomerCluster(Base):
    __tablename__ = "customer_clusters"
    __table_args__ = (
        UniqueConstraint("model_id", "customer_id", name="uq_cluster_model_customer"),
        Index("ix_cc_dataset_model_cluster", "dataset_id", "model_id", "cluster_id"),
        Index("ix_cc_dataset_customer", "dataset_id", "customer_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    model_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("ml_models.id", ondelete="CASCADE"), nullable=False, index=True
    )
    dataset_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    customer_id: Mapped[str] = mapped_column(String(64), nullable=False)
    cluster_id: Mapped[int] = mapped_column(Integer, nullable=False)
    segment_name: Mapped[str] = mapped_column(String(80), nullable=False)
    recency_days: Mapped[float] = mapped_column(Float, nullable=False)
    frequency: Mapped[int] = mapped_column(Integer, nullable=False)
    monetary: Mapped[float] = mapped_column(Float, nullable=False)
    r_score: Mapped[int] = mapped_column(Integer, nullable=False)
    f_score: Mapped[int] = mapped_column(Integer, nullable=False)
    m_score: Mapped[int] = mapped_column(Integer, nullable=False)
    rfm_score: Mapped[str] = mapped_column(String(8), nullable=False)
    recency_scaled: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    frequency_scaled: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    monetary_scaled: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    distance_to_centroid: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    pca_x: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    pca_y: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    city: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    state: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    preferred_brand: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    preferred_category: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    total_profit: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    avg_order_value: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    total_units: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_purchase_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)

    model: Mapped["MLModel"] = relationship("MLModel", back_populates="assignments")


class BackgroundJob(Base):
    __tablename__ = "background_jobs"
    __table_args__ = (
        Index("ix_jobs_owner_status", "owner_id", "status"),
        Index("ix_jobs_created", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    owner_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    dataset_id: Mapped[Optional[str]] = mapped_column(
        String(32), ForeignKey("datasets.id", ondelete="SET NULL"), nullable=True
    )
    job_type: Mapped[str] = mapped_column(String(40), nullable=False)  # dataset_import|ml_training|report_generation
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="queued")  # queued|running|completed|failed
    progress: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    stage_message: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    payload: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    result: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    max_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=2)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class Report(Base):
    __tablename__ = "reports"
    __table_args__ = (
        Index("ix_reports_owner_created", "owner_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    owner_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    dataset_id: Mapped[Optional[str]] = mapped_column(
        String(32), ForeignKey("datasets.id", ondelete="SET NULL"), nullable=True
    )
    model_id: Mapped[Optional[str]] = mapped_column(
        String(32), ForeignKey("ml_models.id", ondelete="SET NULL"), nullable=True
    )
    job_id: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    title: Mapped[str] = mapped_column(String(220), nullable=False)
    template_id: Mapped[str] = mapped_column(String(64), nullable=False)
    export_format: Mapped[str] = mapped_column(String(16), nullable=False, default="pdf")  # pdf|xlsx|csv|png|svg
    orientation: Mapped[str] = mapped_column(String(16), nullable=False, default="portrait")
    theme: Mapped[str] = mapped_column(String(32), nullable=False, default="navy_blue")
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="queued")
    progress: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    config: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    dataset_snapshot_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    file_path: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    file_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    page_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    qa_summary: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class AuditLog(Base):
    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_audit_owner_created", "owner_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    owner_id: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    action: Mapped[str] = mapped_column(String(80), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(48), nullable=False)
    entity_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    details: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
