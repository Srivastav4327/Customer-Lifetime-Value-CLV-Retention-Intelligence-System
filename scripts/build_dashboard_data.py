"""
build_dashboard_data.py
Exports all mart tables to CSVs for Power BI + builds HTML dashboard data.
"""

import os
import json
import duckdb
import pandas as pd
from datetime import datetime

BASE_DIR  = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH   = os.path.join(BASE_DIR, "clv_db.duckdb")
GOLD_DIR  = os.path.join(BASE_DIR, "data", "gold")
DASH_DIR  = os.path.join(BASE_DIR, "dashboard")

os.makedirs(GOLD_DIR, exist_ok=True)
os.makedirs(DASH_DIR, exist_ok=True)

con = duckdb.connect(DB_PATH)

exports = {
    "customer_clv":               "SELECT * FROM customer_clv",
    "customer_behavior_features": "SELECT * FROM customer_behavior_features",
    "churn_analysis_table":       "SELECT * FROM churn_analysis_table",
}

for name, query in exports.items():
    df = con.execute(query).df()
    path = os.path.join(GOLD_DIR, f"{name}.csv")
    df.to_csv(path, index=False)
    print(f"Exported {name}: {len(df)} rows → {path}")

# Load gold scores
gold = pd.read_csv(os.path.join(GOLD_DIR, "gold_customer_scores.csv"))
clv  = pd.read_csv(os.path.join(GOLD_DIR, "customer_clv.csv"))
feat = pd.read_csv(os.path.join(GOLD_DIR, "customer_behavior_features.csv"))

# Build summary stats for dashboard
summary = {
    "total_customers":       int(len(clv)),
    "total_revenue":         float(clv["net_revenue"].sum()),
    "avg_order_value":       float(clv["avg_order_value"].mean()),
    "avg_orders_per_customer": float(clv["order_count"].mean()),
    "high_value_pct":        float((clv["clv_segment"] == "High Value").mean() * 100),
    "medium_value_pct":      float((clv["clv_segment"] == "Medium Value").mean() * 100),
    "low_value_pct":         float((clv["clv_segment"] == "Low Value").mean() * 100),
    "churn_rate":            float(gold["is_churned"].mean() * 100),
    "high_churn_risk_count": int(gold["churn_tier"].isin(["High Risk","Critical Risk"]).sum()),
    "avg_churn_score":       float(gold["churn_probability_score"].mean()),
}

# CLV segment distribution
clv_dist = clv["clv_segment"].value_counts().to_dict()

# Churn tier distribution
churn_dist = gold["churn_tier"].value_counts().to_dict()

# Revenue by referral source
rev_by_source = clv.groupby("referral_source")["net_revenue"].sum().round(2).to_dict()

# Revenue by country
rev_by_country = clv.groupby("country")["net_revenue"].sum().round(2).to_dict()

# Monthly revenue trend (from orders table)
orders_df = con.execute("""
    SELECT
        strftime(order_date::DATE, '%Y-%m') AS month,
        SUM(total_amount)                   AS revenue,
        COUNT(*)                            AS order_count
    FROM raw_orders
    WHERE status = 'completed'
    GROUP BY 1
    ORDER BY 1
""").df()

monthly_revenue = orders_df.to_dict(orient="records")

# Top 10 high-value churners (highest spend + high churn score)
risky_high_value = gold[gold["clv_segment"].isin(["High Value", "Medium Value"])] \
    .sort_values("churn_probability_score", ascending=False) \
    .head(10)[["customer_id", "net_revenue", "churn_probability_score", "clv_segment", "churn_tier"]] \
    .to_dict(orient="records")

dashboard_data = {
    "generated_at":     datetime.now().isoformat(),
    "summary":          summary,
    "clv_distribution": clv_dist,
    "churn_distribution": churn_dist,
    "revenue_by_source": rev_by_source,
    "revenue_by_country": rev_by_country,
    "monthly_revenue":  monthly_revenue,
    "risky_high_value": risky_high_value,
}

data_js_path = os.path.join(DASH_DIR, "dashboard_data.js")
with open(data_js_path, "w") as f:
    f.write(f"const DASHBOARD_DATA = {json.dumps(dashboard_data, indent=2)};")

print(f"\n✅ Dashboard data exported to {data_js_path}")
con.close()
