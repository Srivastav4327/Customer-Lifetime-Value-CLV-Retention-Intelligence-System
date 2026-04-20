
  
  create view "clv_db"."main"."stg_customer_acquisition__dbt_tmp" as (
    -- staging/stg_customer_acquisition.sql
SELECT
    customer_id,
    campaign_id,
    acquisition_cost::DOUBLE   AS acquisition_cost,
    acquired_at::DATE          AS acquired_at
FROM raw_customer_acquisition
  );
