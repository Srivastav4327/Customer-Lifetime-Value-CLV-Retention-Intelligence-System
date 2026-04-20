-- ============================================================
-- advanced_analytics.sql
-- Advanced SQL Analytics for CLV & Retention Intelligence
-- Run via DuckDB CLI or Python duckdb connector
-- ============================================================

-- ────────────────────────────────────────────────────────────
-- A) CUSTOMER LIFETIME VALUE — Total Revenue, Frequency, AOV
-- ────────────────────────────────────────────────────────────
CREATE OR REPLACE VIEW vw_customer_clv AS
WITH order_stats AS (
    SELECT
        o.customer_id,
        COUNT(DISTINCT o.order_id)               AS order_count,
        SUM(o.total_amount)                      AS total_revenue,
        AVG(o.total_amount)                      AS avg_order_value,
        MIN(o.order_date)                        AS first_order_date,
        MAX(o.order_date)                        AS last_order_date,
        DATEDIFF('day', MIN(o.order_date::DATE),
                        MAX(o.order_date::DATE)) AS customer_lifespan_days
    FROM raw_orders o
    WHERE o.status = 'completed'
    GROUP BY o.customer_id
),
refund_stats AS (
    SELECT
        o.customer_id,
        COALESCE(SUM(r.refund_amount), 0)        AS total_refunded,
        COUNT(r.refund_id)                       AS refund_count
    FROM raw_orders o
    LEFT JOIN raw_refunds r ON o.order_id = r.order_id
    GROUP BY o.customer_id
),
ticket_stats AS (
    SELECT customer_id, COUNT(*) AS ticket_count
    FROM raw_support_tickets
    GROUP BY customer_id
),
sub_stats AS (
    SELECT customer_id, plan_type, is_active
    FROM raw_subscriptions
)
SELECT
    c.customer_id,
    c.signup_date,
    c.referral_source,
    c.country,
    COALESCE(os.order_count, 0)                       AS order_count,
    COALESCE(os.total_revenue, 0)                     AS total_revenue,
    COALESCE(rs.total_refunded, 0)                    AS total_refunded,
    COALESCE(os.total_revenue, 0)
        - COALESCE(rs.total_refunded, 0)              AS net_revenue,
    COALESCE(os.avg_order_value, 0)                   AS avg_order_value,
    COALESCE(os.customer_lifespan_days, 0)            AS lifespan_days,
    COALESCE(ts.ticket_count, 0)                      AS ticket_count,
    COALESCE(rs.refund_count, 0)                      AS refund_count,
    ss.plan_type,
    COALESCE(ss.is_active, false)                     AS subscription_active,
    CASE
        WHEN COALESCE(os.total_revenue, 0) >= 800    THEN 'High Value'
        WHEN COALESCE(os.total_revenue, 0) >= 200    THEN 'Medium Value'
        ELSE                                               'Low Value'
    END                                               AS clv_segment,
    os.first_order_date,
    os.last_order_date
FROM raw_customers c
LEFT JOIN order_stats  os ON c.customer_id = os.customer_id
LEFT JOIN refund_stats rs ON c.customer_id = rs.customer_id
LEFT JOIN ticket_stats ts ON c.customer_id = ts.customer_id
LEFT JOIN sub_stats    ss ON c.customer_id = ss.customer_id;


-- ────────────────────────────────────────────────────────────
-- B) RECURSIVE CTE — Referral Hierarchy & Depth
-- ────────────────────────────────────────────────────────────
CREATE OR REPLACE VIEW vw_referral_hierarchy AS
WITH RECURSIVE referral_tree AS (
    -- Anchor: root customers (no referrer)
    SELECT
        customer_id,
        NULLIF(referred_by, '') AS referred_by,
        0                       AS referral_depth,
        customer_id             AS root_referrer
    FROM raw_customers
    WHERE NULLIF(referred_by, '') IS NULL

    UNION ALL

    -- Recursive: customers referred by someone
    SELECT
        c.customer_id,
        NULLIF(c.referred_by, ''),
        rt.referral_depth + 1,
        rt.root_referrer
    FROM raw_customers c
    INNER JOIN referral_tree rt
        ON NULLIF(c.referred_by, '') = rt.customer_id
    WHERE rt.referral_depth < 10   -- guard against cycles
)
SELECT
    rt.customer_id,
    rt.referred_by,
    rt.referral_depth,
    rt.root_referrer,
    COUNT(children.customer_id) AS direct_referrals
