
  
  create view "clv_db"."main"."stg_orders__dbt_tmp" as (
    -- staging/stg_orders.sql
SELECT
    order_id,
    customer_id,
    order_date::DATE           AS order_date,
    total_amount::DOUBLE       AS total_amount,
    LOWER(status)              AS status
FROM raw_orders
WHERE order_id IS NOT NULL
  );
