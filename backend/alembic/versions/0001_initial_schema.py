"""Initial RetailIQ relational schema.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-30
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("full_name", sa.String(length=120), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=32), nullable=False, server_default="analyst"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("token_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("active_dataset_id", sa.String(length=32), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "revoked_tokens",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("jti", sa.String(length=64), nullable=False),
        sa.Column("user_id", sa.String(length=32), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_revoked_tokens_jti", "revoked_tokens", ["jti"], unique=True)

    op.create_table(
        "datasets",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("owner_id", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=180), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("source_filename", sa.String(length=255), nullable=True),
        sa.Column("file_hash", sa.String(length=64), nullable=True),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="ready"),
        sa.Column("row_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("raw_row_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("duplicate_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("invalid_row_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("unique_customers", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("unique_orders", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("unique_brands", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("date_min", sa.Date(), nullable=True),
        sa.Column("date_max", sa.Date(), nullable=True),
        sa.Column("currency", sa.String(length=8), nullable=False, server_default="INR"),
        sa.Column("quality_report", sa.JSON(), nullable=True),
        sa.Column("data_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_datasets_owner_id", "datasets", ["owner_id"])
    op.create_index("ix_datasets_owner_created", "datasets", ["owner_id", "created_at"])
    op.create_index("ix_datasets_owner_hash", "datasets", ["owner_id", "file_hash"])

    op.create_table(
        "sales_records",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("dataset_id", sa.String(length=32), nullable=False),
        sa.Column("customer_id", sa.String(length=64), nullable=False),
        sa.Column("customer_age", sa.Integer(), nullable=True),
        sa.Column("city", sa.String(length=100), nullable=False),
        sa.Column("state", sa.String(length=100), nullable=False),
        sa.Column("order_id", sa.String(length=64), nullable=False),
        sa.Column("product_id", sa.String(length=64), nullable=False),
        sa.Column("product_name", sa.String(length=180), nullable=False, server_default=""),
        sa.Column("brand_name", sa.String(length=80), nullable=False),
        sa.Column("tshirt_category", sa.String(length=60), nullable=False),
        sa.Column("colour", sa.String(length=40), nullable=False),
        sa.Column("size", sa.String(length=16), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("unit_price", sa.Float(), nullable=False),
        sa.Column("discount_pct", sa.Float(), nullable=False, server_default="0"),
        sa.Column("unit_cost", sa.Float(), nullable=False),
        sa.Column("order_date", sa.Date(), nullable=False),
        sa.Column("order_status", sa.String(length=32), nullable=False),
        sa.Column("payment_method", sa.String(length=40), nullable=False),
        sa.Column("ecommerce_platform", sa.String(length=60), nullable=False),
        sa.Column("customer_rating", sa.Float(), nullable=True),
        sa.Column("returned_quantity", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("net_quantity", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("gross_sales", sa.Float(), nullable=False, server_default="0"),
        sa.Column("discount_amount", sa.Float(), nullable=False, server_default="0"),
        sa.Column("net_revenue", sa.Float(), nullable=False, server_default="0"),
        sa.Column("total_cost", sa.Float(), nullable=False, server_default="0"),
        sa.Column("profit", sa.Float(), nullable=False, server_default="0"),
        sa.ForeignKeyConstraint(["dataset_id"], ["datasets.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_sales_records_dataset_id", "sales_records", ["dataset_id"])
    op.create_index("ix_sales_ds_date", "sales_records", ["dataset_id", "order_date"])
    op.create_index("ix_sales_ds_brand", "sales_records", ["dataset_id", "brand_name"])
    op.create_index("ix_sales_ds_category", "sales_records", ["dataset_id", "tshirt_category"])
    op.create_index("ix_sales_ds_customer", "sales_records", ["dataset_id", "customer_id"])
    op.create_index("ix_sales_ds_state", "sales_records", ["dataset_id", "state"])
    op.create_index("ix_sales_ds_order", "sales_records", ["dataset_id", "order_id"])
    op.create_index("ix_sales_ds_product", "sales_records", ["dataset_id", "product_id"])

    op.create_table(
        "ml_models",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("dataset_id", sa.String(length=32), nullable=False),
        sa.Column("owner_id", sa.String(length=32), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("algorithm", sa.String(length=40), nullable=False, server_default="K-Means"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="completed"),
        sa.Column("selected_k", sa.Integer(), nullable=False),
        sa.Column("recommended_k", sa.Integer(), nullable=False),
        sa.Column("k_mode", sa.String(length=16), nullable=False, server_default="auto"),
        sa.Column("outlier_method", sa.String(length=24), nullable=False, server_default="winsorize_iqr"),
        sa.Column("random_state", sa.Integer(), nullable=False, server_default="42"),
        sa.Column("n_init", sa.Integer(), nullable=False, server_default="20"),
        sa.Column("max_iter", sa.Integer(), nullable=False, server_default="300"),
        sa.Column("inertia", sa.Float(), nullable=False),
        sa.Column("silhouette_score", sa.Float(), nullable=False),
        sa.Column("calinski_harabasz", sa.Float(), nullable=False, server_default="0"),
        sa.Column("davies_bouldin", sa.Float(), nullable=False, server_default="0"),
        sa.Column("iterations_run", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("training_time_ms", sa.Float(), nullable=False, server_default="0"),
        sa.Column("customer_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("reference_date", sa.Date(), nullable=True),
        sa.Column("artifact_path", sa.String(length=512), nullable=True),
        sa.Column("scaler_params", sa.JSON(), nullable=True),
        sa.Column("elbow_data", sa.JSON(), nullable=True),
        sa.Column("centroids", sa.JSON(), nullable=True),
        sa.Column("cluster_profiles", sa.JSON(), nullable=True),
        sa.Column("preprocessing_summary", sa.JSON(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["dataset_id"], ["datasets.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("dataset_id", "version", name="uq_ml_models_dataset_version"),
    )
    op.create_index("ix_ml_models_dataset_id", "ml_models", ["dataset_id"])
    op.create_index("ix_ml_models_owner_id", "ml_models", ["owner_id"])
    op.create_index("ix_ml_models_ds_active", "ml_models", ["dataset_id", "is_active"])

    op.create_table(
        "customer_clusters",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("model_id", sa.String(length=32), nullable=False),
        sa.Column("dataset_id", sa.String(length=32), nullable=False),
        sa.Column("customer_id", sa.String(length=64), nullable=False),
        sa.Column("cluster_id", sa.Integer(), nullable=False),
        sa.Column("segment_name", sa.String(length=80), nullable=False),
        sa.Column("recency_days", sa.Float(), nullable=False),
        sa.Column("frequency", sa.Integer(), nullable=False),
        sa.Column("monetary", sa.Float(), nullable=False),
        sa.Column("r_score", sa.Integer(), nullable=False),
        sa.Column("f_score", sa.Integer(), nullable=False),
        sa.Column("m_score", sa.Integer(), nullable=False),
        sa.Column("rfm_score", sa.String(length=8), nullable=False),
        sa.Column("recency_scaled", sa.Float(), nullable=False, server_default="0"),
        sa.Column("frequency_scaled", sa.Float(), nullable=False, server_default="0"),
        sa.Column("monetary_scaled", sa.Float(), nullable=False, server_default="0"),
        sa.Column("distance_to_centroid", sa.Float(), nullable=False, server_default="0"),
        sa.Column("pca_x", sa.Float(), nullable=False, server_default="0"),
        sa.Column("pca_y", sa.Float(), nullable=False, server_default="0"),
        sa.Column("city", sa.String(length=100), nullable=True),
        sa.Column("state", sa.String(length=100), nullable=True),
        sa.Column("preferred_brand", sa.String(length=80), nullable=True),
        sa.Column("preferred_category", sa.String(length=60), nullable=True),
        sa.Column("total_profit", sa.Float(), nullable=False, server_default="0"),
        sa.Column("avg_order_value", sa.Float(), nullable=False, server_default="0"),
        sa.Column("total_units", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_purchase_date", sa.Date(), nullable=True),
        sa.ForeignKeyConstraint(["dataset_id"], ["datasets.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["model_id"], ["ml_models.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("model_id", "customer_id", name="uq_cluster_model_customer"),
    )
    op.create_index("ix_customer_clusters_model_id", "customer_clusters", ["model_id"])
    op.create_index("ix_customer_clusters_dataset_id", "customer_clusters", ["dataset_id"])
    op.create_index("ix_cc_dataset_model_cluster", "customer_clusters", ["dataset_id", "model_id", "cluster_id"])
    op.create_index("ix_cc_dataset_customer", "customer_clusters", ["dataset_id", "customer_id"])

    op.create_table(
        "background_jobs",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("owner_id", sa.String(length=32), nullable=False),
        sa.Column("dataset_id", sa.String(length=32), nullable=True),
        sa.Column("job_type", sa.String(length=40), nullable=False),
        sa.Column("title", sa.String(length=180), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="queued"),
        sa.Column("progress", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("stage_message", sa.String(length=255), nullable=True),
        sa.Column("payload", sa.JSON(), nullable=True),
        sa.Column("result", sa.JSON(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("max_attempts", sa.Integer(), nullable=False, server_default="2"),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["dataset_id"], ["datasets.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_background_jobs_owner_id", "background_jobs", ["owner_id"])
    op.create_index("ix_jobs_owner_status", "background_jobs", ["owner_id", "status"])
    op.create_index("ix_jobs_created", "background_jobs", ["created_at"])

    op.create_table(
        "reports",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("owner_id", sa.String(length=32), nullable=False),
        sa.Column("dataset_id", sa.String(length=32), nullable=True),
        sa.Column("model_id", sa.String(length=32), nullable=True),
        sa.Column("job_id", sa.String(length=32), nullable=True),
        sa.Column("title", sa.String(length=220), nullable=False),
        sa.Column("template_id", sa.String(length=64), nullable=False),
        sa.Column("export_format", sa.String(length=16), nullable=False, server_default="pdf"),
        sa.Column("orientation", sa.String(length=16), nullable=False, server_default="portrait"),
        sa.Column("theme", sa.String(length=32), nullable=False, server_default="navy_blue"),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="queued"),
        sa.Column("progress", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("config", sa.JSON(), nullable=True),
        sa.Column("dataset_snapshot_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("file_path", sa.String(length=512), nullable=True),
        sa.Column("file_name", sa.String(length=255), nullable=True),
        sa.Column("file_size_bytes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("page_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("qa_summary", sa.JSON(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["dataset_id"], ["datasets.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["model_id"], ["ml_models.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_reports_owner_id", "reports", ["owner_id"])
    op.create_index("ix_reports_owner_created", "reports", ["owner_id", "created_at"])

    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("owner_id", sa.String(length=32), nullable=True),
        sa.Column("action", sa.String(length=80), nullable=False),
        sa.Column("entity_type", sa.String(length=48), nullable=False),
        sa.Column("entity_id", sa.String(length=64), nullable=True),
        sa.Column("details", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_audit_owner_created", "audit_logs", ["owner_id", "created_at"])


def downgrade() -> None:
    op.drop_table("audit_logs")
    op.drop_table("reports")
    op.drop_table("background_jobs")
    op.drop_table("customer_clusters")
    op.drop_table("ml_models")
    op.drop_table("sales_records")
    op.drop_table("datasets")
    op.drop_table("revoked_tokens")
    op.drop_table("users")
