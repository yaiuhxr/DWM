# 03. System Architecture, Data Flow Diagrams & ER Diagram

## 3.1 High-Level System Architecture
```mermaid
flowchart LR
    U["Web Browser (Analyst / Admin)"] -->|HTTPS / REST + JWT| NGX["React + TypeScript SPA\n(Vite / Nginx)"]
    NGX -->|/api/v1/*| API["FastAPI Backend\n(Rate Limit, Security Headers, CORS)"]
    API --> AUTH["Auth Service\n(Argon2 + JWT + Revocation)"]
    API --> DP["Data Pipeline\n(CSV/XLSX Validation & Cleaning)"]
    API --> AN["Analytics & Insights Engine\n(Pandas + TTL Versioned Cache)"]
    API --> ML["K-Means ML Pipeline\n(RFM + StandardScaler + Joblib)"]
    API --> JOBS["Persistent Background Job Queue\n(ThreadPoolExecutor)"]
    JOBS --> DP
    JOBS --> ML
    JOBS --> RPT["Report Engine\n(Jinja2 + Plotly/Kaleido + Playwright PDF + PyMuPDF QA)"]
    API --> DB[("PostgreSQL 16\n(SQLite Local Fallback)")]
    JOBS --> DB
    ML --> FS[("Artifacts Storage\n(/data/models, /reports, /uploads, /logos)")]
    RPT --> FS
```

## 3.2 Data Flow Diagram (DFD — Level 0 Context)
```mermaid
flowchart LR
    EXT1["E-Commerce Analyst"] -->|"CSV/XLSX Upload, Filters,\nK-Means Params, Report Config"| SYS(("RetailIQ\nPlatform"))
    SYS -->|"Interactive KPIs, 2D/3D Clusters,\nInsights, PDF/XLSX/CSV/SVG/PNG"| EXT1
    EXT2["System Administrator"] -->|"ENV Config, DB Migrations,\nHealth Monitoring"| SYS
    SYS -->|"Structured Logs, Readiness Status"| EXT2
```

## 3.3 Data Flow Diagram (DFD — Level 1)
```mermaid
flowchart TD
    A["1.0 Authentication\n& Access Control"] --> D1[("users & revoked_tokens")]
    B["2.0 Dataset Ingestion\n& Quality Validation"] --> D2[("datasets & sales_records")]
    D2 --> C["3.0 Analytics &\nInsights Engine"]
    D2 --> E["4.0 RFM Feature Eng.\n& K-Means Training"]
    E --> D3[("ml_models &\ncustomer_clusters")]
    D3 --> C
    C --> F["5.0 Interactive Dashboard\n& Customer Intelligence"]
    C --> G["6.0 Report Studio\n& QA Export Engine"]
    D3 --> G
    G --> D4[("reports &\nbackground_jobs")]
```

## 3.4 Entity-Relationship (ER) Diagram
```mermaid
erDiagram
    USERS ||--o{ DATASETS : owns
    USERS ||--o{ REVOKED_TOKENS : revokes
    USERS ||--o{ ML_MODELS : trains
    USERS ||--o{ BACKGROUND_JOBS : queues
    USERS ||--o{ REPORTS : generates
    DATASETS ||--o{ SALES_RECORDS : contains
    DATASETS ||--o{ ML_MODELS : versions
    DATASETS ||--o{ CUSTOMER_CLUSTERS : segments
    ML_MODELS ||--o{ CUSTOMER_CLUSTERS : assigns
    DATASETS ||--o{ REPORTS : snapshots
    ML_MODELS ||--o{ REPORTS : references

    USERS {
        string id PK
        string email UK
        string full_name
        string password_hash
        string role
        int token_version
        string active_dataset_id
    }
    DATASETS {
        string id PK
        string owner_id FK
        string name
        string file_hash
        boolean is_synthetic
        string status
        int row_count
        int unique_customers
        int data_version
        json quality_report
    }
    SALES_RECORDS {
        int id PK
        string dataset_id FK
        string customer_id
        string order_id
        string product_id
        string brand_name
        string tshirt_category
        string colour
        string size
        int quantity
        float unit_price
        float discount_pct
        float unit_cost
        date order_date
        string order_status
        string payment_method
        string ecommerce_platform
        float customer_rating
        int returned_quantity
        float net_revenue
        float profit
    }
    ML_MODELS {
        string id PK
        string dataset_id FK
        int version
        boolean is_active
        int selected_k
        int recommended_k
        float inertia
        float silhouette_score
        float training_time_ms
        json elbow_data
        json centroids
        json cluster_profiles
    }
    CUSTOMER_CLUSTERS {
        int id PK
        string model_id FK
        string dataset_id FK
        string customer_id
        int cluster_id
        string segment_name
        float recency_days
        int frequency
        float monetary
        string rfm_score
        float pca_x
        float pca_y
    }
    REPORTS {
        string id PK
        string owner_id FK
        string dataset_id FK
        string model_id FK
        string title
        string export_format
        string status
        int page_count
        json qa_summary
    }
```
