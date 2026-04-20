"""
dump_real_data.py  — writes dashboard/real_data.js from 100% live pipeline data.
"""
import duckdb, pandas as pd, json, os, numpy as np

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
con  = duckdb.connect(os.path.join(BASE, "clv_db.duckdb"))
out  = {}

# helper
def to_rec(df):
    df = df.copy()
    for c in df.select_dtypes("object").columns:
        df[c] = df[c].fillna("").astype(str)
    for c in df.select_dtypes(include=["int64","int32","int16","int8"]).columns:
        df[c] = df[c].fillna(0).astype(int)
    for c in df.select_dtypes(include=["float64","float32"]).columns:
        df[c] = df[c].fillna(0.0).round(4)
    return df.to_dict(orient="records")

# ── load gold CSV (already has clv_segment, net_revenue, etc.) ───────────
gold = pd.read_csv(os.path.join(BASE, "data", "gold", "gold_customer_scores.csv"))
print("Gold cols:", list(gold.columns))

# ── 1. KPIs from DuckDB mart ─────────────────────────────────────────────
row = con.execute("""
SELECT COUNT(*)                                                                        AS total_customers,
       ROUND(SUM(net_revenue),0)                                                       AS total_revenue,
       ROUND(AVG(avg_order_value),2)                                                   AS avg_order_value,
       ROUND(AVG(order_count),2)                                                       AS avg_orders_per_customer,
       ROUND(100.0*SUM(CASE WHEN clv_segment='High Value'   THEN 1 ELSE 0 END)/COUNT(*),1) AS high_value_pct,
       ROUND(100.0*SUM(CASE WHEN clv_segment='Medium Value' THEN 1 ELSE 0 END)/COUNT(*),1) AS medium_value_pct,
       ROUND(100.0*SUM(CASE WHEN clv_segment='Low Value'    THEN 1 ELSE 0 END)/COUNT(*),1) AS low_value_pct,
       ROUND(100.0*SUM(CASE WHEN clv_segment='Inactive'     THEN 1 ELSE 0 END)/COUNT(*),1) AS inactive_pct,
       ROUND(SUM(total_refunded),0)                                                    AS total_refunded,
       ROUND(AVG(lifespan_days),0)                                                     AS avg_lifespan_days
FROM customer_clv
""").fetchone()
out["kpis"] = dict(zip(
    ["total_customers","total_revenue","avg_order_value","avg_orders_per_customer",
     "high_value_pct","medium_value_pct","low_value_pct","inactive_pct",
     "total_refunded","avg_lifespan_days"],
    [int(v) if isinstance(v, (int, np.integer)) else float(v) if v is not None else 0 for v in row]
))

# ── 2. Churn KPIs from gold CSV ──────────────────────────────────────────
tier_dist = {str(k): int(v) for k, v in gold["churn_tier"].value_counts().items()}
out["churn_kpis"] = {
    "churn_rate":         round(float(gold["is_churned"].mean() * 100), 1),
    "avg_churn_score":    round(float(gold["churn_probability_score"].mean()), 4),
    "high_critical_risk": int(gold["churn_tier"].isin(["High Risk","Critical Risk"]).sum()),
    "critical_only":      int((gold["churn_tier"] == "Critical Risk").sum()),
    "tier_distribution":  tier_dist,
}

# ── 3. Churn score histogram ─────────────────────────────────────────────
hist_counts, hist_edges = np.histogram(gold["churn_probability_score"], bins=10, range=(0,1))
out["churn_histogram"] = {
    "bins":   [f"{hist_edges[i]:.1f}-{hist_edges[i+1]:.1f}" for i in range(len(hist_counts))],
    "counts": [int(x) for x in hist_counts],
}

# ── 4. CLV segment distribution ──────────────────────────────────────────
out["clv_segments"] = to_rec(con.execute("""
    SELECT clv_segment AS label, COUNT(*) AS cnt, ROUND(SUM(net_revenue),0) AS revenue
    FROM customer_clv GROUP BY clv_segment ORDER BY revenue DESC
""").df())

# ── 5. Referral source revenue ───────────────────────────────────────────
out["referral_revenue"] = to_rec(con.execute("""
    SELECT referral_source AS label, COUNT(*) AS customers,
           ROUND(SUM(net_revenue),0) AS revenue
    FROM customer_clv GROUP BY referral_source ORDER BY revenue DESC
""").df())

# ── 6. Country revenue ───────────────────────────────────────────────────
out["country_revenue"] = to_rec(con.execute("""
    SELECT country AS label, ROUND(SUM(net_revenue),0) AS revenue
    FROM customer_clv WHERE country IS NOT NULL AND country != ''
    GROUP BY country ORDER BY revenue DESC
""").df())

