
  
  create view "clv_db"."main"."int_customer_behavior__dbt_tmp" as (
    -- intermediate/int_customer_behavior.sql
-- Enriches with support tickets, engagement, and subscription data
WITH ticket_agg AS (
    SELECT
        customer_id,
        COUNT(*)                                    AS ticket_count,
        SUM(CASE WHEN status = 'open' THEN 1 ELSE 0 END) AS open_tickets,
        SUM(CASE WHEN issue_type = 'refund_request' THEN 1 ELSE 0 END) AS refund_tickets
    FROM "clv_db"."main"."stg_support_tickets"
    GROUP BY customer_id
),
session_agg AS (
    SELECT
        customer_id,
        COUNT(DISTINCT session_id)                  AS total_sessions,
        COUNT(*)                                     AS total_events,
        SUM(CASE WHEN event_type = 'login_error' THEN 1 ELSE 0 END)  AS login_errors,
        SUM(CASE WHEN event_type = 'add_to_cart' THEN 1 ELSE 0 END)  AS cart_adds,
        SUM(CASE WHEN event_type = 'checkout' THEN 1 ELSE 0 END)     AS checkouts,
        MAX(event_timestamp)                         AS last_activity_ts
    FROM "clv_db"."main"."stg_website_logs"
    GROUP BY customer_id
),
sub_info AS (
    SELECT
        customer_id,
        plan_type,
        monthly_fee,
        is_active,
        start_date AS sub_start_date,
        end_date   AS sub_end_date
    FROM "clv_db"."main"."stg_subscriptions"
),
acq_info AS (
    SELECT
        ca.customer_id,
        ca.acquisition_cost,
        ac.channel AS acquisition_channel
    FROM "clv_db"."main"."stg_customer_acquisition" ca
    LEFT JOIN "clv_db"."main"."stg_ad_campaigns"   ac ON ca.campaign_id = ac.campaign_id
)
SELECT
    co.*,
    COALESCE(ta.ticket_count, 0)                   AS ticket_count,
    COALESCE(ta.open_tickets, 0)                   AS open_tickets,
    COALESCE(ta.refund_tickets, 0)                 AS refund_tickets,
    COALESCE(sa.total_sessions, 0)                 AS total_sessions,
    COALESCE(sa.total_events, 0)                   AS total_events,
    COALESCE(sa.login_errors, 0)                   AS login_errors,
    COALESCE(sa.cart_adds, 0)                      AS cart_adds,
    COALESCE(sa.checkouts, 0)                      AS checkouts,
    si.plan_type,
    COALESCE(si.monthly_fee, 0)                    AS monthly_fee,
    COALESCE(si.is_active, false)                  AS subscription_active,
    ai.acquisition_cost,
    ai.acquisition_channel
FROM "clv_db"."main"."int_customer_orders" co
LEFT JOIN ticket_agg ta ON co.customer_id = ta.customer_id
LEFT JOIN session_agg sa ON co.customer_id = sa.customer_id
LEFT JOIN sub_info    si ON co.customer_id = si.customer_id
LEFT JOIN acq_info    ai ON co.customer_id = ai.customer_id
  );
