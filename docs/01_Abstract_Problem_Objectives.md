# RetailIQ — Academic Project Documentation
## 01. Abstract, Problem Statement & Project Objectives

### 1.1 Project Abstract
**RetailIQ** is an AI-powered customer segmentation and e-commerce sales analytics platform tailored for multi-brand T-shirt retail across Indian online marketplaces. Modern apparel sellers operate across fragmented platforms (Myntra, Amazon India, Flipkart, Ajio, Brand Official Stores, Tata CLiQ) and diverse brands (such as Nike, Adidas, Puma, H&M, Zara, Levi's, Uniqlo, Roadster, HRX, and US Polo Assn). Raw transaction logs contain rich purchasing signals—recency, order frequency, spend, discounting, size/colour affinity, and return behaviour—yet standard spreadsheets fail to surface actionable behavioural segments or profitability leaks.

RetailIQ implements an end-to-end full-stack architecture combining **React + TypeScript + Vite + Tailwind CSS**, **FastAPI + SQLAlchemy + Alembic**, **PostgreSQL** (with zero-dependency SQLite local development compatibility), and **Scikit-learn K-Means Clustering** over **RFM (Recency, Frequency, Monetary)** features. The platform automates dataset validation and cleaning, dynamically discovers optimal cluster counts via the **Elbow Method** and **Silhouette Score**, generates rule-based evidence-backed business insights, and renders high-resolution vector PDF reports through **Jinja2, Plotly/Kaleido, and headless Chromium (Playwright)** with automated **PyMuPDF** quality verification.

> **Demonstration Data Disclosure:** All sample datasets shipped with RetailIQ are synthetically generated strictly for academic demonstration and algorithm evaluation. They do not represent actual commercial sales records from any named brand.

### 1.2 Problem Statement
Multi-brand e-commerce apparel retailers face four recurring analytical challenges:
1. **Unsegmented Customer Bases:** Sending identical discount promotions to high-value loyal buyers and dormant customers erodes profit margins while under-serving high-potential cohorts.
2. **Hidden Profitability Leaks:** High-volume SKUs with heavy discounts or elevated return rates often look successful in gross-sales dashboards despite dragging down net profit.
3. **Fragmented Brand & Product Intelligence:** Comparing brand market share, average selling price (ASP), repeat loyalty, size/colour demand, and regional trends requires slow manual pivot tables.
4. **Lack of Reproducible Executive Reporting:** Screenshots of web dashboards produce blurry, unsearchable exports lacking consistent snapshot isolation, filter metadata, or algorithmic validation metrics.

### 1.3 Project Objectives
- Ingest, validate, clean, deduplicate, and preview CSV/XLSX multi-brand sales datasets prior to database persistence.
- Engineer reproducible customer-level **RFM** features excluding cancelled orders and netting returns/discounts.
- Implement **K-Means Clustering** as the primary and sole machine learning algorithm with **StandardScaler** normalization, configurable outlier handling, **Elbow Method**, and **Silhouette Score** evaluation.
- Deliver dynamic segment naming grounded strictly in observed cluster centroids (e.g., *Premium Customers*, *Loyal Customers*, *Regular Shoppers*, *Budget-Conscious Customers*, *At-Risk Customers*, *Recently Acquired Customers*).
- Provide an executive SaaS interface visualizing revenue, profit, growth, brand comparisons, product heatmaps, customer histories, and interactive 2D/3D RFM scatter plots.
- Generate automated business insights with explicit numerical evidence and correlation-versus-causation caveats.
- Produce searchable, publication-grade multi-page **PDF, XLSX, CSV, PNG, and SVG** reports backed by asynchronous job processing and automated QA verification.
- Enforce strong application security (Argon2 hashing, JWT lifecycle & revocation, per-user dataset isolation, file validation, formula-injection neutralization, rate limiting).
