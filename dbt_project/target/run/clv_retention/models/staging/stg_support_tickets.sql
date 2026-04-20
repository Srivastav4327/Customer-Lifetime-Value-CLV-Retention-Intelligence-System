
  
  create view "clv_db"."main"."stg_support_tickets__dbt_tmp" as (
    -- staging/stg_support_tickets.sql
SELECT
    ticket_id,
    customer_id,
    issue_type,
    created_at::DATE           AS created_date,
    LOWER(status)              AS status,
    NULLIF(resolved_at, '')::DATE AS resolved_date
FROM raw_support_tickets
  );
