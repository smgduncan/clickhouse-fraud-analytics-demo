# Demonstration runbook

Run commands from the project directory. If `docker compose` reports no configuration file, enter the directory containing `docker-compose.yml` first.

## Before the audience arrives

1. Run `sh scripts/demo.sh start` and `docker compose ps`. Both `clickhouse` and `dashboard` should be healthy.
2. Run `sh scripts/demo.sh smoke`. Confirm the historical count is one million for a light dataset or ten million for a full dataset, and that source, device, and hourly totals match.
3. Check `http://127.0.0.1:18501` in the browser. The synthetic account `afg-alice` should show recent payments and linked account `afg-james` on a shared device. The searchable account picker lists accounts with transactions.
4. Use **Start live feed** in the console and wait for the measured rate. **Pause live feed** stops it. `docker compose --profile stream logs --tail 5 generator` shows acknowledgements or failures if needed.
   The **Inspect ClickHouse** links under these controls open the built-in ClickStack, SQL console, and system dashboards on this Mac.

### ClickStack sign-in

Open `http://127.0.0.1:18124/clickstack` on the machine running the containers. Use the existing ClickHouse username `afg` and the value of `CLICKHOUSE_PASSWORD` in this project's ignored local `.env` file. There is no separate ClickStack account to create.

Before presenting, open **ClickStack** and **System dashboards** from the dashboard and sign in once. Keep those tabs open and switch to them during the talk; opening a fresh tab from the dashboard may ask for credentials again. Their built-in pages do not accept a password from the page URL. **SQL console** and the alert link take the password from the private `.env` at runtime and pass it in a local URL parameter. ClickHouse removes that parameter from the address bar after loading the SQL console. These URLs can still appear briefly in browser history or local request logs, so use them only on this isolated demo laptop. The password value is not in the repository.
5. Check free disk and Docker VM memory. For repeatability, keep a prepared snapshot made with `sh scripts/backup-demo.sh /path/to/new-snapshot` before the audience arrives. Creating it briefly stops this project. Set `DEMO_BASELINE_SNAPSHOT` in the ignored local `.env` to the snapshot's absolute directory, then run `sh scripts/demo.sh start` again to enable **Restore saved baseline** in the console.

## Three-to-four-minute presentation

1. Explain that the fictional bank has effective batch analytics but needs recent payments visible alongside its large history.
2. Click **Start live feed**. Show the historical and total rows, then the measured live acknowledged rate after its first five-second report. The target rate is a setting; the displayed rate is measured.
3. Select `afg-alice` in **Investigate account**. Show recent payments and the 24-hour count and spending.
4. Click **Inject suspicious transaction** and read the unique ID and observed event-to-query visibility time. A synthetic rule alert appears for the AUD 9,500 event and opens a guided investigation path.
   **Open this payment in ClickHouse** opens the SQL console with a read-only, one-row query for that exact transaction. The console should run the query automatically; click **Run** if needed.
5. Follow the alert through account history and the shared device. Open **SQL query and execution statistics** and inspect the SQL, server stats and index plan. The alert includes a copyable prompt for a read-only investigation agent; no agent is launched by the demo.
6. State the measured outcome: fresh synthetic payments can be queried with historical data while ingestion continues. Use the actual number on screen; past benchmarks are in `BENCHMARKS.md` with their limitations.

## After the presentation

Click **Pause live feed** to stop the stream. To rerun from the saved snapshot, open **Restore saved baseline**, confirm that events added since the snapshot may be discarded, and click **Restore baseline now**. The dashboard briefly disconnects while this project's database is restored and verified; refresh if it does not reconnect automatically. `sh scripts/restore-demo.sh /path/to/snapshot --yes` remains the host-side fallback. Run `sh scripts/demo.sh stop` to stop this project without deleting its data.

If a live component fails, try `sh scripts/demo.sh start` and `sh scripts/demo.sh smoke`. Restore the verified snapshot if database data is damaged. The [fallback notes](../assets/DEMO_FALLBACK.md) and [recorded benchmarks](BENCHMARKS.md) support a transparent presentation without live statistics. See [portability and recovery](PORTABILITY.md) for the offline transfer procedure.

The recent payments table shows the current synthetic suspect event and routine payments. Older demo suspect injections are hidden from this view, including any stored in the prepared snapshot; they remain in ClickHouse and in aggregate counts. The current suspect row is marked and highlighted red.
