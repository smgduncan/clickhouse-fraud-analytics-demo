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

## 2026-12-06 — Browser controls for the local demo

Keep Docker control on the Mac rather than mounting the Docker socket into the Streamlit container. A narrow host-side worker watches the existing ignored `.runtime` bind mount for three fixed actions: start, pause, and restore. The dashboard only writes one validated action request at a time. Start and pause operate the dedicated generator service; restore invokes the existing checksum-verified snapshot script for this Compose project. An explicit in-page confirmation precedes restore because it discards events added after the snapshot. The worker runs only when the host setup/start script launches it; the dashboard shows controls as unavailable otherwise.

The alert is an explicit synthetic rule for the injected high-value payment on the shared demo device. It appears only after ClickHouse returns a matching fresh row. The dashboard offers a guided review and a copyable read-only agent prompt; it does not call an agent or make a fraud decision.

The recent account payments view hides older synthetic suspect injections so a restored presentation begins with a clean table. It shows only the current fresh suspect event, marked and highlighted red. Stored rows remain queryable and account totals still include them; the dashboard states that distinction.

Keep the prepared snapshot's ClickHouse account keys intact. The presenter UI maps the featured keys to fictional `afg-alice` and `afg-james` names and numbered keys to five-digit `afg-xxxxx` labels. The searchable picker draws only from accounts represented in the hourly table. The agent prompt includes the stored key so its read-only SQL can resolve the same account.
