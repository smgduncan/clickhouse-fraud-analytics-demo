"""Local links to the ClickHouse web interfaces."""

import base64
import os
import uuid
from urllib.parse import urlencode


def clickhouse_base_url() -> str:
    port = int(os.environ.get("CH_PUBLIC_HTTP_PORT", "18124"))
    if not 1 <= port <= 65535:
        raise ValueError("Invalid public ClickHouse HTTP port")
    return f"http://127.0.0.1:{port}"


def sql_console_url(*, run: bool = False) -> str:
    """Supply the local demo credentials to ClickHouse's built-in SQL console."""
    password = os.environ.get("CLICKHOUSE_PASSWORD")
    if not password:
        raise ValueError("Local ClickHouse password is missing")
    params = {"user": "afg", "password": password}
    if run:
        params["run"] = "1"
    return f"{clickhouse_base_url()}/play?{urlencode(params)}"


def transaction_url(transaction_id: str) -> str:
    """Open a bounded, read-only query for one generated synthetic event."""
    if not transaction_id.startswith("suspicious-"):
        raise ValueError("Unexpected synthetic transaction ID")
    event_uuid = uuid.UUID(transaction_id.removeprefix("suspicious-"))
    safe_id = f"suspicious-{event_uuid}"
    sql = (
        "SELECT transaction_id, event_time, ingested_at, account_id, device_id, "
        "merchant_id, merchant_category, amount_cents, currency, status, scenario_id "
        "FROM afg_fraud.transactions "
        f"WHERE transaction_id = '{safe_id}' LIMIT 1"
    )
    encoded = base64.b64encode(sql.encode("utf-8")).decode("ascii")
    return f"{sql_console_url(run=True)}#{encoded}"
