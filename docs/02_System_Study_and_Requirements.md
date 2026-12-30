# 02. Existing System, Proposed System & Requirements

## 2.1 Existing System & Limitations
Traditional small-to-mid-sized apparel analytics workflows rely on manually exported marketplace CSV sheets analyzed inside Microsoft Excel or static BI templates:
- Manual VLOOKUP/pivot aggregation breaks frequently with missing values, inconsistent headers, duplicate invoice lines, or fractional discount formats.
- Customer grouping relies on arbitrary static thresholds (e.g., "spend > ₹10,000") rather than multivariate distance-based clustering across Recency, Frequency, and Monetary dimensions.
- No concurrency-safe model versioning, reproducibility seeds, or automated Elbow/Silhouette validation.
- No built-in multi-tenant isolation, token authentication, or audit logging.
- Reports are assembled manually in Word/PowerPoint using low-resolution screenshots that quickly drift out of sync with underlying data.

## 2.2 Proposed System (RetailIQ)
RetailIQ replaces manual spreadsheet workflows with a unified, automated web platform:
- **Automated Ingestion Pipeline:** Flexible header-alias mapping, duplicate line-item removal, invalid record filtering, optional-value imputation, data-quality scoring (0–100%), and staged preview before DB import.
- **Scikit-learn K-Means Engine:** Strict RFM feature engineering, IQR winsorization / log1p handling, StandardScaler z-score normalization, multi-restart `k-means++` initialization, Elbow knee detection, Silhouette/Calinski-Harabasz/Davies-Bouldin evaluation, joblib artifact persistence, and model version history.
- **Dynamic Multi-Page Analytics UI:** Responsive executive overview, sales analytics, brand comparison matrix, product & size-colour heatmap, customer profile drawer, insights hub, dataset manager, and interactive Report Studio.
- **Asynchronous Report Engine:** Vector SVG charts via Plotly + Kaleido embedded inside print-optimized Jinja2 HTML, rendered to selectable multi-page PDFs by headless Chromium with automated PyMuPDF blank-page and text-integrity checks.

## 2.3 Software Requirements
| Layer | Technology | Purpose |
|---|---|---|
| Frontend | React 18, TypeScript 5, Vite 6 | Component architecture & fast bundling |
| Styling & UI | Tailwind CSS 3, Radix UI (Shadcn patterns), Framer Motion, Lucide | Accessible design system, dark mode & animations |
| Data Viz | Recharts, Plotly.js WebGL | Interactive 2D charts & 3D RFM scatter plots |
| State / API | TanStack Query v5 | Caching, background polling, retry & invalidation |
| Backend | Python 3.12+/3.14, FastAPI, Uvicorn, Pydantic v2 | Async REST API, validation & OpenAPI Swagger |
| ORM & Migrations | SQLAlchemy 2.0, Alembic | Relational schema & versioned migrations |
| Database | PostgreSQL 16 (production/Docker) / SQLite 3 (local Windows dev) | Persistent transactional storage |
| Data & ML | Pandas, NumPy, Scikit-learn, SciPy, Joblib | Cleaning, RFM engineering, K-Means & persistence |
| Reporting | Jinja2, Plotly + Kaleido, Playwright (Chromium), PyMuPDF, OpenPyXL | PDF, XLSX (with charts), CSV, PNG & SVG exports |
| Auth & Security | Argon2id (`argon2-cffi`), PyJWT, custom sliding-window limiter | Password hashing, JWT lifecycle & rate limiting |
| Testing | Pytest, FastAPI TestClient, Playwright Test | Unit, integration, PDF QA & E2E testing |
| Containers | Docker, Docker Compose, Nginx | Reproducible multi-service deployment |

## 2.4 Hardware Requirements
| Environment | CPU | RAM | Disk | Display / Network |
|---|---|---|---|---|
| Minimum (Local Dev) | Dual-core 2.0 GHz | 4 GB | 2 GB free | 1280×720, local loopback |
| Recommended | Quad-core 2.5+ GHz | 8–16 GB | 10 GB free | 1440×900+ desktop; broadband for fonts/Docker |