# ── 7. Support ticket issue types ────────────────────────────────────────
out["issue_types"] = to_rec(con.execute("""
    SELECT issue_type AS label, COUNT(*) AS cnt
    FROM raw_support_tickets GROUP BY issue_type ORDER BY cnt DESC
""").df())

# ── 8. Subscription plan types ───────────────────────────────────────────
out["plan_types"] = to_rec(con.execute("""
    SELECT COALESCE(plan_type,'no_sub') AS label, COUNT(*) AS cnt
    FROM customer_behavior_features GROUP BY label ORDER BY cnt DESC
""").df())

# ── 9. Acquisition channel revenue ──────────────────────────────────────
out["acquisition_channel"] = to_rec(con.execute("""
    SELECT acquisition_channel AS label, COUNT(*) AS customers,
           ROUND(SUM(total_spent),0) AS revenue
    FROM customer_behavior_features
    WHERE acquisition_channel IS NOT NULL
    GROUP BY acquisition_channel ORDER BY revenue DESC
""").df())

# ── 10. Monthly revenue trend ────────────────────────────────────────────
out["monthly_revenue"] = to_rec(con.execute("""
    SELECT strftime(order_date::DATE, '%Y-%m') AS month,
           ROUND(SUM(total_amount),0)           AS revenue,
           COUNT(*)                             AS orders
    FROM raw_orders WHERE status='completed'
    GROUP BY month ORDER BY month
""").df())

# ── 11. Engagement trend (LAG-based) ─────────────────────────────────────
out["engagement_trend"] = to_rec(con.execute("""
    WITH p AS (
        SELECT customer_id,
               order_date::DATE AS d,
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
               CASE WHEN CORR(rn, gap)  > 0.3  THEN 'Declining'
                    WHEN CORR(rn, gap) < -0.3   THEN 'Improving'
                    ELSE 'Stable' END AS trend
        FROM g GROUP BY customer_id HAVING COUNT(*) >= 2
    )
    SELECT trend AS label, COUNT(*) AS cnt FROM t GROUP BY trend ORDER BY cnt DESC
""").df())

# ── 12. RFM distributions ────────────────────────────────────────────────
out["rfm"] = {
    "recency":   to_rec(con.execute("SELECT recency_score  AS score, COUNT(*) AS cnt FROM customer_clv GROUP BY score ORDER BY score").df()),
    "frequency": to_rec(con.execute("SELECT frequency_score AS score, COUNT(*) AS cnt FROM customer_clv GROUP BY score ORDER BY score").df()),
    "monetary":  to_rec(con.execute("SELECT monetary_score  AS score, COUNT(*) AS cnt FROM customer_clv GROUP BY score ORDER BY score").df()),
}

# ── 13. Feature importance ───────────────────────────────────────────────
fi_df = pd.read_csv(os.path.join(BASE, "data", "gold", "feature_importance.csv")).head(12)
fi_df["importance"] = fi_df["importance"].round(4)
out["feature_importance"] = fi_df.to_dict(orient="records")

# ── 14. ML metrics ───────────────────────────────────────────────────────
out["model_metrics"] = json.load(open(os.path.join(BASE, "data", "gold", "model_metrics.json")))

# ── 15. Churn risk bands ─────────────────────────────────────────────────
out["churn_risk_bands"] = to_rec(con.execute("""
    SELECT churn_risk_band AS label, COUNT(*) AS cnt
    FROM churn_analysis_table GROUP BY churn_risk_band ORDER BY cnt DESC
""").df())

# ── 16. CLV × Churn tier matrix (gold already has clv_segment) ───────────
seg_col  = "clv_segment" if "clv_segment" in gold.columns else None
tier_col = "churn_tier"

if seg_col:
    g2 = gold[[seg_col, tier_col]].copy()
else:
    clv_seg = con.execute("SELECT customer_id, clv_segment FROM customer_clv").df()
    g2 = gold[["customer_id", tier_col]].merge(clv_seg, on="customer_id", how="left")
    seg_col = "clv_segment"

g2[seg_col]  = g2[seg_col].fillna("Inactive")
g2[tier_col] = g2[tier_col].fillna("Low Risk")

seg_order  = ["High Value","Medium Value","Low Value","Inactive"]
tier_order = ["Low Risk","Moderate Risk","High Risk","Critical Risk"]
cross = pd.crosstab(g2[seg_col], g2[tier_col]).fillna(0).astype(int)
cross = cross.reindex(index=[s for s in seg_order  if s in cross.index],
                      columns=[t for t in tier_order if t in cross.columns], fill_value=0)
out["clv_churn_matrix"] = {
    "segments": list(cross.index),
    "tiers":    list(cross.columns),
    "data":     [[int(v) for v in row] for row in cross.values.tolist()],
}

