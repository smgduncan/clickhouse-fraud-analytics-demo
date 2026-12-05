# Decisions

## 2026-12-05 — Phase 1 scope

Implement a command line vertical slice before the dashboard and materialized views. This follows the explicit phase boundaries in the specification and lets correctness and performance be measured first.

## 2026-12-05 — One local MergeTree table

Use `MergeTree` sorted by account and event time, partitioned monthly. Account history is the initial critical query. A device access path and materialized views belong to Phase 2. Store amounts as integer cents to avoid floating point rounding.

## 2026-12-05 — Synchronous, bounded batches

Use `clickhouse-connect` synchronous inserts with 20,000-row historical batches and configurable live batches. A failed/ambiguous live insert stops rather than retrying blindly. This limits data parts and makes acknowledged throughput interpretable.

## 2026-12-05 — Isolated local deployment

Use cached ARM64 ClickHouse 26.10.6, Compose project `afg_fraud_demo`, dedicated volumes, and localhost port 18124. Existing ClickHouse and Elasticsearch services use other ports. Do not alter their configuration.

## 2026-12-05 — Phase 2 access paths and backfill

Use a duplicate device-sorted MergeTree table maintained by an incremental view. This gives a direct controlled comparison with the account-sorted source but adds storage and insert work. Use hourly `SummingMergeTree` counters for account signals. Backfill target tables while writers are stopped, then attach views to avoid omitted or doubled historical rows. Query partial boundary hours from raw data for exact rolling 24-hour results. The hourly view is slower than raw account SQL on the measured synthetic data; retain it to demonstrate incremental precomputation and its trade-off, not to claim a universal speedup.

## 2026-12-05 — Phase 3 dashboard and live metrics

Run Streamlit locally on port 18501 with localhost binding. Refresh one bounded dashboard fragment every five seconds and cache the historical count for 60 seconds. The generator writes its actual successful insert rate for each report interval to an ignored, atomically replaced local JSON file; the dashboard hides stopped or stale reports. Account and device investigations use parameterized ClickHouse queries. Server query-log lookup and `EXPLAIN` run only when an investigator requests them. Use integer cents for financial display, avoiding float formatting. Full dashboard containerization and offline packaging remain Phase 4 portability work.

## 2026-12-05 — Phase 4 self-contained local deployment

Package the app and all Python dependencies in an ARM64 image shared by the dashboard and optional generator service. Keep ClickHouse and the dashboard bound to localhost, with no public or LAN deployment. `--pull never` and `--no-build` on restart and restore make accidental dependency downloads visible as failures. Use a one-million-row light seed and ten-million-row full seed, plus adjustable Compose resource limits.

Use a stopped-volume archive for a consistent snapshot of this dedicated demo database. Export the matching `.env` privately, with checksums, because the restored database uses the same local password. Restore replaces only the named project data volume and then checks materialized totals. A Colima test showed `/private/tmp` was not shared into the VM, so snapshot scripts probe the destination mount before stopping services. The offline bundle is kept outside the public repository.
