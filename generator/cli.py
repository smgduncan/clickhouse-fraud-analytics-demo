"""Phase 1 command line workflow: schema, seed, stream, inject, investigate."""

import argparse
import json
import random
import time
from datetime import datetime, timezone
from pathlib import Path

from generator.config import ROOT, client
from generator.events import COLUMNS, DEMO_ACCOUNT, historical_rows, live_rows, suspicious_row


TABLE = "afg_fraud.transactions"
TELEMETRY = ROOT / ".runtime/ingestion.json"


def now_utc():
    return datetime.now(timezone.utc)


def initialize(db):
    for statement in (ROOT / "clickhouse/schema.sql").read_text().split(";"):
        if statement.strip():
            db.command(statement)
    print("Schema ready")


def seed(db, args):
    existing = db.query(f"SELECT count() FROM {TABLE}").result_rows[0][0]
    if existing:
        raise RuntimeError(f"Table has {existing} rows. Seed requires an empty table to avoid duplicates.")
    anchor = datetime.fromisoformat(args.anchor) if args.anchor else now_utc()
    anchor = anchor.replace(tzinfo=timezone.utc) if anchor.tzinfo is None else anchor.astimezone(timezone.utc)
    started = time.perf_counter()
    loaded = 0
    for batch in historical_rows(args.rows, args.seed, anchor, args.batch_size):
        db.insert(TABLE, batch, column_names=COLUMNS)
        loaded += len(batch)
        if loaded % 100000 == 0 or loaded == args.rows:
            print(f"loaded={loaded} elapsed_s={time.perf_counter() - started:.2f}", flush=True)
    seconds = time.perf_counter() - started
    result = {"rows": loaded, "seconds": round(seconds, 3), "acknowledged_rows_per_second": round(loaded / seconds, 1), "anchor_utc": anchor.isoformat(), "seed": args.seed, "batch_size": args.batch_size}
    print(json.dumps(result))


def stream(db, args):
    rng = random.Random(args.seed)
    started = time.perf_counter()
    next_batch = started + args.batch_size / args.rate
    next_report = started + 5
    acknowledged = 0
    failed = 0
    previous_count = 0
    previous_time = started

    def report(running):
        nonlocal previous_count, previous_time
        current = time.perf_counter()
        elapsed = current - started
        interval = max(current - previous_time, 0.001)
        status = {"reported_at_utc": now_utc().isoformat(), "running": running,
                  "requested_events_per_second": args.rate, "acknowledged_events": acknowledged,
                  "failed_or_ambiguous": failed, "elapsed_seconds": round(elapsed, 3),
                  "achieved_events_per_second": round(acknowledged / max(elapsed, 0.001), 1),
                  "interval_events_per_second": round((acknowledged - previous_count) / interval, 1),
                  "interval_seconds": round(interval, 3), "batch_size": args.batch_size}
        TELEMETRY.parent.mkdir(exist_ok=True)
        temporary = Path(str(TELEMETRY) + ".tmp")
        temporary.write_text(json.dumps(status))
        temporary.replace(TELEMETRY)
        previous_count, previous_time = acknowledged, current
        print(json.dumps(status), flush=True)

    try:
        while args.duration == 0 or time.perf_counter() - started < args.duration:
            current = time.perf_counter()
            if current < next_batch:
                time.sleep(min(next_batch - current, 0.1))
                continue
            rows = live_rows(args.batch_size, rng, now_utc())
            try:
                db.insert(TABLE, rows, column_names=COLUMNS)
            except Exception:
                failed += len(rows)
                raise RuntimeError("Insert outcome may be ambiguous; stopping to avoid silent duplicates")
            acknowledged += len(rows)
            next_batch += args.batch_size / args.rate
            if time.perf_counter() >= next_report:
                report(True)
                next_report += 5
    except KeyboardInterrupt:
        pass
    finally:
        report(False)


def inject(db, args):
    row = suspicious_row(now_utc())
    transaction_id = row[0]
    submitted = time.perf_counter()
    db.insert(TABLE, [row], column_names=COLUMNS)
    acknowledged = time.perf_counter()
    deadline = submitted + args.timeout
    polls = 0
    while time.perf_counter() < deadline:
        polls += 1
        query_start = time.perf_counter()
        found = db.query(f"SELECT transaction_id FROM {TABLE} WHERE account_id = {{account_id:String}} AND transaction_id = {{transaction_id:String}} LIMIT 1", parameters={"account_id": DEMO_ACCOUNT, "transaction_id": transaction_id}).result_rows
        query_ms = (time.perf_counter() - query_start) * 1000
        if found:
            result = {"transaction_id": transaction_id, "account_id": DEMO_ACCOUNT, "amount_aud": "9500.00", "acknowledgement_ms": round((acknowledged - submitted) * 1000, 2), "event_to_query_visibility_ms": round((time.perf_counter() - submitted) * 1000, 2), "visibility_query_ms": round(query_ms, 2), "polls": polls, "poll_interval_ms": args.poll_ms}
            print(json.dumps(result))
            return
        time.sleep(args.poll_ms / 1000)
    raise RuntimeError(f"Transaction {transaction_id} was not queryable within {args.timeout}s")


def investigate(db, args):
    since = now_utc().timestamp() - 86400
    queries = {
        "recent": f"SELECT transaction_id, event_time, amount_cents, device_id, scenario_id FROM {TABLE} WHERE account_id = {{account_id:String}} ORDER BY event_time DESC LIMIT 10",
        "last_24h": f"SELECT count(), sum(amount_cents) FROM {TABLE} WHERE account_id = {{account_id:String}} AND event_time >= fromUnixTimestamp64Milli({{since_ms:Int64}})",
    }
    output = {"account_id": args.account}
    for name, sql in queries.items():
        started = time.perf_counter()
        result = db.query(sql, parameters={"account_id": args.account, "since_ms": int(since * 1000)})
        output[name] = {"client_query_ms": round((time.perf_counter() - started) * 1000, 2), "rows": [[str(cell) for cell in row] for row in result.result_rows]}
    print(json.dumps(output))


def main():
    parser = argparse.ArgumentParser(description="AFG synthetic ClickHouse fraud demo")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init")
    p = sub.add_parser("seed")
    p.add_argument("--rows", type=int, default=1_000_000)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--batch-size", type=int, default=20_000)
    p.add_argument("--anchor", help="UTC ISO date/time; defaults to the current UTC time")
    p = sub.add_parser("stream")
    p.add_argument("--rate", type=int, default=1000)
    p.add_argument("--batch-size", type=int, default=1000)
    p.add_argument("--seed", type=int, default=43)
    p.add_argument("--duration", type=int, default=0, help="seconds, 0 runs until Ctrl-C")
    p = sub.add_parser("inject")
    p.add_argument("--timeout", type=float, default=10.0)
    p.add_argument("--poll-ms", type=int, default=50)
    p = sub.add_parser("investigate")
    p.add_argument("--account", default=DEMO_ACCOUNT)
    args = parser.parse_args()
    if getattr(args, "rows", 1) <= 0 or getattr(args, "batch_size", 1) <= 0 or getattr(args, "rate", 1) <= 0:
        parser.error("rows, batch-size and rate must be positive")
    if getattr(args, "duration", 0) < 0 or getattr(args, "timeout", 1) <= 0 or getattr(args, "poll_ms", 1) <= 0:
        parser.error("duration must be nonnegative; timeout and poll-ms must be positive")
    db = client()
    if args.command == "init":
        initialize(db)
    else:
        {"seed": seed, "stream": stream, "inject": inject, "investigate": investigate}[args.command](db, args)


if __name__ == "__main__":
    main()
