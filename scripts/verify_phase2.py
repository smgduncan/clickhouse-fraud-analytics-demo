"""Read-only Phase 2 correctness checks, including hour boundaries."""

import json
from datetime import datetime, timedelta, timezone

from generator.config import client
from generator.events import DEMO_ACCOUNT, SHARED_DEVICE
from scripts.benchmark_phase2 import HYBRID_ACCOUNT, RAW_ACCOUNT, RAW_DEVICE, SORTED_DEVICE


def main():
    db = client()
    source = db.query("SELECT count() FROM afg_fraud.transactions").result_rows[0][0]
    device = db.query("SELECT count() FROM afg_fraud.transactions_by_device").result_rows[0][0]
    signals = db.query("SELECT sum(transaction_count) FROM afg_fraud.account_hourly").result_rows[0][0]
    if source != device or source != signals:
        raise AssertionError((source, device, signals))

    hour = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    checks = []
    for minute in (0, 1, 17, 30, 59):
        until = hour + timedelta(minutes=minute)
        params = {
            "account_id": DEMO_ACCOUNT,
            "device_id": SHARED_DEVICE,
            "until_ms": int(until.timestamp() * 1000),
            "since_ms": int((until - timedelta(hours=24)).timestamp() * 1000),
        }
        raw = db.query(RAW_ACCOUNT, parameters=params).result_rows[0]
        hybrid = db.query(HYBRID_ACCOUNT, parameters=params).result_rows[0]
        raw_device = db.query(RAW_DEVICE, parameters=params).result_rows[0]
        sorted_device = db.query(SORTED_DEVICE, parameters=params).result_rows[0]
        if raw != hybrid or raw_device != sorted_device:
            raise AssertionError({"minute": minute, "raw": raw, "hybrid": hybrid, "raw_device": raw_device, "sorted_device": sorted_device})
        checks.append({"minute": minute, "account_count": raw[0], "account_cents": raw[1], "device_count": raw_device[0]})
    print(json.dumps({"status": "passed", "source_rows": source, "device_rows": device, "hourly_rows_represented": signals, "window_checks": checks}))


if __name__ == "__main__":
    main()
