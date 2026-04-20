# 📊 Customer Lifetime Value (CLV) & Retention Intelligence System

> **Portfolio-grade end-to-end analytics project** demonstrating advanced SQL, dbt Core, XGBoost churn prediction, and BI-ready dashboard outputs.

---

## 🎯 Problem Statement

Businesses lose revenue not only by failing to acquire customers, but by failing to **retain** them. This project answers three core business questions:

1. **Who are our most valuable customers, and what segments do they fall into?**  
2. **Which customers are likely to churn — and how soon?**  
3. **What behavioral signals predict disengagement before it's too late?**

---

## 🧩 Data Architecture — 11 Tables, 3 Domains

```
Commerce Domain          Experience Domain        Marketing & Finance
─────────────────        ─────────────────        ───────────────────
customers                support_tickets          ad_campaigns
orders                   website_logs             customer_acquisition
order_items              bug_reports              refunds
products                                          subscriptions
```

> All data is **synthetically generated** (`scripts/generate_data.py`) with realistic distributions and referral chains (500 customers, ~1,800 orders, ~8,000 events).

---

## 🛠️ Technology Stack

| Layer         | Tool                  |
|---------------|-----------------------|
| Database      | DuckDB (embedded)     |
| Transformation| dbt Core 1.x          |
| ML / Python   | XGBoost, scikit-learn, pandas |
| Visualization | HTML + Chart.js (Power BI–ready CSVs also exported) |
| Logging       | JSON execution log    |

---

## 🏗️ Data Flow

```
Raw CSVs (data/raw/)
    │
    ▼
DuckDB: raw_* tables     ← scripts/load_to_duckdb.py
    │
    ▼
dbt Staging (views)      ← stg_customers, stg_orders, stg_refunds ...
    │
    ▼
dbt Intermediate (views) ← int_customer_orders, int_customer_behavior
    │
    ▼
dbt Marts (tables)       ← customer_clv, customer_behavior_features, churn_analysis_table
    │
    ▼
ML Pipeline              ← ml/churn_model.py → XGBoost → churn_probability_score
    │
    ▼
Gold Layer (data/gold/)  ← gold_customer_scores.csv + model_metrics.json
    │
    ▼
Dashboard (dashboard/)   ← index.html (Chart.js, 6 tabs)
```

---

## 📊 Analytical Capabilities

### 1. Customer Lifetime Value (CLV)
- **Total revenue, frequency, AOV** per customer
- **RFM scoring** (Recency 1–5 · Frequency 1–5 · Monetary 1–5)
- **Segments**: High Value (≥$800) · Medium Value (≥$200) · Low Value · Inactive

### 2. Advanced SQL Techniques

| Technique | Model | Description |
|-----------|-------|-------------|
| **Recursive CTE** | `advanced_analytics.sql` | Referral hierarchy tree with depth & direct-referral count |
| **LAG() window function** | `vw_purchase_gap_analysis` | Inter-purchase gap, trend correlation (declining vs improving engagement) |
| **Frustration sequence** | `vw_frustration_sequences` | Pattern: `login_error → support_ticket → refund` within time windows |

### 3. Churn Prediction (XGBoost)
- **19 behavioral features** engineered from all 3 data domains
- **Churn definition**: No completed order in 180 days + no active subscription
- **Model output**: `churn_probability_score` (0–1) + `churn_tier` (4 bands)
- **Performance**: ROC-AUC ≈ 0.784

---

## 🤖 Top Churn Predictors (Feature Importance)

| Rank | Feature | Importance |
|------|---------|------------|
| 1 | `days_since_last_order` | 28% |
| 2 | `total_spent` | 18% |
| 3 | `order_count` | 13% |
| 4 | `avg_order_value` | 10% |
| 5 | `ticket_count` | 8% |

---

## 🚀 How to Run

```bash
# 1. Install dependencies
pip install duckdb dbt-duckdb xgboost scikit-learn pandas

# 2. Generate raw data
python scripts/generate_data.py

# 3. Load to DuckDB
python scripts/load_to_duckdb.py

# 4. Run dbt models
cd dbt_project
dbt run --profiles-dir .
cd ..

# 5. Run ML pipeline
python ml/churn_model.py

# 6. Build dashboard data
python scripts/build_dashboard_data.py

# 7. Open dashboard
start dashboard/index.html
```

---

## 📁 Project Structure

```
PROJNEW/
├── data/
│   ├── raw/                  ← 11 synthetic CSVs
│   └── gold/                 ← ML output + mart exports
├── scripts/
│   ├── generate_data.py      ← Synthetic data generator
│   ├── load_to_duckdb.py     ← CSV → DuckDB loader
│   ├── advanced_analytics.sql← Advanced SQL views
│   └── build_dashboard_data.py
├── dbt_project/
│   ├── models/
│   │   ├── staging/          ← 10 staging models
│   │   ├── intermediate/     ← 2 enrichment models
│   │   └── marts/            ← 3 gold mart tables
│   ├── dbt_project.yml
│   └── profiles.yml
├── ml/
│   └── churn_model.py        ← XGBoost pipeline
├── dashboard/
│   ├── index.html            ← Interactive dashboard (6 tabs)
│   └── dashboard_data.js     ← Pre-computed data
├── logs/
│   └── execution_log.json    ← Step-by-step audit trail
└── README.md
```

---

## 💡 Key Business Insights

| Insight | Recommendation |
|---------|----------------|
| ~38% of customers are inactive (no orders ≥180 days) | Run win-back email campaigns with discount |
| High-value customers with high churn score = most urgent retention | Assign account managers, offer loyalty rewards |
| Billing & shipping top support issue types | Improve fulfilment SLAs to reduce ticket load |
| Referral channel delivers high LTV customers | Increase referral incentive budget |
| Pro/Enterprise subscribers churn at half the rate of free-tier | Promote upgrade paths in-product |

---

## 📋 Execution Log

All steps are logged to `logs/execution_log.json` with: step ID, timestamp, action, input, output, status, and state snapshot — enabling full **rollback traceability**.

---

*Built as a portfolio demonstration of production-grade data engineering + analytics practices.*
