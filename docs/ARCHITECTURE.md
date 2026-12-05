# Architecture

```mermaid
flowchart LR
    Browser[Local browser] -->|localhost:18501| Dashboard[Streamlit dashboard]
    Generator[Python generator] -->|batched inserts| Source[(Account-sorted transactions)]
    Dashboard -->|queries and one-event injection| Source
    Source -->|incremental view| Device[(Device-sorted transactions)]
    Source -->|incremental view| Hourly[(Hourly account signals)]
    Dashboard -->|shared-device lookup| Device
    Dashboard -->|hourly chart| Hourly
    subgraph Compose[Isolated Docker Compose project]
        Dashboard
        Generator
        Source
        Device
        Hourly
    end
```

ClickHouse 26.10.6 runs in a dedicated ARM64 Docker Compose service with persistent named volumes and a localhost HTTP port. Python uses the supported `clickhouse-connect` client. A single MergeTree table stores integer AUD cents, UTC event and ingestion timestamps, and synthetic account, device, and merchant identifiers.

Phase 4 packages the Python client, Streamlit console, generator, and checks in a second ARM64 image. The dashboard and optional generator connect over their private Compose network using the service name `clickhouse`. The host only exposes localhost ports for ClickHouse HTTP and Streamlit. A shared `.runtime` bind mount carries the generator's short-lived acknowledgement report to the dashboard. The stopped ClickHouse data volume can be archived and restored with its matching local `.env`; an offline bundle also contains both images and repository source.

```mermaid
sequenceDiagram
    actor Investigator
    participant Dashboard
    participant ClickHouse
    Investigator->>Dashboard: Inject synthetic payment
    Dashboard->>ClickHouse: Insert one unique transaction ID
    ClickHouse-->>Dashboard: Insert acknowledged
    loop Until ID appears or timeout
        Dashboard->>ClickHouse: Query by account and transaction ID
        ClickHouse-->>Dashboard: Matching row or empty result
    end
    Dashboard-->>Investigator: Observed submission-to-query time
```

The time shown by the dashboard includes insertion, client overhead, and any query polling. It is one observed event, not a latency percentile.

The sorting key `(account_id, event_time, transaction_id)` supports account investigations. Monthly partitions keep part management simple for the rolling 28-day historical window. Phase 2 adds a second MergeTree table sorted by `(device_id, event_time, transaction_id)` and maintained by a materialized view. It costs an additional copy of transaction storage but prunes far more granules for shared-device lookups.

Phase 2 also adds an hourly account signal table using `SummingMergeTree`. The incremental view groups each inserted batch by account and UTC hour. Queries must sum the stored counters across parts because background merges are asynchronous. A precise rolling 24-hour result combines interior full hours from the signal table with raw rows from the two partial boundary hours. This avoids including minutes outside the window. For this synthetic workload, the view is a correctness and precomputation demonstration; account-key pruning makes the raw account query faster in the measured run.

The one-time Phase 2 migration requires writers to be stopped. It backfills both target tables before creating the views, checks that the source count did not change during backfill, and verifies target totals. If the migration is interrupted or other writers insert during it, stop and inspect the target tables before retrying; the script refuses a second backfill rather than silently double counting.

The historical generator yields bounded 20,000-row batches and fixed IDs. It refuses to load into a nonempty table, avoiding accidental duplicate historical inserts. The live stream uses synchronous inserts and counts successful acknowledgements. An ambiguous insert failure stops the process because replay could duplicate rows. Injection uses a unique ID and polls until the row is returned by an account query. Its measured latency includes insert acknowledgement, client and polling overhead, and query execution.

The current ClickHouse table does not enforce uniqueness, handle corrections, or guarantee exactly-once ingestion. Background merges may change part counts. A successful synchronous insert is normally queryable when acknowledged, but the injector measures actual observed visibility instead of assuming it.
