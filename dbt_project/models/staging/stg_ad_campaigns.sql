-- staging/stg_ad_campaigns.sql
SELECT
    campaign_id,
    channel,
    spend::DOUBLE              AS spend,
    start_date::DATE           AS start_date,
    impressions::BIGINT        AS impressions,
    clicks::BIGINT             AS clicks
FROM raw_ad_campaigns
