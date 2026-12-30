# 04. Relational Database Schema

RetailIQ uses **SQLAlchemy 2.0** with **Alembic** migrations (`backend/alembic/versions/0001_initial_schema.py`). Every table uses dialect-agnostic types compatible with both **PostgreSQL 16** (production/Docker Compose) and **SQLite 3** (local development fallback).

## Table Inventory

1. **`users`**
   - Primary key: `id` (`VARCHAR(32)` UUID hex).
   - Unique index: `email`.
   - Security columns: `password_hash` (Argon2id), `role` (`admin` | `analyst` | `viewer`), `token_version` (invalidates stale JWTs on password change), `active_dataset_id`.

2. **`revoked_tokens`**
   - Tracks logged-out JWT `jti` identifiers with `expires_at` for instant server-side revocation.

3. **`datasets`**
   - Stores per-user dataset metadata, SHA-256 `file_hash` (duplicate import protection), `is_synthetic` flag, `quality_report` JSON, `data_version` (for atomic cache invalidation & report snapshot consistency), `date_min`, `date_max`, `row_count`, `unique_customers`, `unique_orders`, `unique_brands`.
   - Composite indexes: `(owner_id, created_at)`, `(owner_id, file_hash)`.

4. **`sales_records`**
   - Canonical line-item sales table with foreign key `dataset_id ON DELETE CASCADE`.
   - Raw attributes: `customer_id`, `customer_age`, `city`, `state`, `order_id`, `product_id`, `product_name`, `brand_name`, `tshirt_category`, `colour`, `size`, `quantity`, `unit_price`, `discount_pct`, `unit_cost`, `order_date`, `order_status`, `payment_method`, `ecommerce_platform`, `customer_rating`, `returned_quantity`.
   - Persisted derived metrics: `net_quantity`, `gross_sales`, `discount_amount`, `net_revenue`, `total_cost`, `profit`.
   - Composite indexes: `(dataset_id, order_date)`, `(dataset_id, brand_name)`, `(dataset_id, tshirt_category)`, `(dataset_id, customer_id)`, `(dataset_id, state)`, `(dataset_id, order_id)`, `(dataset_id, product_id)`.

5. **`ml_models`**
   - Unique constraint: `(dataset_id, version)` for clean model versioning.
   - Persists hyperparameters (`selected_k`, `recommended_k`, `k_mode`, `outlier_method`, `random_state`, `n_init`, `max_iter`), evaluation scores (`inertia`, `silhouette_score`, `calinski_harabasz`, `davies_bouldin`), `training_time_ms`, `iterations_run`, `artifact_path` (joblib), `scaler_params`, `elbow_data`, `centroids`, `cluster_profiles`, and `preprocessing_summary`.

6. **`customer_clusters`**
   - Unique constraint: `(model_id, customer_id)`.
   - Stores customer-level RFM metrics (`recency_days`, `frequency`, `monetary`, `r_score`, `f_score`, `m_score`, `rfm_score`), standardized coordinates (`recency_scaled`, `frequency_scaled`, `monetary_scaled`), `distance_to_centroid`, 2D PCA coordinates (`pca_x`, `pca_y`), assigned `cluster_id`, dynamic `segment_name`, and behavioral summary (`city`, `state`, `preferred_brand`, `preferred_category`, `total_profit`, `avg_order_value`, `total_units`, `last_purchase_date`).

7. **`background_jobs`**
   - Persistent queue metadata for dataset imports, K-Means training, and report exports (`job_type`, `status`, `progress`, `stage_message`, `payload`, `result`, `error_message`, `attempts`, timestamps). Stale jobs are safely recovered on restart.

8. **`reports`**
   - Persistent report history linking `owner_id`, `dataset_id`, `model_id`, `dataset_snapshot_version`, `template_id`, `export_format`, `orientation`, `theme`, `file_path`, `file_size_bytes`, `page_count`, `qa_summary` (PyMuPDF report checks), and `expires_at` retention timestamp.

9. **`audit_logs`**
   - Immutable action trace (`user.register`, `user.login`, `user.password_change`, `dataset.import`, `dataset.delete`, `ml.train`, `report.create`).

## Canonical Financial Definitions
- For `Cancelled` orders: `net_quantity = 0`, `gross_sales = 0`, `discount_amount = 0`, `net_revenue = 0`, `total_cost = 0`, `profit = 0`.
- For non-cancelled orders:
  - `net_quantity = quantity - returned_quantity`
  - `gross_sales = quantity × unit_price`
  - `discount_amount = gross_sales × (discount_pct / 100)`
  - `net_revenue = net_quantity × unit_price × (1 - discount_pct / 100)`
  - `total_cost = net_quantity × unit_cost`
  - `profit = net_revenue - total_cost`
