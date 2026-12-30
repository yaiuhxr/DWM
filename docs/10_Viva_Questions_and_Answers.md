# 10. Viva Questions & Answers (AI / ML & Full-Stack)

**Q1. Why did you choose K-Means Clustering for customer segmentation?**  
A: Customer transaction logs are unlabelled regarding loyalty tiers. K-Means is fast ($O(TKNd)$), interpretable through cluster centroids in RFM space, scales linearly with customer count, and guarantees monotonic reduction of Within-Cluster Sum of Squares (inertia).

**Q2. What do R, F, and M stand for in RFM analysis, and how are cancelled orders handled?**  
A: *Recency* is days since the customer's last completed purchase relative to `max(order_date) + 1 day`; *Frequency* is the count of unique completed orders; *Monetary* is total net realized INR spend after discounts and returns. Cancelled orders are excluded so they never inflate customer value.

**Q3. Why is `StandardScaler` mandatory before K-Means on RFM features?**  
A: K-Means uses Euclidean distance. Because Monetary values are in thousands of rupees (e.g., ₹25,000) while Frequency is small (e.g., 1–20), Monetary would completely dominate distance calculations without z-score standardization ($z = (x - \mu)/\sigma$).

**Q4. How do you avoid poor random centroid initialization?**  
A: We use `k-means++` initialization (spreading initial centroids probabilistically apart) combined with multiple restarts (`n_init=20`) and a reproducible `random_state=42`.

**Q5. How do the Elbow Method and Silhouette Score complement each other?**  
A: Elbow inertia always drops as $K$ increases, so we detect the "knee" of diminishing returns via maximum perpendicular chord distance. Silhouette Score measures cohesion versus separation in $[-1, +1]$ and quantifies how cleanly clusters are separated. RetailIQ computes both along with Calinski-Harabasz and Davies-Bouldin indices.

**Q6. Are segment names like "Premium Customers" hardcoded to specific customer IDs?**  
A: No. After K-Means finishes, the backend computes standardized z-scores across the actual discovered centroids `(R, F, M)` and assigns unique business labels dynamically based on each cluster's real centroid rank.

**Q7. How does RetailIQ handle outliers before clustering?**  
A: Analysts can pick IQR Winsorization (default), `log1p` + IQR, 1st–99th percentile clipping, or none. Capping prevents one extreme wholesale buyer from dragging an entire centroid away from typical shoppers.

**Q8. What is inertia in K-Means?**  
A: Inertia (WCSS) is the sum of squared Euclidean distances from every point to its assigned cluster centroid: $J = \sum_k \sum_{z_i \in C_k} \|z_i - \mu_k\|_2^2$. Lower inertia means tighter clusters, though it must be balanced against $K$ using Elbow/Silhouette to avoid overfitting.

**Q9. How do you ensure PDF report numbers always match the dashboard?**  
A: Both the dashboard and the report engine call the exact same `analytics_service.py` functions and cache layer using the active `dataset_id`, `data_version` snapshot, `model_id`, and identical filter parameters. Charts are generated directly from backend analytics using Plotly + Kaleido as vector SVGs (not dashboard screenshots).

**Q10. How does Playwright generate PDFs better than browser screenshots?**  
A: Playwright feeds print-optimized HTML/CSS containing embedded vector SVGs to headless Chromium's PDF print engine. Text remains fully selectable and searchable, charts remain sharp at any zoom level, CSS `@page` rules manage A4 portrait/landscape running headers/footers and page counters, and `PyMuPDF` automatically audits the resulting PDF for blank pages and content integrity.

**Q11. How do you prevent one user from viewing another user's uploaded dataset or PDF?**  
A: Every route enforces JWT authentication and filters queries explicitly by `owner_id == current_user.id`. Staged upload tokens and logo IDs are bound to the owning user prefix, and file downloads validate resolved paths strictly inside configured storage directories to block path traversal.

**Q12. What security measures protect CSV/XLSX uploads and exports?**  
A: Uploads validate extensions, file sizes, ZIP headers, `[Content_Types].xml`, and uncompressed size (zip-bomb protection) plus binary-byte checks for CSVs. Exported spreadsheet cells neutralize formula injection (CWE-1236) by prefixing leading `=`, `+`, `-`, `@` characters with an apostrophe.

**Q13. How are passwords stored?**  
A: Using **Argon2id** (`argon2-cffi`), a memory-hard cryptographic password hashing algorithm resistant to GPU brute-force attacks. No plaintext passwords or hardcoded secrets are stored in code.

**Q14. Why does RetailIQ support both PostgreSQL and SQLite?**  
A: PostgreSQL 16 is the primary production database configured in `docker-compose.yml` with connection pooling and Alembic migrations. Because SQLAlchemy 2.0 models use dialect-agnostic types, SQLite acts as a zero-dependency local fallback on Windows so evaluators can run the entire platform immediately without installing a PostgreSQL service.

**Q15. How do automated Business Insights distinguish correlation from causation?**  
A: Every generated insight cites concrete numerical evidence from the dataset (e.g., Pearson `r`, return rate delta, revenue share) alongside an explicit epistemic caveat noting that observational transaction logs capture correlations rather than proven causal mechanisms.
