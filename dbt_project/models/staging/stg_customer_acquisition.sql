-- staging/stg_customer_acquisition.sql
SELECT
    customer_id,
    campaign_id,
    acquisition_cost::DOUBLE   AS acquisition_cost,
    acquired_at::DATE          AS acquired_at
FROM raw_customer_acquisition
