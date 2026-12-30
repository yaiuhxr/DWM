# 08. Testing & Quality Assurance Report

All results below reflect **actual executed runs** on the RetailIQ codebase (`Python 3.14.4`, `Node 24.15.0`, `Vite 6.4.6`, `Playwright 1.66.1`, `PyMuPDF 1.28.2`, Windows environment with local SQLite DB mode).

> **Note:** Docker Compose PostgreSQL 16 deployment manifests (`docker-compose.yml`, `backend/Dockerfile`, `frontend/Dockerfile`) are included and ready; PostgreSQL daemon testing was not executed on this host because Docker Desktop daemon was not running locally.

## 8.1 Backend Automated Test Suite (`pytest`)
Command: `cd backend && python -m pytest -v`  
Outcome: **11 passed, 0 failed, 1 warning (exit code 0), duration 101.57s**

| Test | Area Verified | Result |
|---|---|---|
| `test_health_ready_and_empty_dataset_graceful` | `/health`, `/ready` DB status, empty user returns 404 (not 500) | PASS |
| `test_analytics_accuracy_and_filters` | Exact KPI revenue/profit reconciliation vs Pandas source, brand share = 100%, Nike filter slice, sorting/pagination, customer drawer, insights evidence, ML endpoints | PASS |
| `test_graphical_pdf_xlsx_csv_svg_png_exports_and_qa` | Real Chromium multi-page PDF + PyMuPDF QA, XLSX workbook w/ native BarChart, CSV export, SVG export, cross-user report download isolation (404) | PASS |
| `test_auth_lifecycle_and_revocation` | Register, duplicate 409, wrong password 401, `/auth/me`, refresh rotation, password change invalidating prior JWTs, logout `jti` revocation | PASS |
| `test_cross_user_dataset_isolation` | User B blocked from User A's staged upload token (422), dataset GET/activate/DELETE (404), and dataset list | PASS |
| `test_cleaning_duplicates_invalid_and_financials` | Alias mapping, duplicate drop, negative qty/bad date rejection, discount fraction conversion, median `unit_cost` imputation, cancelled=0 & partial returns | PASS |
| `test_missing_required_column_raises` | Missing required columns return clean `ValidationAppError` | PASS |
| `test_file_security_and_csv_formula_sanitization` | Rejects `.exe`, fake `.xlsx`, empty `.csv`; prefixes leading `=`, `+`, `-`, `@` with `'` | PASS |
| `test_rfm_excludes_cancelled_and_uses_exact_dates` | RFM dates, non-zero frequency/monetary, cancelled exclusion, 3-digit quintile score | PASS |
| `test_kmeans_reproducibility_and_versioning` | Fixed `random_state` yields identical inertia & silhouette across `v1`/`v2`; unique segment names; revenue share sums to 100% | PASS |
| `test_kmeans_auto_optimal_k_and_tiny_dataset_guard` | Auto K matches highest Silhouette among `K≥3`; `<6` customers rejected gracefully | PASS |

## 8.2 Frontend Production Build
Command: `cd frontend && npm run build` (`tsc -b && vite build`)  
Outcome: **Exit code 0 — 0 TypeScript errors, 2,511 modules transformed**

## 8.3 Live End-to-End Browser Verification (Playwright + Headless Chrome)
Verified against live FastAPI (`127.0.0.1:8000`) and Vite (`127.0.0.1:5173`):
- Account registration with automatic isolated seeding of **19,564 synthetic sales rows** (**2,400 customers**, **13,676 orders**, **10 brands**, **2025-01-01 to 2026-12-28**, **Quality Score 98.6%**).
- Verified all **10 application routes** rendered cleanly with **0 `pageerror` exceptions** and **0 `console.error` events**:
  - Overview (Light & Dark mode)
  - Sales Analytics
  - Brand Analytics
  - Product Analytics
  - Customer Intelligence + slide-over Customer Profile Drawer
  - AI Segmentation (2D scatter, 3D WebGL RFM scatter, Elbow & Silhouette tabs, Mathematical Formulation)
  - Business Insights (evidence pills & correlation caveats)
  - Dataset Management
  - Report Studio + asynchronous PDF export
  - Settings & System Readiness

