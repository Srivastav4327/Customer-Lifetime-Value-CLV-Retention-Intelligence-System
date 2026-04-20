
  
  create view "clv_db"."main"."stg_subscriptions__dbt_tmp" as (
    -- staging/stg_subscriptions.sql
SELECT
    subscription_id,
    customer_id,
    plan_type,
    start_date::DATE                      AS start_date,
    NULLIF(end_date, '')::DATE            AS end_date,
    monthly_fee::DOUBLE                   AS monthly_fee,
    is_active::BOOLEAN                    AS is_active
FROM raw_subscriptions
  );
