CREATE DATABASE IF NOT EXISTS afg_fraud;

CREATE TABLE IF NOT EXISTS afg_fraud.transactions
(
    transaction_id String,
    event_time DateTime64(3, 'UTC'),
    ingested_at DateTime64(3, 'UTC') DEFAULT now64(3),
    account_id String,
    customer_id String,
    device_id String,
    merchant_id String,
    merchant_category LowCardinality(String),
    amount_cents UInt32,
    currency LowCardinality(String),
    country LowCardinality(String),
    channel LowCardinality(String),
    status LowCardinality(String),
    scenario_id LowCardinality(String)
)
ENGINE = MergeTree
PARTITION BY toYYYYMM(event_time)
ORDER BY (account_id, event_time, transaction_id)
SETTINGS index_granularity = 8192;