### Live Observed KPIs (Synthetic Demo Snapshot — `v2`)
- **Total Net Revenue:** ₹4,51,08,208.07 (₹4.51 Cr)
- **Total Net Profit:** ₹1,87,18,749.89 (₹1.87 Cr, 41.5% margin)
- **Total Customers:** 2,400 | **Total Orders:** 12,981 (11,546 completed)
- **Average Order Value:** ₹3,906.83 | **Net Units Sold:** 26,823
- **Repeat Purchase Rate:** 89.03% | **Return Rate:** 8.15%
- **Best-Performing Brand:** Adidas (₹83,37,021.51)
- **Revenue Growth:** +22.94% (`2026-12 vs 2026-11`)

### Live Observed K-Means Model Metrics (`v1`, `winsorize_iqr`, `n_init=20`, `random_state=42`)
- **Selected K:** `3` (auto-recommended by Silhouette among `K≥3`)
- **Silhouette Score:** `0.5138`
- **Inertia (WCSS):** `1,588.69`
- **Calinski-Harabasz Index:** `4,113.12` | **Davies-Bouldin Index:** `0.7033`
- **Convergence:** 5 iterations in `1,618.9 ms` (`2,370` customers with ≥1 revenue-generating completed order)
  - *Premium Customers*: 524 customers (69.63% rev share, Avg R=25.3d, F=9.98, M=₹56,863.01)
  - *Regular Shoppers*: 1,186 customers (21.31% rev share, Avg R=51.3d, F=3.61, M=₹7,688.33)
  - *At-Risk Customers*: 660 customers (9.07% rev share, Avg R=313.2d, F=3.07, M=₹5,879.46)

## 8.4 Automated Graphical PDF Quality Verification (`PyMuPDF`)
- **Title:** RetailIQ Business Intelligence Report (Comprehensive BI template, A4 Portrait, Navy & Blue)
- **File Size:** `1,222,781 bytes` (1.17 MB)
- **Pages:** `13` (`blank_pages: []`)
- **Embedded Charts:** `16` (vector SVGs + high-res static 3D RFM projection)
- **Selectable Text Characters:** `18,172`
- **Dataset Name Verified:** `true`
- **Visual Inspection:** Reviewed cover page, Executive Summary, Brand Performance matrix, Customer Intelligence, K-Means 2D/3D page, and ML Evaluation page. Caught and resolved 2D legend padding, 3D axis camera framing, Recharts Y-axis tick wrapping (`formatINRAxis`), instant donut rendering (`isAnimationActive={false}`), and regex-based `Page X of Y` QA validation (since page 1 intentionally omits running footers).
- **Overall QA Status:** **`passed: true`**

## 8.5 Issues Found & Resolved During QA
1. **`.local` test email rejected (`HTTP 422`):** Pydantic `email-validator` properly blocked reserved `.local` TLD; updated E2E specs to `@example.com`.
2. **SQLite temp file lock on Windows test teardown (`WinError 32`):** Added `get_engine().dispose()` before `_TMP_DIR.cleanup()` in `conftest.py`.
3. **PDF QA page-numbering check false negative on cover-less numbering:** Updated check to match `Page\s+\d+\s+of\s+\d+` regex across all pages.
4. **TypeScript strict-null error in `ReportsPage.tsx`:** Guarded `r.qa_summary?.charts_embedded ?? 0`.
5. **Visual chart spacing polish:** Added single-line `formatINRAxis` tick formatter, `isAnimationActive={false}` on PieCharts, widened 2D legend bottom margin in `chart_renderer.py`, and zoomed out 3D Plotly cameras cleanly.
