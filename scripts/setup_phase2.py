"""One-time Phase 2 backfill; run with all writers stopped."""

import json
import time

from generator.config import ROOT, client


def statements(db, path):
    for statement in (ROOT / path).read_text().split(";"):
        if statement.strip():
            db.command(statement)


def count(db, table):
    return db.query(f"SELECT count() FROM afg_fraud.{table}").result_rows[0][0]


def exists(db, name):
    return db.query("EXISTS TABLE afg_fraud." + name).result_rows[0][0]


def main():
    db = client()
    if exists(db, "account_hourly_mv") or exists(db, "transactions_by_device_mv"):
        raise RuntimeError("Phase 2 views already exist; refusing to backfill twice")
    statements(db, "clickhouse/phase2.sql")
    if count(db, "account_hourly") or count(db, "transactions_by_device"):
        raise RuntimeError("Phase 2 target tables are nonempty; refusing to backfill twice")
    source_before = count(db, "transactions")
    started = time.perf_counter()
    db.command("INSERT INTO afg_fraud.account_hourly SELECT account_id, toStartOfHour(event_time), count(), sum(toUInt64(amount_cents)) FROM afg_fraud.transactions GROUP BY account_id, toStartOfHour(event_time)")
    db.command("INSERT INTO afg_fraud.transactions_by_device SELECT * FROM afg_fraud.transactions")
    source_after = count(db, "transactions")
    if source_after != source_before:
        raise RuntimeError("Source changed during backfill. Stop all writers and rebuild Phase 2 targets before creating views")
    statements(db, "clickhouse/phase2_views.sql")
    device_rows = count(db, "transactions_by_device")
    signals = db.query("SELECT sum(transaction_count) FROM afg_fraud.account_hourly").result_rows[0][0]
    if device_rows != source_after or signals != source_after:
        raise RuntimeError(f"Backfill mismatch: source={source_after}, device={device_rows}, hourly={signals}")
    print(json.dumps({"source_rows": source_after, "device_rows": device_rows, "hourly_signal_rows_represented": signals, "backfill_seconds": round(time.perf_counter() - started, 3)}))


if __name__ == "__main__":
    main()
