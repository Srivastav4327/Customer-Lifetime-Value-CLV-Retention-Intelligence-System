
  
  create view "clv_db"."main"."stg_order_items__dbt_tmp" as (
    -- staging/stg_order_items.sql
SELECT
    item_id,
    order_id,
    product_id,
    quantity::INTEGER          AS quantity,
    price::DOUBLE              AS unit_price
FROM raw_order_items
  );
