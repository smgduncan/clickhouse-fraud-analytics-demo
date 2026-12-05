"""Read-only database checks for the Phase 1 synthetic dataset."""

import json

from generator.config import client
from generator.events import DEMO_ACCOUNT


def main():
    db = client()
    row = db.query(
        "SELECT count(), countIf(startsWith(transaction_id, 'hist-')), "
        "countIf(account_id = {account_id:String} AND scenario_id = 'baseline'), "
        "countIf(scenario_id = 'demo_suspicious'), min(amount_cents) "
        "FROM afg_fraud.transactions",
        parameters={"account_id": DEMO_ACCOUNT},
    ).result_rows[0]
    total, historical, demo_baseline, suspicious, min_cents = row
    assert historical in (1_000_000, 10_000_000), f"Expected one or ten million historical rows, got {historical}"
    assert demo_baseline == historical // 1000, f"Expected {historical // 1000} baseline demo payments, got {demo_baseline}"
    assert total >= historical and min_cents > 0
    print(json.dumps({"status": "passed", "total_rows": total, "historical_rows": historical, "demo_baseline_rows": demo_baseline, "suspicious_rows": suspicious, "min_amount_cents": min_cents}))


if __name__ == "__main__":
    main()
