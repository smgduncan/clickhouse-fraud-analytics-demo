# ClickHouse fraud analytics demo

**Fresh data in. Fast answers out.** This local, synthetic demonstration shows an investigator querying new payments alongside millions of historical payments while ingestion continues. Aussie Financial Group (AFG) is a fictional bank; no real financial data is included.

![AFG investigation console showing ten million historical transactions and a synthetic account investigation](assets/dashboard.png)

## What the demo shows

- A ClickHouse `MergeTree` table sorted for account history, with ten million seeded synthetic historical transactions in the full profile.
- A second device-sorted table and hourly account signals maintained by materialized views.
- A Streamlit investigation console with recent payments, shared-device leads, live throughput, SQL, and execution statistics.
- A button that inserts a unique synthetic AUD 9,500 payment and measures when a query first returns it.
- A synthetic rule alert that guides an account and device investigation and offers a copyable read-only agent prompt.

The dashboard supports investigation; it does not approve payments or declare fraud. [The architecture](docs/ARCHITECTURE.md) explains the data paths and trade-offs.

## Run it locally

You need an Apple Silicon Mac, a working Docker Compose installation, and Python 3 on the host for first-time password generation and the optional dashboard control buttons. The application itself and its dependencies run in ARM64 containers. Both services bind to `127.0.0.1` by default.

From the directory containing `docker-compose.yml`:

```sh
sh scripts/setup.sh
# On a 16 GB Mac, use the smaller resource limits:
# sh scripts/demo.sh profile light

# Choose one seed for a new, empty database:
sh scripts/demo.sh seed light   # 1 million historical rows
# sh scripts/demo.sh seed full   # 10 million historical rows

sh scripts/demo.sh smoke
sh scripts/demo.sh stream
```

Open [the local dashboard](http://127.0.0.1:18501), select `afg-alice` in the searchable account picker, and click **Inject suspicious transaction** beside the Start, Pause, and Restore controls. `afg-james` is the linked synthetic account. Run `sh scripts/demo.sh pause` to stop ingestion and `sh scripts/demo.sh stop` to stop this Compose project. `sh scripts/demo.sh start` restarts it using local images without rebuilding. The seed commands refuse a nonempty table; do not run both.

The console has **Start live feed** and **Pause live feed** controls. For a repeatable demo, save a snapshot and set `DEMO_BASELINE_SNAPSHOT` in your ignored local `.env` to its absolute directory. Run `sh scripts/demo.sh start` to enable **Restore saved baseline**; that action discards events added since the snapshot and restarts only this demo project.

The console also links to the ClickHouse built-in ClickStack, SQL console, and system dashboards. A synthetic alert has a link to the exact payment in the SQL console, using a bounded read-only query. These tools are served by the existing local ClickHouse container.

For a presentation without typing commands on stage, see [presenter control with Dot](docs/DOT_DEMO_CONTROL.md). The optional controller prepares the local demo, starts or pauses the live feed, and checks status.

The light profile limits ClickHouse to 3 GB and the app to 1 GB. The full profile uses 5 GB and 2 GB. Leave room for Docker and other services. The full profile is tested on a 32 GB Mac. The 16 GB M1 Pro and a physically disconnected run remain to be tested.

## Measured results

These are local observations on the 32 GB Apple Silicon Mac, with ClickHouse 26.10.6 and ten million historical rows. They are not production capacity claims.

| Check | Observed result | Scope |
| --- | ---: | --- |
| Continuous ingestion, two trials | 9,831.5 and 9,829.6 acknowledged events/s | 10,000/s target, 5,000-row batches, 30 seconds each |
| Payment visibility | 97.38 and 121.71 ms | One injected event per trial, submission until first successful query |
| Raw account query p95 | 10.18 and 9.37 ms | 20 client samples per trial during ingestion |
| Dashboard injection | 29.25 ms | One browser-driven event in a separate Phase 3 run |

The device-sorted table read far fewer rows than the source table, but latency gains were modest in this local workload. The hourly hybrid query was slower than raw account SQL. Cache conditions were not controlled, the trials were short, and single-event visibility is not a percentile. [Methods and complete results](docs/BENCHMARKS.md) include the unsuccessful comparisons and resource readings. No Snowflake comparison was performed.

## Portability and recovery

`sh scripts/prepare-offline.sh /path/outside/project/afg-bundle` saves both ARM64 images, a consistent ClickHouse snapshot, source, matching local `.env`, and checksums. Keep the bundle private because it contains the generated database password. On another Mac, extract its `source.tar.gz` into an empty project directory and run `sh scripts/import-offline.sh /path/to/afg-bundle` from there. Import and subsequent starts use local images without downloads.

For a repeatable baseline, use `sh scripts/backup-demo.sh /path/to/new-snapshot`, then `sh scripts/restore-demo.sh /path/to/new-snapshot --yes` when you want to discard later synthetic events. Restore affects only this demo's named data volume. The [portability guide](docs/PORTABILITY.md) covers the complete transfer and recovery procedure.

## Checks and documentation

```sh
sh scripts/demo.sh smoke
docker compose exec -T dashboard python -m unittest discover -s tests -v
```

The lightweight CI job runs the unit tests and syntax checks; database smoke tests run against the local Compose services. See the [three-to-four-minute runbook](docs/DEMO_RUNBOOK.md), [recording guide](docs/RECORDING.md), [engineering decisions](docs/DECISIONS.md), and [source acknowledgements](docs/ATTRIBUTION.md).

The generator uses synchronous batches and stops after an ambiguous insert failure. The tables do not enforce unique transaction IDs or exactly-once ingestion. All events are generated by this project. Original project code and documentation are available under the [MIT licence](LICENSE).
