
  
  create view "clv_db"."main"."stg_refunds__dbt_tmp" as (
    -- staging/stg_refunds.sql
SELECT
    refund_id,
    order_id,
    refund_amount::DOUBLE      AS refund_amount,
    refund_date::DATE          AS refund_date,
    reason
FROM raw_refunds
  );
