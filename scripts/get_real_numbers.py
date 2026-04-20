"""
get_real_numbers.py — Extract exact real numbers from the pipeline for dashboard rebuild.
"""
import duckdb, pandas as pd, json, os

con = duckdb.connect("clv_db.duckdb")

print("=== LIVE KPIs ===")
kpi = con.execute("""
SELECT COUNT(*) total,
       ROUND(SUM(net_revenue),0) total_rev,
       ROUND(AVG(avg_order_value),2) aov,
       ROUND(AVG(order_count),2) avg_ord,
       ROUND(100.0*SUM(CASE WHEN clv_segment='High Value'   THEN 1 ELSE 0 END)/COUNT(*),1) high_pct,
       ROUND(100.0*SUM(CASE WHEN clv_segment='Medium Value' THEN 1 ELSE 0 END)/COUNT(*),1) med_pct,
       ROUND(100.0*SUM(CASE WHEN clv_segment='Low Value'    THEN 1 ELSE 0 END)/COUNT(*),1) low_pct,
       ROUND(100.0*SUM(CASE WHEN clv_segment='Inactive'     THEN 1 ELSE 0 END)/COUNT(*),1) inact_pct,
       ROUND(SUM(total_refunded),0) total_refunded,
       ROUND(AVG(lifespan_days),0) avg_lifespan
FROM customer_clv
""").fetchone()
labels = ['total','total_rev','aov','avg_ord','high_pct','med_pct','low_pct','inact_pct','total_refunded','avg_lifespan']
for l, v in zip(labels, kpi):
    print(f"  {l}: {v}")

gold = pd.read_csv("data/gold/gold_customer_scores.csv")
print(f"  churn_rate: {round(gold.is_churned.mean()*100,1)}")
print(f"  avg_churn_score: {round(gold.churn_probability_score.mean(),4)}")
print(f"  high_crit_risk: {int(gold.churn_tier.isin(['High Risk','Critical Risk']).sum())}")
print(f"  churn_tier_dist: {dict(gold.churn_tier.value_counts())}")

print("\n=== REFERRAL REVENUE ===")
ref = con.execute("""
SELECT referral_source, COUNT(*) AS customers, ROUND(SUM(net_revenue),0) AS revenue
FROM customer_clv GROUP BY referral_source ORDER BY revenue DESC
""").df()
print(ref.to_string(index=False))

print("\n=== COUNTRY REVENUE ===")
ctry = con.execute("""
SELECT country, ROUND(SUM(net_revenue),0) AS revenue
FROM customer_clv WHERE country IS NOT NULL AND country != ''
GROUP BY country ORDER BY revenue DESC
""").df()
print(ctry.to_string(index=False))

print("\n=== ISSUE TYPES ===")
issues = con.execute("""
SELECT issue_type, COUNT(*) AS cnt
FROM raw_support_tickets GROUP BY issue_type ORDER BY cnt DESC
""").df()
print(issues.to_string(index=False))

print("\n=== PLAN TYPE ===")
plan = con.execute("""
SELECT COALESCE(plan_type,'no_sub') AS plan_type, COUNT(*) AS cnt
FROM customer_behavior_features GROUP BY plan_type ORDER BY cnt DESC
""").df()
print(plan.to_string(index=False))

print("\n=== ACQUISITION CHANNEL ===")
acq = con.execute("""
SELECT acquisition_channel, COUNT(*) AS customers,
       ROUND(SUM(total_spent),0) AS revenue
FROM customer_behavior_features
WHERE acquisition_channel IS NOT NULL
GROUP BY acquisition_channel ORDER BY revenue DESC
""").df()
print(acq.to_string(index=False))

print("\n=== CLV SEGMENT ===")
seg = con.execute("""
SELECT clv_segment, COUNT(*) AS cnt
FROM customer_clv GROUP BY clv_segment ORDER BY cnt DESC
""").df()
print(seg.to_string(index=False))

print("\n=== CHURN RISK BAND ===")
cb = con.execute("""
SELECT churn_risk_band, COUNT(*) AS cnt
FROM churn_analysis_table GROUP BY churn_risk_band ORDER BY cnt DESC
""").df()
print(cb.to_string(index=False))

print("\n=== ENGAGEMENT TREND ===")
eng = con.execute("""
WITH p AS (
    SELECT customer_id, order_date::DATE AS d,
           ROW_NUMBER() OVER(PARTITION BY customer_id ORDER BY order_date) AS rn,
           LAG(order_date::DATE) OVER(PARTITION BY customer_id ORDER BY order_date) AS prev
    FROM raw_orders WHERE status='completed'
),
g AS (
    SELECT customer_id, rn, DATEDIFF('day', prev, d) AS gap
    FROM p WHERE prev IS NOT NULL
),
t AS (
    SELECT customer_id,
           CASE WHEN CORR(rn, gap) > 0.3  THEN 'Declining'
                WHEN CORR(rn, gap) < -0.3 THEN 'Improving'
                ELSE 'Stable' END AS trend
    FROM g GROUP BY customer_id HAVING COUNT(*) >= 2
)
SELECT trend, COUNT(*) AS cnt FROM t GROUP BY trend ORDER BY cnt DESC
""").df()
print(eng.to_string(index=False))

print("\n=== MONTHLY REVENUE (all months) ===")
monthly = con.execute("""
SELECT strftime(order_date::DATE, '%Y-%m') AS month,
       ROUND(SUM(total_amount),0) AS revenue,
       COUNT(*) AS orders
FROM raw_orders WHERE status='completed'
GROUP BY month ORDER BY month
""").df()
print(monthly.to_string(index=False))

print("\n=== RFM SCORE DISTRIBUTIONS ===")
rec  = con.execute("SELECT recency_score, COUNT(*) AS cnt FROM customer_clv GROUP BY recency_score ORDER BY recency_score").df()
freq = con.execute("SELECT frequency_score, COUNT(*) AS cnt FROM customer_clv GROUP BY frequency_score ORDER BY frequency_score").df()
mon  = con.execute("SELECT monetary_score, COUNT(*) AS cnt FROM customer_clv GROUP BY monetary_score ORDER BY monetary_score").df()
print("Recency:");   print(rec.to_string(index=False))
print("Frequency:"); print(freq.to_string(index=False))
print("Monetary:");  print(mon.to_string(index=False))

print("\n=== FEATURE IMPORTANCE (top 12) ===")
fi = pd.read_csv("data/gold/feature_importance.csv").head(12)
print(fi.to_string(index=False))

print("\n=== MODEL METRICS ===")
print(json.dumps(json.load(open("data/gold/model_metrics.json")), indent=2))

con.close()
print("\n✅ Done")
