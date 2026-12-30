<div align="center">

# RetailIQ

### AI-Powered Customer Segmentation & E-Commerce Sales Analytics Platform

Multi-brand T-shirt e-commerce analytics (INR), **K-Means RFM customer segmentation**, evidence-backed business insights, and a publication-grade **graphical PDF / XLSX / CSV / PNG / SVG Report Studio**.

[![React](https://img.shields.io/badge/React-18.3-2563EB?style=flat-square&logo=react&logoColor=white)](https://react.dev)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.7-3178C6?style=flat-square&logo=typescript&logoColor=white)](https://www.typescriptlang.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-059669?style=flat-square&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-0F172A?style=flat-square&logo=postgresql&logoColor=white)](https://www.postgresql.org)
[![Scikit-learn](https://img.shields.io/badge/Scikit--learn-K--Means_RFM-F7931E?style=flat-square&logo=scikit-learn&logoColor=white)](https://scikit-learn.org)
[![Playwright](https://img.shields.io/badge/PDF_Engine-Playwright_+_Kaleido-45BA4B?style=flat-square&logo=playwright&logoColor=white)](https://playwright.dev)
[![Docker](https://img.shields.io/badge/Docker-Compose_Ready-2496ED?style=flat-square&logo=docker&logoColor=white)](https://www.docker.com)

[Features](#key-features) · [Architecture](#architecture) · [Quick Start](#quick-start) · [K-Means ML](#machine-learning--k-means-rfm) · [Report Studio](#graphical-pdf--export-engine) · [API](#api-overview) · [Tests & QA](#verified-testing--qa-results) · [Docs](#academic-documentation)

</div>

---

> [!IMPORTANT]
> **Synthetic Demonstration Data Disclosure:** Built-in sample datasets contain ~19,500 synthetically generated T-shirt sales records across 2,400 customers and 10 brand labels (*Nike, Adidas, Puma, H&M, Zara, Levi's, Uniqlo, Roadster, HRX, US Polo Assn*) strictly for analytics, reporting, and K-Means machine learning demonstration. They do **not** represent actual commercial sales data from any named brand.

---

## Table of Contents

- [Project Overview](#project-overview)
- [Key Features](#key-features)
- [Architecture](#architecture)
- [Machine Learning — K-Means RFM](#machine-learning--k-means-rfm)
- [Graphical PDF & Export Engine](#graphical-pdf--export-engine)
- [Dataset Schema & Financial Rules](#dataset-schema--financial-rules)
- [Technology Stack](#technology-stack)
- [Security & Stability](#security--stability)
- [Quick Start](#quick-start)
- [Environment Configuration](#environment-configuration)
- [API Overview](#api-overview)
- [Verified Testing & QA Results](#verified-testing--qa-results)
- [Project Structure](#project-structure)
- [Academic Documentation](#academic-documentation)
- [Troubleshooting](#troubleshooting)

---

## Project Overview

**RetailIQ** transforms raw multi-brand e-commerce transaction logs (CSV/XLSX) into executive intelligence and reproducible customer segments:

- **End-to-end full-stack platform:** React + TypeScript SPA, FastAPI REST API, SQLAlchemy 2.0 + Alembic migrations, PostgreSQL 16 (with zero-dependency SQLite local fallback for Windows), and persistent background jobs.
- **No static mockups or hardcoded results:** Every KPI card, chart, segment label, business insight, and exported PDF figure is computed dynamically from the user's persisted dataset and trained Scikit-learn K-Means model.
- **Built for both business presentations and academic evaluation:** Combines a Linear/Stripe-inspired SaaS interface (light & dark modes) with full mathematical documentation, ER/DFD diagrams, and viva Q&As.

---

## Key Features

| Module | Route | Capabilities |
|---|---|---|
| **Executive Overview** | `/` | 10 animated KPI cards (INR), daily/monthly/yearly revenue vs. profit, segment donut, brand share, category margins, geo states, payment rails, customer acquisition, top SKUs, drill-downs & global filters |
| **Sales Analytics** | `/sales` | Gross-to-net revenue bridge, MoM growth bars, stacked COGS/profit, discount band margin impact, e-commerce platform mix, weekday demand pattern, top cities & order status breakdown |
| **Customer Intelligence** | `/customers` | Searchable, filterable, paginated customer table + slide-over profile panel showing RFM scores, centroid distance, spending trend, preferred brands/categories, and order history |
| **AI Segmentation** | `/segmentation` | K-Means RFM training lab (auto optimal K or manual K, outlier strategy, `n_init`, seed), live job progress, **2D scatter** (`R/F/M/PCA`), **interactive 3D WebGL RFM scatter**, Elbow & Silhouette plots, cluster profiles, centroids, model versioning & mathematical formulation |
| **Brand Analytics** | `/brands` | Side-by-side multi-brand toggle comparison, revenue vs. profit, dataset market share, monthly brand trendlines, ASP, repeat loyalty, return rate, growth & category preferences |
| **Product Analytics** | `/products` | Performance across 7 T-shirt styles (*Oversized, Regular Fit, Slim Fit, Polo, Graphic, Printed, Plain*), best-selling sizes & colours, **Category × Size heatmap**, sortable/paginated SKU table |
| **Business Insights** | `/insights` | Rule-based statistical insights engine surfacing top brands, profit drivers, high-volume low-margin SKUs, high-return outliers, discount correlations & win-back cohorts — every insight cites numerical evidence and correlation-vs-causation caveats |
| **Dataset Management** | `/datasets` | Drag-and-drop CSV/XLSX upload with flexible header mapping, validation, duplicate & invalid-row removal, missing-value imputation, **preview & quality report BEFORE import**, downloadable CSV/XLSX samples, one-click demo loader & SHA-256 duplicate protection |
| **Report Studio** | `/reports` | 7 templates, selectable & reorderable sections, custom title/logo upload, 4 colour themes, A4 portrait/landscape, live HTML preview, async **PDF / XLSX / CSV / PNG / SVG** exports, history, retry & PyMuPDF QA badges |
| **Settings** | `/settings` | Account info, password change (invalidates old tokens), Light/Dark/System theme switcher, live backend/DB/cache readiness card & Swagger Docs link |

---

## Architecture

```mermaid
flowchart LR
    U["Browser (Analyst / Admin)"] -->|REST + JWT| FE["React + TypeScript SPA<br/>(Vite / Nginx)"]
    FE -->|/api/v1/*| API["FastAPI Backend<br/>(Rate Limit · Security Headers · CORS)"]
    API --> AUTH["Auth Service<br/>(Argon2id + JWT + Revocation)"]
    API --> DP["Data Pipeline<br/>(CSV/XLSX Validation & Cleaning)"]
    API --> AN["Analytics & Insights<br/>(Pandas + Versioned TTL Cache)"]
    API --> ML["K-Means ML Pipeline<br/>(RFM + StandardScaler + Joblib)"]
    API --> JOBS["Persistent Job Queue<br/>(ThreadPoolExecutor)"]
    JOBS --> DP
    JOBS --> ML
    JOBS --> RPT["Report Engine<br/>(Jinja2 + Plotly/Kaleido + Playwright PDF + PyMuPDF QA)"]
    API --> DB[("PostgreSQL 16<br/>(SQLite Local Fallback)")]
    JOBS --> DB
    ML --> FS[("Storage<br/>models / reports / uploads / logos")]
    RPT --> FS
```

---

## Machine Learning — K-Means RFM

**K-Means Clustering** (`k-means++`, `n_init=20`, reproducible `random_state=42`) is strictly the sole ML algorithm used for customer segmentation.

```mermaid
flowchart LR
    A["Completed Orders<br/>(Net of Returns & Discounts)"] --> B["Customer RFM<br/>(Recency · Frequency · Monetary)"]
    B --> C["Outlier Handling<br/>(IQR Winsorize / Log1p / P99)"]
    C --> D["StandardScaler<br/>z = (x - μ) / σ"]
    D --> E["K Sweep (2..max_k)<br/>Elbow & Silhouette"]
    E --> F["Final K-Means Fit<br/>+ PCA 2D Projection"]
    F --> G["Dynamic Centroid Naming<br/>& Model Versioning"]
```

- **RFM Definitions:**
  - **Recency (R):** Days between deterministic reference date (`max(order_date) + 1 day`) and customer's last completed order.
  - **Frequency (F):** Count of unique completed (or partially retained) orders.
  - **Monetary (M):** Total realized net spend (INR) post-discount and post-return. Cancelled orders are excluded.
- **Validation Indices:** Within-Cluster Sum of Squares (Inertia) + perpendicular-chord **Elbow detection**, **Silhouette Score** (`[-1, 1]`), **Calinski-Harabasz**, and **Davies-Bouldin**.
- **Dynamic Segment Labels:** Computed strictly from relative z-scores of the actual discovered cluster centroids (never hardcoded customer IDs): *Premium Customers*, *Loyal Customers*, *Regular Shoppers*, *Budget-Conscious Customers*, *At-Risk Customers*, *Recently Acquired Customers* (plus distinct fallback qualifiers when `K > 6`).
- **Concurrency & Persistence:** Per-dataset training mutex prevents overlapping jobs (`HTTP 409`); fitted `kmeans`, `scaler`, and `pca` artifacts persist via `joblib` with full version history.

---

## Graphical PDF & Export Engine

Server-side exports are generated directly from backend analytics results (never blurry dashboard screenshots):

- **7 Predefined Templates:** Comprehensive BI · Executive Sales · Customer Segmentation · Brand Performance · Product Analytics · ML Evaluation · Academic Project
- **4 Colour Themes:** Executive Navy & Blue · Emerald & Slate · Charcoal Minimal · Royal Indigo
- **PDF Rendering:** Vector SVG charts via **Plotly + Kaleido** + high-res static 3D RFM projection inside print-optimized **Jinja2** HTML (`@page` A4 portrait/landscape, running headers/footers, `Page X of Y`, repeated `<thead>`), rendered via **Playwright headless Chromium** (with automatic Chrome/Edge fallback on Windows).
- **Automated Report QA (`PyMuPDF`):** Every generated PDF is automatically audited for `%PDF-` signature, page count, blank pages, selectable text count, embedded charts, dataset name, and page numbering.

| Format | Contents |
|---|---|
| **PDF** | Multi-page searchable executive report with cover page, KPIs, vector charts, tables & insights |
| **XLSX** | Multi-sheet formatted workbook (Summary, Brands, Monthly Trends, Products, Segments, Raw Slice) with native embedded Excel charts |
| **CSV** | Filtered raw analytical records with CWE-1236 formula-injection sanitization |
| **PNG / SVG** | Individual high-resolution raster or scalable vector chart downloads |

---

## Dataset Schema & Financial Rules

| Category | Attributes |
|---|---|
| **Customer** | `customer_id`*, `customer_age` (optional), `city`, `state` |
| **Order & Product** | `order_id`*, `product_id`*, `product_name`, `brand_name`*, `tshirt_category`*, `colour`, `size` |
| **Pricing & Status** | `quantity`*, `unit_price`* (INR), `discount` / `discount_pct`, `unit_cost`, `order_date`*, `order_status` |
| **Channel & Feedback** | `payment_method`, `ecommerce_platform`, `customer_rating` (optional), `returned_quantity` |

<sub>`*` Required columns (flexible header aliases accepted automatically during upload).</sub>

**Canonical Derived Calculations:**
- `Cancelled` orders contribute `0` to `net_quantity`, `gross_sales`, `discount_amount`, `net_revenue`, `total_cost`, and `profit`.
- Non-cancelled orders:
  - `net_quantity = quantity − returned_quantity`
  - `gross_sales = quantity × unit_price`
  - `net_revenue = net_quantity × unit_price × (1 − discount_pct / 100)`
  - `total_cost = net_quantity × unit_cost`
  - `profit = net_revenue − total_cost`

---

## Technology Stack

| Layer | Technologies |
|---|---|
| **Frontend** | React 18, TypeScript 5, Vite 6, Tailwind CSS 3, Radix UI (Shadcn patterns), Framer Motion, Lucide Icons, Recharts, Plotly.js WebGL, TanStack Query v5, Sonner |
| **Backend** | Python 3.12+/3.14, FastAPI, Uvicorn, Pydantic v2, SQLAlchemy 2.0, Alembic, Pandas, NumPy, Scikit-learn, SciPy, Joblib |
| **Reporting** | Jinja2, Plotly + Kaleido, Playwright (Chromium), PyMuPDF, OpenPyXL, XlsxWriter |
| **Database & Infra** | PostgreSQL 16 (Docker primary) / SQLite 3 (local Windows fallback), Docker & Docker Compose, Nginx |
| **Testing** | Pytest, FastAPI TestClient, Playwright Test |

---

## Security & Stability

- **Authentication:** Argon2id password hashing (`argon2-cffi`), JWT access & refresh tokens with server-side `jti` revocation on logout, and `token_version` invalidation on password change.
- **No Hardcoded Secrets:** `SECRET_KEY` is loaded from `.env` (auto-generated locally into gitignored `data/.jwt_secret` in dev; required in production).
- **Multi-Tenant Isolation:** Every dataset, staged upload, logo, ML model, job, and report enforces `owner_id == current_user.id`.
- **Upload & Export Hardening:** Extension/MIME/magic-byte checks, XLSX zip-bomb limits, path-traversal guards, and CSV formula-injection neutralization.
- **API Hardening:** Configurable CORS, sliding-window rate limiter, security headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `CSP`), and sanitized error responses (never leaks stack traces or DB credentials).
- **Performance:** Connection pooling (Postgres) / WAL mode (SQLite), composite DB indexes, paginated endpoints, and version-keyed TTL analytics cache with instant invalidation on mutations.

---

## Quick Start

> For cloud PaaS deployment (**Render 1-Click Blueprint**, **Railway**, **Docker Compose VPS**, and **Cloudflare Quick Tunnel**), see [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md).

### Option A — Docker Compose (Recommended · PostgreSQL 16)

1. Copy `.env.example` to `.env` and set **strong random values** for `SECRET_KEY` and `POSTGRES_PASSWORD`:
   ```powershell
   Copy-Item .env.example .env
   python -c "import secrets; print(secrets.token_urlsafe(48))"
   ```
2. Build and start PostgreSQL, FastAPI backend, and Nginx-served React frontend:
   ```powershell
   docker compose up --build
   ```
3. Access:
   - **Web App:** `http://localhost:8080`
   - **Swagger Docs:** `http://localhost:8000/docs`
   - **Health / Ready:** `http://localhost:8000/api/v1/ready`

### Option B — Windows One-Command Local Setup (SQLite Dev Mode)

```powershell
.\start-windows.ps1
```

### Option C — Manual Local Setup

```powershell
Copy-Item .env.example .env

# Terminal 1 — Backend
cd backend
python -m pip install -r requirements.txt
python -m alembic upgrade head
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# Terminal 2 — Frontend
cd frontend
npm install
npm run dev -- --host 127.0.0.1 --port 5173
```

### First-Time Sign-In (No Hardcoded Credentials)

1. Open `http://127.0.0.1:5173` (or `http://localhost:8080` in Docker).
2. Click **Create Account**.
3. Enter your **Full Name**, a valid **Email** (standard domain, e.g. `@example.com` or `@gmail.com` — `.local` is rejected by `email-validator`), and a **Password** (8+ characters).
4. Keep **Pre-load synthetic demo dataset** checked and click **Create Workspace**.
5. *(Optional)* To pre-seed an account automatically on startup, set `DEMO_USER_EMAIL` and `DEMO_USER_PASSWORD` in your local `.env`.

> **PDF Browser Note:** On Windows, Playwright automatically falls back to installed Google Chrome or Microsoft Edge if Playwright's bundled Chromium is absent. To install bundled Chromium explicitly: `python -m playwright install chromium`.

---

## Environment Configuration

Key variables in [`.env.example`](.env.example):

| Variable | Description | Default |
|---|---|---|
| `ENVIRONMENT` | `development` or `production` (`SECRET_KEY` required in prod) | `development` |
| `SECRET_KEY` | Random JWT signing secret (≥ 24 chars) | Auto-generated in dev |
| `DATABASE_URL` | PostgreSQL URI (`postgresql+psycopg2://...`) or SQLite path | `sqlite:///./data/retailiq.db` |
| `ALLOWED_ORIGINS` | Comma-separated CORS allowlist | Localhost dev & Docker ports |
| `MAX_UPLOAD_MB` | Maximum CSV/XLSX upload size | `50` |
| `REPORT_RETENTION_DAYS` | Days before expired report artifacts are cleaned up | `30` |
| `REPORT_TIMEOUT_SECONDS` | Max Playwright PDF render timeout | `180` |
| `DEMO_USER_EMAIL` / `DEMO_USER_PASSWORD` | Optional env-configured startup seed account | *(empty)* |
| `VITE_API_URL` | Frontend API base URL | `http://localhost:8000/api/v1` |

---

## API Overview

Base prefix: **`/api/v1`** · Interactive Swagger UI: **`/docs`** · Full spec: [`docs/07_API_Documentation.md`](docs/07_API_Documentation.md)

| Group | Endpoints |
|---|---|
| **Health** | `GET /health` · `GET /ready` |
| **Auth** | `POST /auth/register` · `POST /auth/login` · `POST /auth/refresh` · `POST /auth/logout` · `GET /auth/me` · `POST /auth/change-password` |
| **Datasets** | `GET /datasets` · `GET /datasets/sample` · `POST /datasets/load-demo` · `POST /datasets/preview` · `POST /datasets/import` · `GET/PATCH/DELETE /datasets/{id}` · `POST /datasets/{id}/activate` · `GET /datasets/{id}/records` |
| **Analytics** | `GET /analytics/filters` · `GET /analytics/overview` · `GET /analytics/sales` · `GET /analytics/brands` · `GET /analytics/products` · `GET /analytics/search` |
| **Customers** | `GET /customers` · `GET /customers/{customer_id}` |
| **ML (K-Means)** | `GET /ml/active` · `GET /ml/models` · `POST /ml/models/{id}/activate` · `POST /ml/train` · `GET /ml/scatter` · `GET /ml/explain` |
| **Insights** | `GET /insights` |
| **Reports** | `GET /reports/meta` · `POST /reports/logo` · `POST /reports/preview` · `POST /reports` · `GET /reports` · `GET/DELETE /reports/{id}` · `POST /reports/{id}/retry` · `GET /reports/{id}/download` |
| **Jobs & Audit** | `GET /jobs` · `GET /jobs/{job_id}` · `GET /jobs/audit` |

---

## Verified Testing & QA Results

Run tests locally:

```powershell
# Backend unit, integration, ML, isolation & real PDF/XLSX/CSV/SVG QA
cd backend
python -m pytest -v

# Frontend type-check & production bundle
cd frontend
npm run build

# End-to-end Playwright suite (with backend :8000 & frontend :5173 running)
cd frontend
npx playwright test
```

Latest verified run summary (recorded in [`docs/08_Testing_and_QA_Report.md`](docs/08_Testing_and_QA_Report.md)):

| Suite | Result |
|---|---|
| Backend `pytest` | **11 passed, 0 failed** (`exit 0`, `101.57s`) |
| Frontend `tsc -b && vite build` | **Exit 0**, `0` TypeScript errors, `2,511` modules |
| Live Playwright E2E Audit (Chrome) | All **10 pages** verified, **0 page errors**, **0 console errors** |
| Demo Dataset Seeded | `19,564` rows · `2,400` customers · `13,676` orders · `10` brands · Quality `98.6%` |
| K-Means Model (`v1`, auto `K=3`) | Silhouette `0.5138` · Inertia `1,588.69` · CH `4,113.12` · DB `0.7033` · `5` iterations |
| Generated PDF QA (`PyMuPDF`) | **13 pages**, `1.17 MB`, **16 charts**, `18,172` selectable chars, `0` blank pages, **`passed: true`** |

> <sub>Note: Local live verification ran in SQLite dev mode because Docker Desktop daemon was not running on the test host; PostgreSQL 16 Docker Compose manifests and Alembic migrations are configured for containerized deployment.</sub>

---

## Project Structure

```text
├── backend/
│   ├── app/
│   │   ├── api/routes/         # auth, datasets, analytics, customers, ml, insights, reports, jobs, health
│   │   ├── core/               # config, security (Argon2id/JWT), cache, rate_limit, logging, exceptions
│   │   ├── db/                 # base, session (pooling / WAL), models (9 relational tables)
│   │   ├── schemas/            # Pydantic v2 request/response schemas
│   │   ├── services/           # data_generator, data_pipeline, ml_pipeline, analytics, insights, jobs, chart_renderer, report_service, bootstrap
│   │   ├── templates/          # report_template.html (print-optimized Jinja2 A4 portrait/landscape)
│   │   └── utils/              # INR formatting, CWE-1236 CSV defense, upload & path security
│   ├── alembic/                # Versioned migrations (PostgreSQL & SQLite)
│   ├── tests/                  # Pytest suite (auth, isolation, pipeline, ML, analytics, PDF QA)
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/         # UI primitives, Sidebar, Topbar, AppShell, KpiCard, FilterBar, PlotlyChart
│   │   ├── context/            # AuthContext, ThemeContext, FilterContext
│   │   ├── lib/                # API client (JWT refresh), INR formatters
│   │   ├── pages/              # Auth + all 10 analytics, ML, report & settings pages
│   │   └── types/              # TypeScript interfaces
│   ├── e2e/                    # Playwright E2E spec (retailiq.spec.ts)
│   ├── Dockerfile
│   ├── nginx.conf
│   └── package.json
├── docs/                       # Academic documentation (01–10 + consolidated index)
├── docker-compose.yml          # PostgreSQL 16 + FastAPI + Nginx React SPA
├── .env.example                # Environment variable template (no secrets)
├── start-windows.ps1           # One-command local Windows launcher
└── README.md
```

---

## Academic Documentation

Complete presentation-ready documentation lives in [`docs/`](docs/):

1. [`01_Abstract_Problem_Objectives.md`](docs/01_Abstract_Problem_Objectives.md) — Abstract, problem statement & objectives
2. [`02_System_Study_and_Requirements.md`](docs/02_System_Study_and_Requirements.md) — Existing vs. proposed system & requirements
3. [`03_Architecture_DFD_ER_Diagrams.md`](docs/03_Architecture_DFD_ER_Diagrams.md) — Mermaid architecture, DFD Level 0/1 & ER diagram
4. [`04_Database_Schema.md`](docs/04_Database_Schema.md) — Relational schema, indexes & financial definitions
5. [`05_KMeans_Algorithm_and_Math.md`](docs/05_KMeans_Algorithm_and_Math.md) — Mathematical formulation (RFM, StandardScaler, `k-means++`, WCSS, Silhouette)
6. [`06_ML_Workflow_and_Evaluation.md`](docs/06_ML_Workflow_and_Evaluation.md) — 10-stage Scikit-learn pipeline & dynamic naming
7. [`07_API_Documentation.md`](docs/07_API_Documentation.md) — REST API reference & error format
8. [`08_Testing_and_QA_Report.md`](docs/08_Testing_and_QA_Report.md) — Executed pytest, Playwright & PDF QA report
9. [`09_Advantages_Limitations_Future_Conclusion.md`](docs/09_Advantages_Limitations_Future_Conclusion.md) — Advantages, limitations, future scope & conclusion
10. [`10_Viva_Questions_and_Answers.md`](docs/10_Viva_Questions_and_Answers.md) — 15 technical viva Q&As

---

## Troubleshooting

<details>
<summary><strong>Registration returns HTTP 422 "special-use or reserved name"</strong></summary>

`email-validator` rejects reserved TLDs such as `.local`. Use a standard domain format like `analyst@example.com` or `name@gmail.com`.
</details>

<details>
<summary><strong>PDF export fails saying Chromium is missing</strong></summary>

On Windows, RetailIQ automatically falls back to system Google Chrome or Microsoft Edge. On Linux/headless servers without Chrome, install Playwright's Chromium binary:
```bash
python -m playwright install --with-deps chromium
```
</details>

<details>
<summary><strong>Switching from SQLite to local PostgreSQL</strong></summary>

Update `DATABASE_URL` in `.env` to `postgresql+psycopg2://USER:PASSWORD@localhost:5432/retailiq`, then run `python -m alembic upgrade head` inside `backend/`.
</details>

<details>
<summary><strong>Port 8000 or 5173 is already in use</strong></summary>

Start Uvicorn with `--port 8001` (and update `VITE_API_URL`) or Vite with `--port 5174`.
</details>

---

<div align="center">

**RetailIQ** — Built with React, TypeScript, FastAPI, PostgreSQL, Scikit-learn, Plotly & Playwright.  
<sub>All built-in sample data is synthetically generated strictly for demonstration and academic evaluation.</sub>

</div>
