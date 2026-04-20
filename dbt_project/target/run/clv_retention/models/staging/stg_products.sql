
  
  create view "clv_db"."main"."stg_products__dbt_tmp" as (
    -- staging/stg_products.sql
SELECT
    product_id,
    category,
    price::DOUBLE              AS list_price,
    name                       AS product_name
FROM raw_products
  );