FROM referral_tree rt
LEFT JOIN referral_tree children
    ON rt.customer_id = NULLIF(children.referred_by, '')
GROUP BY
    rt.customer_id, rt.referred_by, rt.referral_depth, rt.root_referrer;


-- ────────────────────────────────────────────────────────────
-- C) WINDOW FUNCTIONS — Inter-purchase Gap Analysis
-- ────────────────────────────────────────────────────────────
CREATE OR REPLACE VIEW vw_purchase_gap_analysis AS
WITH ordered_purchases AS (
    SELECT
        customer_id,
        order_date::DATE             AS order_date,
        total_amount,
        ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY order_date) AS purchase_rank,
        LAG(order_date::DATE) OVER (PARTITION BY customer_id ORDER BY order_date) AS prev_order_date
    FROM raw_orders
    WHERE status = 'completed'
),
gap_calc AS (
    SELECT
        customer_id,
        order_date,
        prev_order_date,
        purchase_rank,
        total_amount,
        DATEDIFF('day', prev_order_date, order_date) AS days_since_last_purchase,
        AVG(DATEDIFF('day', prev_order_date, order_date))
            OVER (PARTITION BY customer_id) AS avg_gap_days
    FROM ordered_purchases
    WHERE prev_order_date IS NOT NULL
),
engagement_trend AS (
    SELECT
        customer_id,
        COUNT(*)                                                AS gap_observations,
        AVG(days_since_last_purchase)                           AS avg_purchase_gap,
        MAX(days_since_last_purchase)                           AS max_gap,
        MIN(days_since_last_purchase)                           AS min_gap,
        -- Increasing gap = declining engagement
        CORR(purchase_rank, days_since_last_purchase)           AS gap_trend_correlation,
        CASE
            WHEN CORR(purchase_rank, days_since_last_purchase) > 0.3
                THEN 'Declining Engagement'
            WHEN CORR(purchase_rank, days_since_last_purchase) < -0.3
                THEN 'Improving Engagement'
            ELSE 'Stable'
        END                                                     AS engagement_trend
    FROM gap_calc
    GROUP BY customer_id
)
SELECT * FROM engagement_trend;


-- ────────────────────────────────────────────────────────────
-- D) FRUSTRATION SEQUENCE DETECTION
--    Pattern: login_error → support_ticket → refund
-- ────────────────────────────────────────────────────────────
CREATE OR REPLACE VIEW vw_frustration_sequences AS
WITH login_errors AS (
    SELECT customer_id,
           timestamp::TIMESTAMP AS event_ts,
           'login_error'        AS event_type
    FROM raw_website_logs
    WHERE event_type = 'login_error'
),
ticket_events AS (
    SELECT customer_id,
           created_at::TIMESTAMP AS event_ts,
           'support_ticket'      AS event_type
    FROM raw_support_tickets
),
refund_events AS (
    SELECT o.customer_id,
           r.refund_date::TIMESTAMP AS event_ts,
           'refund'                 AS event_type
    FROM raw_refunds r
    JOIN raw_orders o ON r.order_id = o.order_id
),
-- Step 1: login_error → support_ticket within 7 days
step1 AS (
    SELECT
        le.customer_id,
        le.event_ts  AS login_error_ts,
        te.event_ts  AS ticket_ts
    FROM login_errors le
    JOIN ticket_events te
        ON le.customer_id = te.customer_id
       AND te.event_ts > le.event_ts
       AND te.event_ts <= le.event_ts + INTERVAL '7 days'
),
-- Step 2: support_ticket → refund within 14 days
full_frustration AS (
    SELECT
        s1.customer_id,
        s1.login_error_ts,
        s1.ticket_ts,
        re.event_ts AS refund_ts
    FROM step1 s1
    JOIN refund_events re
        ON s1.customer_id = re.customer_id
       AND re.event_ts > s1.ticket_ts
       AND re.event_ts <= s1.ticket_ts + INTERVAL '14 days'
)
SELECT
    customer_id,
    COUNT(*) AS frustration_event_count,
    MIN(login_error_ts) AS first_frustration_ts,
    MAX(refund_ts)      AS last_frustration_ts
FROM full_frustration
GROUP BY customer_id;
