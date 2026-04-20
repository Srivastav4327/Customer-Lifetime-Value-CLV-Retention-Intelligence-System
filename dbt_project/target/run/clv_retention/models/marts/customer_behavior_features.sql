
  
    
    

    create  table
      "clv_db"."main"."customer_behavior_features__dbt_tmp"
  
    as (
      -- marts/customer_behavior_features.sql
-- Consolidated behavioral features for ML input
SELECT
    customer_id,
    signup_date,
    country,
    age_group,
    order_count,
    net_revenue                              AS total_spent,
    avg_order_value,
    lifespan_days,
    days_since_last_order,
    refund_count,
    CASE WHEN gross_revenue > 0
         THEN ROUND(total_refunded / gross_revenue, 4) ELSE 0
    END                                     AS refund_ratio,
    ticket_count,
    open_tickets,
    refund_tickets,
    total_sessions,
    total_events,
    login_errors,
    cart_adds,
    checkouts,
    CASE WHEN total_sessions > 0
         THEN ROUND(checkouts * 1.0 / total_sessions, 4) ELSE 0
    END                                     AS checkout_rate,
    plan_type,
    monthly_fee,
    subscription_active,
    acquisition_cost,
    acquisition_channel,
    gross_revenue,
    total_refunded
FROM "clv_db"."main"."int_customer_behavior"
    );
  
  