"""Measure account queries and event freshness with ingestion running."""

import json
import random
import statistics
import threading
import time
from datetime import datetime, timezone

from generator.config import client
from generator.events import COLUMNS, DEMO_ACCOUNT, live_rows, suspicious_row


TABLE = "afg_fraud.transactions"
RATE = 1000
BATCH = 1000
DURATION = 15


def account_metrics(db):
    started = time.perf_counter()
    row = db.query(
        f"SELECT count(), sum(amount_cents) FROM {TABLE} "
        "WHERE account_id = {account_id:String} AND event_time >= now() - INTERVAL 24 HOUR",
        parameters={"account_id": DEMO_ACCOUNT},
    ).result_rows[0]
    return (time.perf_counter() - started) * 1000, row


def percentile(values, rank):
    ordered = sorted(values)
    index = (len(ordered) - 1) * rank
    lower = int(index)
    upper = min(lower + 1, len(ordered) - 1)
    return ordered[lower] + (ordered[upper] - ordered[lower]) * (index - lower)


def main():
    db = client()
    initial_rows = db.query(f"SELECT count() FROM {TABLE}").result_rows[0][0]
    _, before = account_metrics(db)
    metrics = {"acknowledged": 0, "error": None}
    ready = threading.Event()

    def producer():
        try:
            writer = client()
            rng = random.Random(456)
            started = time.perf_counter()
            next_batch = started + BATCH / RATE
            while time.perf_counter() - started < DURATION:
                delay = next_batch - time.perf_counter()
                if delay > 0:
                    time.sleep(min(delay, 0.1))
                    continue
                writer.insert(TABLE, live_rows(BATCH, rng, datetime.now(timezone.utc)), column_names=COLUMNS)
                metrics["acknowledged"] += BATCH
                ready.set()
                next_batch += BATCH / RATE
            metrics["elapsed_s"] = time.perf_counter() - started
        except Exception as exc:
            metrics["error"] = str(exc)
            ready.set()

    thread = threading.Thread(target=producer, daemon=True)
    thread.start()
    if not ready.wait(10) or metrics["error"]:
        raise RuntimeError(f"Live producer failed to start: {metrics['error']}")

    row = suspicious_row(datetime.now(timezone.utc))
    submitted = time.perf_counter()
    db.insert(TABLE, [row], column_names=COLUMNS)
    acknowledged = time.perf_counter()
    polls = 0
    while True:
        polls += 1
        found = db.query(
            f"SELECT count() FROM {TABLE} WHERE account_id = {{account_id:String}} "
            "AND transaction_id = {transaction_id:String}",
            parameters={"account_id": DEMO_ACCOUNT, "transaction_id": row[0]},
        ).result_rows[0][0]
        if found:
            visible = time.perf_counter()
            break
        if time.perf_counter() - submitted > 10:
            raise RuntimeError("Suspicious transaction did not become queryable within 10 seconds")
        time.sleep(0.05)

    latencies = []
    after = None
    for _ in range(30):
        latency, after = account_metrics(db)
        latencies.append(latency)
        time.sleep(0.1)
    thread.join(timeout=20)
    if thread.is_alive() or metrics["error"]:
        raise RuntimeError(f"Live producer did not finish cleanly: {metrics['error']}")
    final_rows = db.query(f"SELECT count() FROM {TABLE}").result_rows[0][0]
    assert after[0] == before[0] + 1, (before, after)
    assert after[1] == before[1] + 950000, (before, after)
    assert final_rows == initial_rows + metrics["acknowledged"] + 1
    result = {
        "dataset_rows_before": initial_rows,
        "dataset_rows_after": final_rows,
        "concurrent_ingestion": True,
        "requested_events_per_second": RATE,
        "acknowledged_events": metrics["acknowledged"],
        "achieved_events_per_second": round(metrics["acknowledged"] / metrics["elapsed_s"], 1),
        "duration_seconds": round(metrics["elapsed_s"], 3),
        "batch_size": BATCH,
        "failed_or_ambiguous_inserts": 0,
        "suspicious_transaction_id": row[0],
        "acknowledgement_ms": round((acknowledged - submitted) * 1000, 2),
        "event_to_query_visibility_ms": round((visible - submitted) * 1000, 2),
        "visibility_polls": polls,
        "poll_interval_ms": 50,
        "account_queries": len(latencies),
        "client_query_ms_p50": round(statistics.median(latencies), 2),
        "client_query_ms_p95": round(percentile(latencies, 0.95), 2),
        "client_query_ms_p99": round(percentile(latencies, 0.99), 2),
        "account_24h_before": {"count": before[0], "amount_cents": before[1]},
        "account_24h_after": {"count": after[0], "amount_cents": after[1]},
    }
    print(json.dumps(result))


if __name__ == "__main__":
    main()
