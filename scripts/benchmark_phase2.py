"""Compare raw, hourly, and device-sorted queries during live ingestion."""

import argparse
import json
import random
import statistics
import threading
import time
import uuid
from datetime import datetime, timezone

from generator.config import client
from generator.events import COLUMNS, DEMO_ACCOUNT, SHARED_DEVICE, live_rows, suspicious_row


RAW_ACCOUNT = "SELECT count(), sum(amount_cents) FROM afg_fraud.transactions WHERE account_id = {account_id:String} AND event_time >= fromUnixTimestamp64Milli({since_ms:Int64}) AND event_time < fromUnixTimestamp64Milli({until_ms:Int64})"
HYBRID_ACCOUNT = """
SELECT sum(n), sum(c) FROM
(
    SELECT sum(transaction_count) AS n, sum(amount_cents) AS c
    FROM afg_fraud.account_hourly
    WHERE account_id = {account_id:String}
      AND bucket_start > toStartOfHour(fromUnixTimestamp64Milli({since_ms:Int64}))
      AND bucket_start < toStartOfHour(fromUnixTimestamp64Milli({until_ms:Int64}))
    UNION ALL
    SELECT count() AS n, sum(toUInt64(amount_cents)) AS c
    FROM afg_fraud.transactions
    WHERE account_id = {account_id:String}
      AND event_time >= fromUnixTimestamp64Milli({since_ms:Int64})
      AND event_time < toStartOfHour(fromUnixTimestamp64Milli({since_ms:Int64})) + INTERVAL 1 HOUR
    UNION ALL
    SELECT count() AS n, sum(toUInt64(amount_cents)) AS c
    FROM afg_fraud.transactions
    WHERE account_id = {account_id:String}
      AND event_time >= toStartOfHour(fromUnixTimestamp64Milli({until_ms:Int64}))
      AND event_time < fromUnixTimestamp64Milli({until_ms:Int64})
)
"""
RAW_DEVICE = "SELECT count(), sum(amount_cents) FROM afg_fraud.transactions WHERE device_id = {device_id:String} AND event_time >= fromUnixTimestamp64Milli({since_ms:Int64}) AND event_time < fromUnixTimestamp64Milli({until_ms:Int64})"
SORTED_DEVICE = RAW_DEVICE.replace("afg_fraud.transactions", "afg_fraud.transactions_by_device")


