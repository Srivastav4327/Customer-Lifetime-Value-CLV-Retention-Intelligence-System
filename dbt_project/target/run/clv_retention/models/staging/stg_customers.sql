
  
  create view "clv_db"."main"."stg_customers__dbt_tmp" as (
    -- staging/stg_customers.sql
SELECT
    customer_id,
    signup_date::DATE          AS signup_date,
    referral_source,
    NULLIF(referred_by, '')    AS referred_by,
    country,
    age_group
FROM raw_customers
  );
