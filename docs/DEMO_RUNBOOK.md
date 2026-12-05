# Demonstration runbook

Run commands from the project directory. If `docker compose` reports no configuration file, enter the directory containing `docker-compose.yml` first.

## Before the audience arrives

1. Run `sh scripts/demo.sh start` and `docker compose ps`. Both `clickhouse` and `dashboard` should be healthy.
2. Run `sh scripts/demo.sh smoke`. Confirm the historical count is one million for a light dataset or ten million for a full dataset, and that source, device, and hourly totals match.
3. Check `http://127.0.0.1:18501` in the browser. The synthetic account `AFG-DEMO-001` should show recent payments and linked account `AFG-LINK-002` on a shared device.
4. Run `sh scripts/demo.sh stream` and wait for the measured live rate. `docker compose --profile stream logs --tail 5 generator` shows acknowledgements or failures.
5. Check free disk and Docker VM memory. For repeatability, keep a prepared snapshot made with `sh scripts/backup-demo.sh /path/to/new-snapshot` before the audience arrives. Creating it briefly stops this project.

## Three-to-four-minute presentation

1. Explain that the fictional bank has effective batch analytics but needs recent payments visible alongside its large history.
2. Show the historical and total rows, then the measured live acknowledged rate. The target rate is a setting; the displayed rate is measured.
3. Investigate `AFG-DEMO-001`. Show recent payments and the 24-hour count and spending.
4. Click **Inject suspicious transaction** and read the unique ID and observed event-to-query visibility time. Show the AUD 9,500 event in the account history and live feed.
5. Show the shared device and linked account. Open **SQL query and execution statistics** and inspect the SQL, server stats and index plan.
6. State the measured outcome: fresh synthetic payments can be queried with historical data while ingestion continues. Use the actual number on screen; past benchmarks are in `BENCHMARKS.md` with their limitations.

## After the presentation

Run `sh scripts/demo.sh pause` to stop the stream. If the same baseline is needed again, run `sh scripts/restore-demo.sh /path/to/snapshot --yes`; it discards events added since that snapshot and verifies the restored tables. Run `sh scripts/demo.sh stop` to stop this project without deleting its data.

If a live component fails, try `sh scripts/demo.sh start` and `sh scripts/demo.sh smoke`. Restore the verified snapshot if database data is damaged. The [fallback notes](../assets/DEMO_FALLBACK.md) and [recorded benchmarks](BENCHMARKS.md) support a transparent presentation without live statistics. See [portability and recovery](PORTABILITY.md) for the offline transfer procedure.
