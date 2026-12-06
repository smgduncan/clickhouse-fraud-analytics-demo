# Portability and recovery

## Profiles and resources

Use the `light` seed for the 16 GB M1 Pro: 1 million historical rows, a 3 GB ClickHouse container limit, and a 1 GB app limit. Use `full` on the 32 GB M1 Max: 10 million historical rows, 5 GB ClickHouse, and 2 GB app. `sh scripts/demo.sh profile light` or `full` sets the container limits in `.env`. These are limits, not measured usage; the Docker VM also needs memory for its own processes and any other containers. The existing full dataset on the 32 GB Mac uses a roughly 19.5 GiB Docker VM. The smaller Mac has not yet been available for testing.

The two images are ARM64. The Python base image is pinned by digest; the tested ClickHouse image is the exact `26.10.6` tag (observed digest `sha256:9c55d8d8a77e03e1fd399d59e4d0a1c7a5e42df70098ff1c5d8bd18eb1a5d106`). Both HTTP ports bind to `127.0.0.1` by default. No LAN or public access is configured. The database volume and Compose project are named `afg_fraud_demo`; other projects are not touched by these scripts.

On the 32 GB Mac with 11,152,011 rows, the ClickHouse data volume measured 652 MB on disk and compressed to a 546 MB snapshot. The two images exported to 454 MB; the whole bundle was about 1.0 GB. At one idle sample, ClickHouse used 389 MiB and the dashboard 131 MiB. These are observed values, not peak memory or M1 Pro capacity tests; retain the configured limits and additional disk headroom for ingestion, merges, and archive creation.

A separate temporary light project on this Mac loaded one million historical rows in 9.671 seconds and backfilled the two materialized targets in 1.779 seconds. Its smoke and five boundary checks passed before its containers and volumes were removed. The existing full dataset also passed the same checks under 3 GB/1 GB limits. These runs establish the configuration path, but do not substitute for an M1 Pro test with its other services running.

## Fresh online setup

1. Copy or clone this directory to the target Mac. Install Docker Desktop or another working Docker Compose daemon for Apple Silicon. Python 3 is required only to generate the first local password.
2. Run `sh scripts/setup.sh`. It builds the ARM64 app image, starts the database and dashboard, and creates the schema.
3. On the smaller Mac run `sh scripts/demo.sh profile light` to set the 3 GB/1 GB limits. On the larger Mac the default `full` limits apply. You can switch profiles later with `sh scripts/demo.sh profile full` or `light`; Compose restarts only the affected project services.
4. On an empty database only, run `sh scripts/demo.sh seed light` or `sh scripts/demo.sh seed full`. These commands are intentionally not idempotent.
5. Run `sh scripts/demo.sh smoke`, then open `http://127.0.0.1:18501`.

`sh scripts/demo.sh stream` runs the live generator in its own container. `pause` stops it. `stop` stops this Compose project, and `start` restarts it using local images. `benchmark` adds data and is for measured test runs only.

`setup.sh` and `demo.sh start` also launch a local host control worker for the dashboard's **Start live feed** and **Pause live feed** buttons. The worker accepts only fixed actions through the ignored `.runtime` directory; the dashboard has no Docker socket. To enable **Restore saved baseline**, set `DEMO_BASELINE_SNAPSHOT` in the ignored local `.env` to an absolute path to a checksum-verified snapshot, then run `sh scripts/demo.sh start`. The button requires a second in-page confirmation, stops this demo briefly, and discards events added since that snapshot. When using `docker compose up` directly, these buttons remain unavailable until `demo.sh start` launches the worker.
The optional host control worker needs Python 3 on that Mac to detach from the setup command. If Python 3 is unavailable after an offline import, the core containers and command-line controls still work, but the dashboard control buttons remain offline.

## Prepared offline move

While online on the source Mac, run `sh scripts/prepare-offline.sh /path/outside/project/afg-bundle`. It stops the stream, dashboard, and database for a consistent filesystem snapshot; creates `data.tar.gz`, `images.tar`, `source.tar.gz`, `.env`, and `SHA256SUMS`; then restarts the database and dashboard. Make enough free disk space for a second copy of the dataset and both images. Keep the bundle private because `.env` contains the database password.

Copy the bundle directory to the target Mac by local storage. There is no need for home Wi-Fi. Place it under a folder shared with Docker, such as your home directory; the scripts check this before stopping services. Extract `source.tar.gz` into a new empty directory, enter it, and run `sh scripts/import-offline.sh /path/to/afg-bundle`. This verifies checksums, loads both images and restores the data without building or downloading. The restore replaces only this project's data volume and runs the database smoke checks. The target needs Docker Compose and enough local disk and memory; no Python installation is needed for import.

To check offline operation, disable network access on the target, run `sh scripts/demo.sh start`, `sh scripts/demo.sh smoke`, `sh scripts/demo.sh stream`, and use the dashboard. The image bundle supplies Python dependencies, ClickHouse, and Streamlit. This machine's tests cover local image reuse and restore; a physical network-disconnected test and M1 Pro test remain pending until that hardware is available.

## Reset and recovery

For a repeatable demonstration, first run `sh scripts/backup-demo.sh /path/to/new-snapshot` at the desired baseline. The snapshot contains the database volume and matching `.env`; it includes all prior synthetic rows. After live ingestion or injections, run `sh scripts/restore-demo.sh /path/to/new-snapshot --yes`. The command checks hashes before changing data, stops this Compose project, replaces only `afg_fraud_demo_clickhouse_data`, restarts it, and checks source versus materialized view totals. The `--yes` flag acknowledges that rows added since the snapshot will be discarded. The log volume is retained.

If the dashboard is unavailable, inspect `docker compose ps` and `docker compose logs --tail 100 dashboard clickhouse`. Run `sh scripts/demo.sh start` to restart from local images. If database data is damaged, use a verified snapshot as above. If a restore fails after volume removal, fix disk space or Docker availability and rerun the same restore; do not seed into a partly restored database. Keep the recorded results in `BENCHMARKS.md` and the fallback presentation notes in `assets/DEMO_FALLBACK.md` for a demo with no live database.

Do not use `docker compose down -v` for routine stopping. It removes this project's dataset volumes. The scripts never issue global Docker cleanup commands.
