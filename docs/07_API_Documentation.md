# 07. REST API Documentation

Base URL prefix: `/api/v1`  
Interactive OpenAPI Swagger UI: `http://localhost:8000/docs`  
OpenAPI JSON Schema: `http://localhost:8000/openapi.json`

Protected routes require `Authorization: Bearer <access_token>`.

## Endpoint Reference

### System Health
- `GET /api/v1/health` — Liveness probe (service name, version, environment).
- `GET /api/v1/ready` — Readiness probe (DB connectivity, dialect, cache stats).

### Authentication (`/auth`)
- `POST /api/v1/auth/register` — Create user (Argon2id hash); optionally seeds isolated synthetic demo dataset.
- `POST /api/v1/auth/login` — Authenticate and issue JWT access + refresh tokens.
- `POST /api/v1/auth/refresh` — Rotate access/refresh tokens using valid refresh token.
- `POST /api/v1/auth/logout` — Revoke current access token `jti`.
- `GET /api/v1/auth/me` — Retrieve authenticated user profile.
- `POST /api/v1/auth/change-password` — Update password and bump `token_version` (invalidates old tokens).

### Dataset Management (`/datasets`)
- `GET /api/v1/datasets` — List datasets owned by authenticated user.
- `GET /api/v1/datasets/sample?fmt=csv|xlsx` — Download synthetic demonstration sample file.
- `POST /api/v1/datasets/load-demo` — Queue background job importing 18,000+ demo records + training K-Means.
- `POST /api/v1/datasets/preview` — Stage upload, validate/clean, return quality report + sample rows *before* import.
- `POST /api/v1/datasets/import` — Confirm import of staged token into DB (async job, SHA-256 duplicate protection).
- `GET /api/v1/datasets/{id}` — Retrieve single dataset metadata & quality report.
- `POST /api/v1/datasets/{id}/activate` — Switch active workspace dataset.
- `PATCH /api/v1/datasets/{id}` — Rename or update dataset description.
- `GET /api/v1/datasets/{id}/records` — Paginated, searchable raw sales record viewer.
- `DELETE /api/v1/datasets/{id}` — Cascade delete dataset, sales rows, and ML models.

### Analytics (`/analytics`)
- `GET /api/v1/analytics/filters` — Available date bounds, brands, states, categories, platforms, segments.
- `GET /api/v1/analytics/overview` — 10 executive KPIs + daily/monthly/yearly trends + brand, segment, product, geo, payment, category & acquisition charts.
- `GET /api/v1/analytics/sales` — Gross/discount/net bridge, MoM growth, platform mix, status breakdown, discount bands, weekday & city tables.
- `GET /api/v1/analytics/brands` — Side-by-side brand metrics, market share, ASP, loyalty, return rate, growth & monthly pivots.
- `GET /api/v1/analytics/products` — Category performance, sizes, colours, Category × Size heatmap, sortable/paginated SKU table.
- `GET /api/v1/analytics/search?q=` — Global search across brands, SKUs, and customers.

### Customer Intelligence (`/customers`)
- `GET /api/v1/customers` — Filterable, sortable, paginated customer list with cluster assignments & RFM scores.
- `GET /api/v1/customers/{customer_id}` — Individual profile, spending trend, brand/category affinity & recent orders.

### Machine Learning — K-Means (`/ml`)
- `GET /api/v1/ml/active` — Active trained K-Means model metadata, Elbow data, centroids, and cluster profiles.
- `GET /api/v1/ml/models` — List all versioned K-Means models for dataset.
- `POST /api/v1/ml/models/{model_id}/activate` — Switch active model version and invalidate analytics cache.
- `POST /api/v1/ml/train` — Queue concurrency-safe K-Means RFM training job (auto optimal K or manual K).
- `GET /api/v1/ml/scatter` — Interactive 2D/3D scatter points (`R, F, M`, scaled values, PCA coords, centroids).
- `GET /api/v1/ml/explain` — Structured mathematical explanation of K-Means.

### Business Insights (`/insights`)
- `GET /api/v1/insights?refresh=false` — Rule-based statistical insights with numerical evidence & correlation caveats.

### Reports & Exports (`/reports`)
- `GET /api/v1/reports/meta` — Predefined templates, report sections, chart keys & themes.
- `POST /api/v1/reports/logo` — Upload validated PNG/JPG/WEBP company logo for report covers.
- `POST /api/v1/reports/preview` — Render live HTML preview with inline vector SVG charts.
- `POST /api/v1/reports` — Queue async PDF/XLSX/CSV/PNG/SVG export with snapshot isolation.
- `GET /api/v1/reports` — List user's report history with progress & QA summaries.
- `GET /api/v1/reports/{id}` — Retrieve single report metadata.
- `POST /api/v1/reports/{id}/retry` — Safely retry a failed export.
- `GET /api/v1/reports/{id}/download` — Stream generated artifact (enforcing ownership check).
- `DELETE /api/v1/reports/{id}` — Remove report record and file artifact.

### Jobs & Audit (`/jobs`)
- `GET /api/v1/jobs` — Recent persistent background jobs.
- `GET /api/v1/jobs/{job_id}` — Poll single job status/progress.
- `GET /api/v1/jobs/audit` — Recent user audit trail entries.

## Standard Error Format
```json
{
  "success": false,
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Human-readable explanation without stack traces or secrets.",
    "details": null,
    "request_id": "a1b2c3d4e5f67890"
  }
}
```
