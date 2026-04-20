-- staging/stg_website_logs.sql
SELECT
    event_id,
    customer_id,
    event_type,
    timestamp::TIMESTAMP       AS event_timestamp,
    page,
    session_id
FROM raw_website_logs
