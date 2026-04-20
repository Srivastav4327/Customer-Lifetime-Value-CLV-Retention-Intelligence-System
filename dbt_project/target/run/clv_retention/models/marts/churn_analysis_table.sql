
  
    
    

    create  table
      "clv_db"."main"."churn_analysis_table__dbt_tmp"
  
    as (
      -- marts/churn_analysis_table.sql
-- Defines churn label and features for churn analysis
WITH base AS (
    SELECT *,
        -- Churn definition: no order in last 180 days AND no active subscription
        CASE
            WHEN days_since_last_order > 180
             AND (subscription_active = false OR subscription_active IS NULL)
            THEN 1
            ELSE 0
        END AS is_churned
    FROM "clv_db"."main"."customer_behavior_features"
)
SELECT
    customer_id,
    signup_date,
    country,
    age_group,
    order_count,
    total_spent,
    avg_order_value,
    lifespan_days,
    days_since_last_order,
    refund_ratio,
    ticket_count,
    login_errors,
    cart_adds,
    total_sessions,
    checkout_rate,
    plan_type,
    monthly_fee,
    subscription_active,
    acquisition_cost,
    is_churned,
    -- Churn risk bands (rule-based, pre-ML)
    CASE
        WHEN days_since_last_order > 300 THEN 'Very High Risk'
        WHEN days_since_last_order > 180 THEN 'High Risk'
        WHEN days_since_last_order > 90  THEN 'Medium Risk'
        ELSE                                  'Low Risk'
    END AS churn_risk_band
FROM base
    );
  
  