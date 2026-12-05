"""Add nine million deterministic rows to the Phase 1 million-row dataset."""

import json
import time
from datetime import datetime, timezone

from generator.config import client
from generator.events import COLUMNS, historical_rows


def main():
    db = client()
    historical = db.query("SELECT countIf(startsWith(transaction_id, 'hist-')) FROM afg_fraud.transactions").result_rows[0][0]
    if historical != 1_000_000:
        raise RuntimeError(f"Expected exactly 1,000,000 historical rows before extension, found {historical}")
    anchor = datetime.now(timezone.utc)
    started = time.perf_counter()
    inserted = 0
    for batch in historical_rows(9_000_000, seed=84, anchor=anchor, batch_size=20_000, id_offset=1_000_000):
        db.insert("afg_fraud.transactions", batch, column_names=COLUMNS)
        inserted += len(batch)
        if inserted % 1_000_000 == 0:
            print(json.dumps({"acknowledged_additional_rows": inserted, "elapsed_seconds": round(time.perf_counter() - started, 2)}), flush=True)
    seconds = time.perf_counter() - started
    final = db.query("SELECT countIf(startsWith(transaction_id, 'hist-')) FROM afg_fraud.transactions").result_rows[0][0]
    if final != 10_000_000:
        raise RuntimeError(f"Expected 10,000,000 historical rows, found {final}")
    print(json.dumps({"historical_rows": final, "added_rows": inserted, "seconds": round(seconds, 3), "acknowledged_rows_per_second": round(inserted / seconds, 1), "anchor_utc": anchor.isoformat(), "seed": 84, "batch_size": 20_000}))


if __name__ == "__main__":
    main()
