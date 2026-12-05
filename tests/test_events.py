import unittest
from datetime import datetime, timezone

from generator.events import DEMO_ACCOUNT, SHARED_DEVICE, historical_rows, suspicious_row


class EventTests(unittest.TestCase):
    def test_history_is_deterministic_and_bounded(self):
        anchor = datetime(2026, 12, 5, tzinfo=timezone.utc)
        first = list(historical_rows(101, 42, anchor, 20))
        second = list(historical_rows(101, 42, anchor, 20))
        self.assertEqual(first, second)
        self.assertEqual([len(batch) for batch in first], [20, 20, 20, 20, 20, 1])
        self.assertEqual(first[0][0][2], DEMO_ACCOUNT)
        self.assertEqual(first[0][0][4], SHARED_DEVICE)
        self.assertTrue(all(row[1] <= anchor for batch in first for row in batch))

    def test_suspicious_event_uses_fixed_precision_cents(self):
        row = suspicious_row(datetime(2026, 12, 5, tzinfo=timezone.utc))
        self.assertEqual(row[2], DEMO_ACCOUNT)
        self.assertEqual(row[7], 950000)
        self.assertTrue(row[0].startswith("suspicious-"))

    def test_extension_ids_do_not_overlap_first_million(self):
        anchor = datetime(2026, 12, 5, tzinfo=timezone.utc)
        rows = next(historical_rows(2, 84, anchor, 20, id_offset=1_000_000))
        self.assertEqual([row[0] for row in rows], ["hist-0001000000", "hist-0001000001"])


if __name__ == "__main__":
    unittest.main()
