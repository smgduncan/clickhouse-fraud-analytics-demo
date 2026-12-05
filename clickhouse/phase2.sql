CREATE TABLE IF NOT EXISTS afg_fraud.account_hourly
(
    account_id String,
    bucket_start DateTime('UTC'),
    transaction_count UInt64,
    amount_cents UInt64
)
ENGINE = SummingMergeTree
PARTITION BY toYYYYMM(bucket_start)
ORDER BY (account_id, bucket_start);

CREATE TABLE IF NOT EXISTS afg_fraud.transactions_by_device
AS afg_fraud.transactions
ENGINE = MergeTree
PARTITION BY toYYYYMM(event_time)
ORDER BY (device_id, event_time, transaction_id);
