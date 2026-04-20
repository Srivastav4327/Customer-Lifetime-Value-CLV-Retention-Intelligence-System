
  
  create view "clv_db"."main"."int_customer_orders__dbt_tmp" as (
    -- intermediate/int_customer_orders.sql
-- Joins customers with order statistics for downstream models
WITH order_agg AS (
    SELECT
        customer_id,
        COUNT(DISTINCT order_id)     AS order_count,
        SUM(total_amount)            AS gross_revenue,
        AVG(total_amount)            AS avg_order_value,
        MIN(order_date)              AS first_order_date,
        MAX(order_date)              AS last_order_date,
        DATEDIFF('day',
            MIN(order_date),
            MAX(order_date))         AS lifespan_days,
        -- Days since last order (recency)
        DATEDIFF('day',
            MAX(order_date),
            CURRENT_DATE)            AS days_since_last_order
    FROM "clv_db"."main"."stg_orders"
    WHERE status = 'completed'
    GROUP BY customer_id
),
refund_agg AS (
    SELECT
        o.customer_id,
        COALESCE(SUM(r.refund_amount), 0) AS total_refunded,
        COUNT(r.refund_id)                AS refund_count
    FROM "clv_db"."main"."stg_orders" o
    LEFT JOIN "clv_db"."main"."stg_refunds" r ON o.order_id = r.order_id
    GROUP BY o.customer_id
)
SELECT
    c.customer_id,
    c.signup_date,
    c.referral_source,
    c.country,
    c.age_group,
    COALESCE(oa.order_count, 0)               AS order_count,
    COALESCE(oa.gross_revenue, 0)             AS gross_revenue,
    COALESCE(ra.total_refunded, 0)            AS total_refunded,
    COALESCE(oa.gross_revenue, 0)
        - COALESCE(ra.total_refunded, 0)      AS net_revenue,
    COALESCE(oa.avg_order_value, 0)           AS avg_order_value,
    COALESCE(oa.lifespan_days, 0)             AS lifespan_days,
    COALESCE(oa.days_since_last_order, 9999)  AS days_since_last_order,
    COALESCE(ra.refund_count, 0)              AS refund_count,
    oa.first_order_date,
    oa.last_order_date
FROM "clv_db"."main"."stg_customers" c
LEFT JOIN order_agg   oa ON c.customer_id = oa.customer_id
LEFT JOIN refund_agg  ra ON c.customer_id = ra.customer_id
  );
