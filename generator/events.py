"""Bounded and deterministic event generation for a fictional bank."""

import random
import uuid
from datetime import datetime, timedelta, timezone
from typing import Iterator, List


COLUMNS = [
    "transaction_id", "event_time", "account_id", "customer_id", "device_id",
    "merchant_id", "merchant_category", "amount_cents", "currency", "country",
    "channel", "status", "scenario_id",
]
DEMO_ACCOUNT = "AFG-DEMO-001"
LINKED_ACCOUNT = "AFG-LINK-002"
SHARED_DEVICE = "DEV-SHARED-001"
CATEGORIES = ("groceries", "transport", "dining", "utilities", "retail", "fuel")


def historical_rows(count: int, seed: int, anchor: datetime, batch_size: int, id_offset: int = 0) -> Iterator[List[list]]:
    rng = random.Random(seed)
    for start in range(0, count, batch_size):
        batch = []
        for local_i in range(start, min(start + batch_size, count)):
            i = local_i + id_offset
            if i % 1000 == 0:
                account = DEMO_ACCOUNT
                device = SHARED_DEVICE if i % 5000 == 0 else "DEV-DEMO-001"
            elif i % 5000 == 1:
                account = LINKED_ACCOUNT
                device = SHARED_DEVICE
            else:
                account_num = rng.randrange(10000)
                account = f"AFG-{account_num:06d}"
                device = f"DEV-{account_num:06d}-{rng.randrange(3)}"
            event_time = anchor - timedelta(seconds=rng.randrange(28 * 86400), milliseconds=rng.randrange(1000))
            cents = rng.randint(450, 18000)
            batch.append([
                f"hist-{i:010d}", event_time, account, f"CUST-{account}", device,
                f"MER-{rng.randrange(2000):05d}", rng.choice(CATEGORIES), cents,
                "AUD", "AU", rng.choice(("card", "mobile", "web")), "approved", "baseline",
            ])
        yield batch


def live_rows(count: int, rng: random.Random, now: datetime) -> List[list]:
    batch = []
    for _ in range(count):
        number = rng.randrange(10000)
        account = f"AFG-{number:06d}"
        batch.append([
            f"live-{uuid.uuid4()}", now, account, f"CUST-{account}",
            f"DEV-{number:06d}-{rng.randrange(3)}", f"MER-{rng.randrange(2000):05d}",
            rng.choice(CATEGORIES), rng.randint(450, 18000), "AUD", "AU",
            rng.choice(("card", "mobile", "web")), "approved", "live_normal",
        ])
    return batch


def suspicious_row(now: datetime) -> list:
    return [
        f"suspicious-{uuid.uuid4()}", now.astimezone(timezone.utc), DEMO_ACCOUNT,
        f"CUST-{DEMO_ACCOUNT}", SHARED_DEVICE, "MER-99999", "electronics",
        950000, "AUD", "AU", "mobile", "approved", "demo_suspicious",
    ]
