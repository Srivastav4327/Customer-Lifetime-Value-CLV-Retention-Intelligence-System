"""
audit_data.py  — pulls all real data needed for a fully data-driven dashboard.
Run from project root: python scripts/audit_data.py
"""
import duckdb, json

con = duckdb.connect("clv_db.duckdb")

results = {}

results["issue_types"] = con.execute(
    "SELECT issue_type, COUNT(*) AS cnt FROM raw_support_tickets GROUP BY issue_type ORDER BY cnt DESC"
).df().to_dict(orient="records")

results["referral_revenue"] = con.execute(
    "SELECT referral_source, COUNT(*) AS customers, ROUND(SUM(net_revenue),0) AS revenue "
    "FROM customer_clv GROUP BY referral_source ORDER BY revenue DESC"
).df().to_dict(orient="records")

results["country_revenue"] = con.execute(
    "SELECT country, COUNT(*) AS customers, ROUND(SUM(net_revenue),0) AS revenue "
    "FROM customer_clv WHERE country IS NOT NULL AND country != '' "
    "GROUP BY country ORDER BY revenue DESC"
).df().to_dict(orient="records")

results["plan_type"] = con.execute(
    "SELECT COALESCE(plan_type,'no_sub') AS plan_type, COUNT(*) AS cnt, "
    "ROUND(AVG(monthly_fee),2) AS avg_fee "
    "FROM customer_behavior_features GROUP BY plan_type ORDER BY cnt DESC"
).df().to_dict(orient="records")

results["rfm_recency"] = con.execute(
    "SELECT recency_score, COUNT(*) AS cnt FROM customer_clv GROUP BY recency_score ORDER BY recency_score"
).df().to_dict(orient="records")

results["rfm_frequency"] = con.execute(
    "SELECT frequency_score, COUNT(*) AS cnt FROM customer_clv GROUP BY frequency_score ORDER BY frequency_score"
).df().to_dict(orient="records")

results["rfm_monetary"] = con.execute(
    "SELECT monetary_score, COUNT(*) AS cnt FROM customer_clv GROUP BY monetary_score ORDER BY monetary_score"
).df().to_dict(orient="records")

results["clv_segment"] = con.execute(
    "SELECT clv_segment, COUNT(*) AS cnt, ROUND(SUM(net_revenue),0) AS revenue "
    "FROM customer_clv GROUP BY clv_segment ORDER BY revenue DESC"
).df().to_dict(orient="records")

results["churn_risk_band"] = con.execute(
    "SELECT churn_risk_band, COUNT(*) AS cnt "
    "FROM churn_analysis_table GROUP BY churn_risk_band ORDER BY cnt DESC"
).df().to_dict(orient="records")

results["acquisition_channel"] = con.execute(
    "SELECT acquisition_channel, COUNT(*) AS customers, "
    "ROUND(SUM(total_spent),0) AS revenue "
    "FROM customer_behavior_features WHERE acquisition_channel IS NOT NULL "
    "GROUP BY acquisition_channel ORDER BY revenue DESC"
).df().to_dict(orient="records")

results["monthly_revenue"] = con.execute(
    "SELECT strftime(order_date::DATE, '%Y-%m') AS month, "
    "ROUND(SUM(total_amount),0) AS revenue, COUNT(*) AS orders "
    "FROM raw_orders WHERE status='completed' GROUP BY 1 ORDER BY 1"
).df().to_dict(orient="records")

# Engagement trend via LAG
results["engagement_trend"] = con.execute("""
WITH ordered_purchases AS (
    SELECT customer_id, order_date::DATE AS order_date,
           ROW_NUMBER() OVER(PARTITION BY customer_id ORDER BY order_date) AS rn,
           LAG(order_date::DATE) OVER(PARTITION BY customer_id ORDER BY order_date) AS prev_date
    FROM raw_orders WHERE status = 'completed'
),
gaps AS (
    SELECT customer_id, rn,
           DATEDIFF('day', prev_date, order_date) AS gap
    FROM ordered_purchases WHERE prev_date IS NOT NULL
),
trend AS (
    SELECT customer_id,
           CASE WHEN CORR(rn, gap) > 0.3 THEN 'Declining'
                WHEN CORR(rn, gap) < -0.3 THEN 'Improving'
                ELSE 'Stable' END AS engagement_trend
    FROM gaps GROUP BY customer_id HAVING COUNT(*) >= 2
)
SELECT engagement_trend, COUNT(*) AS cnt FROM trend GROUP BY engagement_trend ORDER BY cnt DESC
""").df().to_dict(orient="records")

