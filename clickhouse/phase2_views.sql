CREATE MATERIALIZED VIEW IF NOT EXISTS afg_fraud.account_hourly_mv
TO afg_fraud.account_hourly AS
SELECT account_id, toStartOfHour(event_time) AS bucket_start,
       count() AS transaction_count, sum(toUInt64(amount_cents)) AS amount_cents
FROM afg_fraud.transactions
GROUP BY account_id, bucket_start;

CREATE MATERIALIZED VIEW IF NOT EXISTS afg_fraud.transactions_by_device_mv
TO afg_fraud.transactions_by_device AS
SELECT * FROM afg_fraud.transactions;
