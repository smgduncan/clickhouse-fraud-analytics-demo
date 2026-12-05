# Benchmark and verification record

## Method

Historical load throughput is the count of rows whose synchronous batch insert call returned successfully divided by monotonic elapsed seconds. Live throughput is acknowledged rows divided by monotonic elapsed seconds; reports are emitted every five seconds. This does not by itself prove row uniqueness. Freshness is the monotonic interval from submission of a unique suspicious row until a query first returns that ID, polling every 50 ms by default. Client query latency surrounds the full `clickhouse-connect` query call. Hardware, versions, row count, batch size, sample count, concurrent ingestion, and errors must accompany every recorded result.

## Measured results — 2026-12-05

Environment: ARM64 Mac, macOS 27.0.1, 32 GB RAM; Colima Docker VM with 8 CPUs and about 19.5 GiB RAM. ClickHouse `26.10.6.18` ARM64, container capped at 4 CPUs and 5 GiB RAM. Schema: monthly partitions and `ORDER BY (account_id, event_time, transaction_id)`. The 16 GB M1 Pro has not yet been tested.

| Check | Actual result | Workload and limits |
| --- | ---: | --- |
| Historical load | 1,000,000 rows in 9.528 s; 104,952.4 acknowledged rows/s | Seed 42, 20,000-row batches, one run, no simultaneous live stream |
| Live stream, standalone | 20,000 acknowledged rows in 20.005 s; 999.8 rows/s | Requested 1,000/s, 1,000-row batches, zero reported failures, one 20 s run |
| Live stream, concurrent queries, final code | 14,000 acknowledged rows in 15.005 s; 933.0 rows/s | Requested 1,000/s, 1,000-row batches, zero reported failures, one 15 s run. First batch scheduled at one second. |
| Suspicious event visibility during concurrent stream, final code | 87.28 ms from submission to first successful query | One event, one poll, 50 ms poll interval; insert acknowledgement 71.62 ms |
| Account query latency during stream, final code | p50 11.91 ms; p95 30.38 ms; p99 38.71 ms | 30 client-observed count/sum queries, spaced 100 ms; one workload/run, warm caches possible |
| Correctness during final stream | 24 h account count 36 → 37; total 2,193,178 → 3,143,178 cents | Exact increment of one AUD 9,500 suspicious payment; no normal live event uses this account |
| Persistence | 1,036,002 rows after stop and restart | Exactly 1,000,000 historical, 36,000 live, two injected at that point; read-only smoke check passed |
| Final table state | 1,050,003 rows; 29,810,269 bytes on disk; 4 active parts | `system.parts` after final stream; 29,706,128 compressed data bytes / 134,682,169 uncompressed |
| Final container sample | 309.2 MiB / 5 GiB, 12.85% CPU | One `docker stats --no-stream` sample after the benchmark; not peak resource use |

An earlier concurrent run, before the batch scheduler correction, acknowledged 16,000 rows in 15.040 seconds (1,063.8/s), measured 87.01 ms freshness, and had query p50/p95/p99 of 13.79/26.79/229.09 ms. The first batch was sent immediately, inflating the rate in that short window. The corrected run above is the result for the final code.

These Phase 1 results are local observations, not production guarantees. The 15-second run is too short to establish sustained 10,000/s throughput. The freshness figure includes the client, insert, polling, and query, and is a single event rather than a percentile. Phase 1 query latency figures are client observed; Phase 2 server statistics follow below.

## Phase 2 — ten million historical rows

Same ARM64 macOS 27.0.1 host and ClickHouse `26.10.6.18` configuration as above. The historical extension added 9,000,000 rows in 91.337 s (98,535.8 acknowledged rows/s) with seed 84, a 2026-12-05T11:50:03.961335+00:00 anchor, and 20,000-row batches. This followed a one-time 9.037 s backfill from 1,153,004 existing rows into the hourly account signal and device-sorted tables. The final historical count is exactly 10,000,000; additional live and injected events bring the final raw table to 10,822,009 rows.

The workload uses a 24-hour window for `AFG-DEMO-001` and `DEV-SHARED-001`. It compares raw account aggregation with a hybrid query that reads complete hours from `account_hourly` and partial boundary hours from raw transactions, plus device lookups on the account-sorted source and the device-sorted copy. Each trial runs 20 queries per workload while a separate Python thread inserts synthetic batches. Client latency uses a monotonic clock; server averages come from `system.query_log` using unique query IDs. Cache conditions were not controlled, and there was one query client plus one ingestion client.

