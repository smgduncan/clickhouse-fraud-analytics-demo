import base64
import os
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from dashboard.links import transaction_url


class ClickHouseLinkTests(unittest.TestCase):
    def test_transaction_link_is_bounded_and_specific(self):
        transaction_id = "suspicious-12345678-1234-4234-8234-123456789abc"
        with patch.dict(os.environ, {"CLICKHOUSE_PASSWORD": "local test & secret"}):
            url = urlsplit(transaction_url(transaction_id))
        self.assertEqual(url.path, "/play")
        self.assertEqual(parse_qs(url.query), {
            "user": ["afg"], "password": ["local test & secret"], "run": ["1"]
        })
        sql = base64.b64decode(url.fragment).decode("utf-8")
        self.assertIn(f"WHERE transaction_id = '{transaction_id}' LIMIT 1", sql)
        self.assertTrue(sql.startswith("SELECT "))

    def test_unexpected_id_cannot_enter_sql(self):
        with self.assertRaises(ValueError):
            transaction_url("suspicious-123' OR 1=1 --")