# Feature importance from file
import os, pandas as pd
fi_path = os.path.join("data", "gold", "feature_importance.csv")
if os.path.exists(fi_path):
    fi_df = pd.read_csv(fi_path).head(12)
    results["feature_importance"] = fi_df.to_dict(orient="records")

# Top at-risk high-value customers (50 rows for the table)
results["risky_high_value"] = con.execute("""
SELECT g.customer_id, g.net_revenue, g.clv_segment,
       s.churn_probability_score, s.churn_tier, s.is_churned,
       c.order_count, c.avg_order_value, c.ticket_count, c.days_since_last_order
FROM customer_clv g
JOIN (SELECT customer_id, churn_probability_score, churn_tier, is_churned
      FROM read_csv_auto('data/gold/gold_customer_scores.csv')) s
  ON g.customer_id = s.customer_id
JOIN churn_analysis_table c ON g.customer_id = c.customer_id
WHERE g.clv_segment IN ('High Value','Medium Value')
ORDER BY s.churn_probability_score DESC
LIMIT 25
""").df().to_dict(orient="records")

# Summary KPIs
kpi = con.execute("""
SELECT
    COUNT(DISTINCT g.customer_id)       AS total_customers,
    ROUND(SUM(g.net_revenue), 0)        AS total_revenue,
    ROUND(AVG(g.avg_order_value), 2)    AS avg_order_value,
    ROUND(AVG(g.order_count), 2)        AS avg_orders_per_customer,
    ROUND(AVG(g.net_revenue), 2)        AS avg_clv,
    ROUND(100.0 * SUM(CASE WHEN g.clv_segment='High Value' THEN 1 ELSE 0 END) / COUNT(*), 1) AS high_value_pct,
    ROUND(100.0 * SUM(CASE WHEN g.clv_segment='Medium Value' THEN 1 ELSE 0 END) / COUNT(*), 1) AS medium_value_pct,
    ROUND(100.0 * SUM(CASE WHEN g.clv_segment='Low Value' THEN 1 ELSE 0 END) / COUNT(*), 1) AS low_value_pct,
    ROUND(100.0 * SUM(CASE WHEN g.clv_segment='Inactive' THEN 1 ELSE 0 END) / COUNT(*), 1) AS inactive_pct,
    ROUND(SUM(g.total_refunded), 0)     AS total_refunded,
    ROUND(AVG(g.refund_ratio), 4)       AS avg_refund_ratio
FROM customer_clv g
""").fetchone()

kpi_cols = ["total_customers","total_revenue","avg_order_value","avg_orders_per_customer","avg_clv",
            "high_value_pct","medium_value_pct","low_value_pct","inactive_pct","total_refunded","avg_refund_ratio"]
results["live_kpis"] = dict(zip(kpi_cols, kpi))

ml_metrics = json.load(open("data/gold/model_metrics.json"))
results["ml_metrics"] = ml_metrics

# Churn stats from gold scores
gold_df = pd.read_csv("data/gold/gold_customer_scores.csv")
results["churn_kpis"] = {
    "avg_churn_probability": round(float(gold_df["churn_probability_score"].mean()), 4),
    "churn_rate": round(float(gold_df["is_churned"].mean() * 100), 1),
    "high_critical_risk": int(gold_df["churn_tier"].isin(["High Risk","Critical Risk"]).sum()),
    "critical_only": int((gold_df["churn_tier"] == "Critical Risk").sum()),
    "churn_tier_dist": gold_df["churn_tier"].value_counts().to_dict(),
}

# Churn probability histogram (10 bins)
import numpy as np
hist_counts, hist_edges = np.histogram(gold_df["churn_probability_score"], bins=10, range=(0,1))
results["churn_histogram"] = {
    "bins": [f"{hist_edges[i]:.1f}-{hist_edges[i+1]:.1f}" for i in range(len(hist_counts))],
    "counts": hist_counts.tolist()
}

# CLV × Churn tier cross-tab
cross = pd.crosstab(
    gold_df["clv_segment"],
    gold_df["churn_tier"]
).reset_index()
results["clv_churn_matrix"] = cross.to_dict(orient="records")

con.close()

out_path = os.path.join("dashboard", "real_data.js")
with open(out_path, "w") as f:
    f.write(f"const REAL_DATA = {json.dumps(results, indent=2, default=str)};")

print(f"✅ real_data.js written to {out_path}")
print(f"   Keys: {list(results.keys())}")
print(f"\nLive KPIs:")
for k, v in results["live_kpis"].items():
    print(f"  {k}: {v}")
print(f"\nML Metrics: {results['ml_metrics']}")
print(f"\nChurn KPIs: {results['churn_kpis']}")
