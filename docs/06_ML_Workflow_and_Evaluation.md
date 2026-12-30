# 06. Machine Learning Workflow & Dynamic Segment Interpretation

## 6.1 End-to-End 10-Stage Pipeline (`backend/app/services/ml_pipeline.py`)
1. **Data Preprocessing:** Filter `sales_records` to `Completed` and `Partially Returned` line items with `net_quantity > 0` and `net_revenue > 0`.
2. **Missing-Value Treatment:** Median imputation fallback for any unexpected nulls in engineered numeric fields; mode extraction for city/state/preferred brand/category.
3. **Customer-Level Feature Engineering:** Compute exact `recency_days`, `frequency`, `monetary`, `total_profit`, `avg_order_value`, `total_units`, and 1–5 RFM quintile scores (`r_score`, `f_score`, `m_score`).
4. **Outlier Handling:** Apply configured strategy (`winsorize_iqr`, `log1p_iqr`, `clip_p99`, or `none`) and log exact capped counts in `preprocessing_summary`.
5. **Feature Scaling:** Fit `StandardScaler` on `(R, F, M)` and persist `mean_` and `scale_` inside `ml_models.scaler_params` and the joblib artifact.
6. **Optimal K Sweep:** Run K-Means for $K=2..K_{\max}$, recording inertia, Silhouette, Calinski-Harabasz, and Davies-Bouldin indices for every candidate $K$.
7. **Final Model Training:** Fit `KMeans(init="k-means++", n_init=20, max_iter=300, random_state=42)` using either recommended $K$ or user-specified manual $K$.
8. **Customer Cluster Assignment & PCA Projection:** Assign cluster labels, Euclidean distance to centroid, and 2D PCA coordinates for optional PCA scatter plotting.
9. **Dynamic Cluster Profiling & Naming:** Inverse-transform centroids back to original INR/days/order units, compute empirical z-scores *across the actual discovered centroids*, and assign unique interpretable names:
   - *Premium Customers* — lowest recency, highest frequency & monetary value
   - *Loyal Customers* — frequent recent repeat buyers with strong spend
   - *Regular Shoppers* — balanced mid-range RFM characteristics
   - *Budget-Conscious Customers* — lower average spend and moderate/low frequency
   - *At-Risk Customers* — highest recency gap since last completed order
   - *Recently Acquired Customers* — very low recency with low initial order count
   - *(Distinct qualifiers such as High-Value Dormant / Growth Potential / Core Value Shoppers are used when $K > 6$.)*
10. **Model Evaluation & Persistence:** Serialize `(kmeans, scaler, pca)` via `joblib`, increment dataset-scoped model `version`, deactivate previous active version atomically, persist `customer_clusters` rows in chunks, and invalidate cached analytics.

## 6.2 Concurrency Safety & Failure Recovery
A per-dataset mutex (`threading.Lock` registry) prevents simultaneous overlapping K-Means runs against the same dataset (`HTTP 409 Conflict` returned gracefully). Database writes execute inside transactional scopes; if training fails (e.g., fewer than 6 active customers), prior active model versions remain intact and the platform stays fully usable.