| Trial | Requested / achieved | Batch, duration, acknowledged | One-event visibility | Failures |
| --- | ---: | --- | ---: | ---: |
| 2,000/s | 2,000 / 1,948.1 events/s | 1,000 rows, 20.019 s, 39,000 | 97.86 ms | 0 reported |
| 10,000/s A | 10,000 / 9,831.5 events/s | 5,000 rows, 30.006 s, 295,000 | 97.38 ms | 0 reported |
| 10,000/s B | 10,000 / 9,829.6 events/s | 5,000 rows, 30.011 s, 295,000 | 121.71 ms | 0 reported |

Client-observed milliseconds for trials A and B (p50 / p95 / p99, 20 samples in each trial):

| Query | A | B | Mean server duration A / B | Mean rows read A / B |
| --- | --- | --- | ---: | ---: |
| Raw account | 6.51 / 10.18 / 12.19 | 6.84 / 9.37 / 9.45 | 4.05 / 3.35 ms | 5,432 / 3,616 |
| Hourly hybrid account | 9.13 / 11.62 / 11.66 | 9.85 / 14.14 / 30.18 | 7.05 / 9.10 ms | 17,902 / 18,371 |
| Raw device | 5.32 / 11.03 / 14.41 | 5.66 / 8.21 / 13.95 | 3.75 / 3.95 ms | 97,231 / 110,298 |
| Device-sorted | 5.82 / 8.35 / 8.68 | 6.49 / 8.35 / 9.03 | 3.80 / 3.90 ms | 3,728 / 2,174 |

All four query results agreed with their corresponding raw or sorted counterpart in both trials. After trial B, `scripts.verify_phase2` confirmed raw and hybrid account totals at five 24-hour window boundary positions and exact row representation in both target tables. `EXPLAIN indexes = 1` during the 2,000/s trial showed 246 selected granules for a raw device query versus 4 for the device-sorted table, and 4 for the raw account query. These values change with background merges and query time windows.

The device sort key reduced rows read by about 26× and 51× in trials A and B, with modest latency differences at this local scale. The hourly account query was slower than raw account SQL because the source sorting key already prunes well and the hybrid query reads two raw boundary slices; the synthetic account/hour distribution also yields many signal rows. This is a measured trade-off, not a claim that materialization always improves latency.

Final active-part storage from `system.parts`: raw transactions 272,673,250 bytes on disk (272,245,560 compressed data bytes versus 1,396,080,618 uncompressed, about 5.1× data compression), device-sorted copy 246,548,089 bytes, hourly signals 50,993,853 bytes. Active parts were 14, 18, and 11 respectively. A single post-benchmark `docker stats` sample showed 750.3 MiB of the 5 GiB container limit and 87.61% CPU; it is not peak usage. These short local trials do not establish production capacity or sustained 10,000/s throughput. The p99 values are particularly unstable with only 20 samples. No Snowflake comparison was performed.

## Phase 3 — console flow check

On the same 32 GB ARM64 Mac and ten-million-historical-row dataset, a real browser session loaded the Streamlit console at `http://127.0.0.1:18501`. Clicking **Inject suspicious transaction** inserted a unique synthetic AUD 9,500 payment and measured 29.25 ms from submission until an account query returned it (one event, not a percentile). A separate 20.005-second generator run requested 1,000/s and acknowledged 19,000 rows, yielding 949.8/s for the whole interval with zero reported failures. The console displayed a 990/s acknowledged rate for one five-second report interval, then showed **Paused** after the run. Browser inspection confirmed account metrics, recent history, linked accounts, live feed, hourly chart, server query statistics, and index plan. These are functional checks and short observations, not a new sustained throughput benchmark.

## Phase 4 — portability verification

On the same 32 GB Mac, an isolated light-profile Compose project seeded 1,000,000 historical rows in 9.671 seconds (103,399.1 acknowledged rows/s) with seed 42 and 20,000-row batches. Phase 2 target backfill took 1.779 seconds. Source, device-sorted, and hourly signal totals each represented exactly 1,000,000 rows, and five rolling 24-hour boundary comparisons passed. The temporary project and its volumes were then removed.

A stopped-volume snapshot of the full demo restored 11,152,011 rows after one additional synthetic payment had been inserted; the extra payment was absent after reset, and source and materialized totals agreed. The archive was 546 MB, the two ARM64 images exported to 454 MB, and the complete private bundle was about 1.0 GB. One idle sample showed ClickHouse using 389 MiB and the dashboard 131 MiB. These are portability checks and an idle resource sample, not a new ingestion capacity result. The 16 GB M1 Pro and physically disconnected network run remain untested.