# ── 17. At-risk customers table (top 25) ─────────────────────────────────
# Gold already has: customer_id, is_churned, churn_tier, churn_probability_score,
#                   net_revenue, clv_segment, order_count, avg_order_value,
#                   recency_score, frequency_score, monetary_score
# Additional cols from churn_analysis_table: ticket_count, days_since_last_order
churn_extra = con.execute(
    "SELECT customer_id, ticket_count, days_since_last_order FROM churn_analysis_table"
).df()
risk_full = gold.merge(churn_extra, on="customer_id", how="left")

# identify clv_segment column (might be 'clv_segment' already in gold)
if "clv_segment" in risk_full.columns:
    seg_filt = risk_full["clv_segment"].isin(["High Value","Medium Value"])
else:
    seg_filt = pd.Series([True]*len(risk_full))  # fallback: show all

risk_top = (risk_full[seg_filt]
            .sort_values("churn_probability_score", ascending=False)
            .head(25))

keep_cols = [c for c in ["customer_id","net_revenue","clv_segment",
                          "churn_probability_score","churn_tier","order_count",
                          "avg_order_value","ticket_count","days_since_last_order"]
             if c in risk_top.columns]
risk_top = risk_top[keep_cols].fillna(0)
for c in ["net_revenue","avg_order_value","order_count","ticket_count","days_since_last_order"]:
    if c in risk_top.columns: risk_top[c] = risk_top[c].astype(int)
out["at_risk_customers"] = risk_top.to_dict(orient="records")

# ── 18. Frustration sequence count ──────────────────────────────────────
frust = con.execute("""
    WITH login_errors AS (
        SELECT customer_id, timestamp::TIMESTAMP AS ts FROM raw_website_logs WHERE event_type='login_error'
    ),
    ticket_events AS (
        SELECT customer_id, created_at::TIMESTAMP AS ts FROM raw_support_tickets
    ),
    refund_events AS (
        SELECT o.customer_id, r.refund_date::TIMESTAMP AS ts
        FROM raw_refunds r JOIN raw_orders o ON r.order_id = o.order_id
    ),
    step1 AS (
        SELECT DISTINCT le.customer_id
        FROM login_errors le
        JOIN ticket_events te ON le.customer_id = te.customer_id
          AND te.ts > le.ts AND te.ts <= le.ts + INTERVAL '7 days'
    ),
    step2 AS (
        SELECT DISTINCT s.customer_id
        FROM step1 s
        JOIN refund_events re ON s.customer_id = re.customer_id
    )
    SELECT COUNT(*) AS n FROM step2
""").fetchone()[0]
out["frustration_customers"] = int(frust)

# ── 19. Referral depth (recursive CTE) ──────────────────────────────────
r = con.execute("""
    WITH RECURSIVE tree AS (
        SELECT customer_id, NULLIF(referred_by,'') AS referred_by, 0 AS depth
        FROM raw_customers WHERE NULLIF(referred_by,'') IS NULL
        UNION ALL
        SELECT c.customer_id, NULLIF(c.referred_by,''), t.depth + 1
        FROM raw_customers c
        JOIN tree t ON NULLIF(c.referred_by,'') = t.customer_id
        WHERE t.depth < 10
    )
    SELECT MAX(depth)  AS max_depth,
           ROUND(AVG(depth),2) AS avg_depth,
           SUM(CASE WHEN depth=0 THEN 1 ELSE 0 END) AS root_customers,
           SUM(CASE WHEN depth>0 THEN 1 ELSE 0 END) AS referred_customers
    FROM tree
""").fetchone()
out["referral_stats"] = {
    "max_depth":         int(r[0]) if r[0] is not None else 0,
    "avg_depth":         float(r[1]) if r[1] is not None else 0.0,
    "root_customers":    int(r[2]) if r[2] is not None else 0,
    "referred_customers":int(r[3]) if r[3] is not None else 0,
}

con.close()

# ── Write JS ─────────────────────────────────────────────────────────────
out_path = os.path.join(BASE, "dashboard", "real_data.js")
with open(out_path, "w", encoding="utf-8") as f:
    f.write("// Auto-generated from CLV pipeline - do not edit manually\n")
    f.write(f"const REAL_DATA = {json.dumps(out, indent=2, default=str)};\n")

print("SUCCESS — real_data.js written to", out_path)
print(f"  Customers    : {out['kpis']['total_customers']}")
print(f"  Total revenue: {out['kpis']['total_revenue']:,.0f}")
print(f"  Churn rate   : {out['churn_kpis']['churn_rate']}%")
print(f"  AUC          : {out['model_metrics']['roc_auc']}")
print(f"  Frustration  : {out['frustration_customers']} customers")
print(f"  Referral     : {out['referral_stats']}")
print(f"  Tier dist    : {out['churn_kpis']['tier_distribution']}")