def percentile(values, rank):
    values = sorted(values)
    pos = (len(values) - 1) * rank
    low = int(pos)
    high = min(low + 1, len(values) - 1)
    return round(values[low] + (values[high] - values[low]) * (pos - low), 2)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--rate", type=int, default=2000)
    parser.add_argument("--batch-size", type=int, default=1000)
    parser.add_argument("--duration", type=int, default=20)
    parser.add_argument("--samples", type=int, default=20)
    args = parser.parse_args()
    if min(args.rate, args.batch_size, args.duration, args.samples) <= 0:
        parser.error("rate, batch-size, duration, and samples must be positive")
    db = client()
    initial = db.query("SELECT count() FROM afg_fraud.transactions").result_rows[0][0]
    ready = threading.Event()
    metrics = {"acknowledged": 0, "error": None}

    def producer():
        try:
            writer = client()
            rng = random.Random(789)
            start = time.perf_counter()
            interval = args.batch_size / args.rate
            next_batch = start + interval
            while time.perf_counter() - start < args.duration:
                if time.perf_counter() < next_batch:
                    time.sleep(0.02)
                    continue
                writer.insert("afg_fraud.transactions", live_rows(args.batch_size, rng, datetime.now(timezone.utc)), column_names=COLUMNS)
                metrics["acknowledged"] += args.batch_size
                ready.set()
                next_batch += interval
            metrics["seconds"] = time.perf_counter() - start
        except Exception as exc:
            metrics["error"] = str(exc)
            ready.set()

    thread = threading.Thread(target=producer, daemon=True)
    thread.start()
    if not ready.wait(10) or metrics["error"]:
        raise RuntimeError(f"Producer did not start: {metrics['error']}")

    injected = suspicious_row(datetime.now(timezone.utc))
    submitted = time.perf_counter()
    db.insert("afg_fraud.transactions", [injected], column_names=COLUMNS)
    acknowledged = time.perf_counter()
    polls = 0
    while True:
        polls += 1
        n = db.query("SELECT count() FROM afg_fraud.transactions WHERE account_id = {account_id:String} AND transaction_id = {transaction_id:String}", parameters={"account_id": DEMO_ACCOUNT, "transaction_id": injected[0]}).result_rows[0][0]
        if n:
            visible = time.perf_counter()
            break
        if time.perf_counter() - submitted > 10:
            raise RuntimeError("Injected payment not queryable within ten seconds")
        time.sleep(0.05)

    until_ms = int(time.time() * 1000)
    params = {"account_id": DEMO_ACCOUNT, "device_id": SHARED_DEVICE, "until_ms": until_ms, "since_ms": until_ms - 86400000}
    workload = {"raw_account": RAW_ACCOUNT, "hybrid_account": HYBRID_ACCOUNT, "raw_device": RAW_DEVICE, "sorted_device": SORTED_DEVICE}
    results = {}
    run_prefix = "phase2-" + str(uuid.uuid4())
    for name, sql in workload.items():
        latencies = []
        rows = []
        for sample in range(args.samples):
            query_id = f"{run_prefix}-{name}-{sample}"
            start = time.perf_counter()
            row = db.query(sql, parameters=params, settings={"query_id": query_id}).result_rows[0]
            latencies.append((time.perf_counter() - start) * 1000)
            rows.append(row)
        if any(row != rows[0] for row in rows):
            raise AssertionError(f"{name} changed during query sample")
        results[name] = {"result": list(rows[0]), "samples": len(latencies), "client_ms_p50": percentile(latencies, 0.5), "client_ms_p95": percentile(latencies, 0.95), "client_ms_p99": percentile(latencies, 0.99)}
    if results["raw_account"]["result"] != results["hybrid_account"]["result"]:
        raise AssertionError("Raw and hybrid account totals disagree")
    if results["raw_device"]["result"] != results["sorted_device"]["result"]:
        raise AssertionError("Raw and device-sorted totals disagree")
    thread.join(timeout=30)
    if thread.is_alive() or metrics["error"]:
        raise RuntimeError(f"Producer did not finish: {metrics['error']}")
    final = db.query("SELECT count() FROM afg_fraud.transactions").result_rows[0][0]
    device_total = db.query("SELECT count() FROM afg_fraud.transactions_by_device").result_rows[0][0]
    hourly_total = db.query("SELECT sum(transaction_count) FROM afg_fraud.account_hourly").result_rows[0][0]
    if final != initial + metrics["acknowledged"] + 1 or device_total != final or hourly_total != final:
        raise AssertionError(f"Incremental row mismatch: initial={initial}, final={final}, device={device_total}, hourly={hourly_total}")

    db.command("SYSTEM FLUSH LOGS")
    for name in workload:
        values = db.query("SELECT count(), round(avg(query_duration_ms), 2), round(avg(read_rows), 2), round(avg(read_bytes), 2), max(memory_usage) FROM system.query_log WHERE type = 'QueryFinish' AND query_id LIKE {pattern:String}", parameters={"pattern": run_prefix + "-" + name + "-%"}).result_rows[0]
        results[name]["server_log"] = {"samples": values[0], "avg_duration_ms": values[1], "avg_rows_read": values[2], "avg_bytes_read": values[3], "max_memory_bytes": values[4]}
    explains = {}
    for name, sql in workload.items():
        explains[name] = "\n".join(row[0] for row in db.query("EXPLAIN indexes = 1 " + sql, parameters=params).result_rows)
    print(json.dumps({"initial_rows": initial, "final_rows": final, "requested_events_per_second": args.rate, "acknowledged_events": metrics["acknowledged"], "achieved_events_per_second": round(metrics["acknowledged"] / metrics["seconds"], 1), "duration_seconds": round(metrics["seconds"], 3), "batch_size": args.batch_size, "failed_or_ambiguous_inserts": 0, "freshness_ms": round((visible - submitted) * 1000, 2), "acknowledgement_ms": round((acknowledged - submitted) * 1000, 2), "visibility_polls": polls, "poll_interval_ms": 50, "results": results, "explains": explains}))


if __name__ == "__main__":
    main()
