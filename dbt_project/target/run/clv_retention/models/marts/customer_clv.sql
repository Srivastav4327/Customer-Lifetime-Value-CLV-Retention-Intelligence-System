
  
    
    

    create  table
      "clv_db"."main"."customer_clv__dbt_tmp"
  
    as (
      -- marts/customer_clv.sql
-- Gold layer: Customer Lifetime Value with segmentation
SELECT
    customer_id,
    signup_date,
    referral_source,
    country,
    age_group,
    order_count,
    gross_revenue,
    total_refunded,
    net_revenue,
    avg_order_value,
    lifespan_days,
    days_since_last_order,
    refund_count,
    -- Refund ratio
    CASE WHEN gross_revenue > 0
         THEN ROUND(total_refunded / gross_revenue, 4) ELSE 0
    END                                     AS refund_ratio,
    -- CLV Segmentation
    CASE
        WHEN net_revenue >= 800              THEN 'High Value'
        WHEN net_revenue >= 200              THEN 'Medium Value'
        WHEN net_revenue > 0                 THEN 'Low Value'
        ELSE                                      'Inactive'
    END                                     AS clv_segment,
    -- RFM proxy scores (1-5)
    NTILE(5) OVER (ORDER BY days_since_last_order ASC)  AS recency_score,
    NTILE(5) OVER (ORDER BY order_count DESC)           AS frequency_score,
    NTILE(5) OVER (ORDER BY net_revenue DESC)           AS monetary_score,
    first_order_date,
    last_order_date
FROM "clv_db"."main"."int_customer_orders"
    );
  
  