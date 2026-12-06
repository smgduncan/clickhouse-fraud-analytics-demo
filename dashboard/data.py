"""Bounded ClickHouse queries used by the Phase 3 dashboard."""

import json
import time
import uuid
from datetime import datetime, timezone

from generator.config import ROOT
from generator.events import COLUMNS, DEMO_ACCOUNT, SHARED_DEVICE, suspicious_row


ACCOUNT_SQL = """SELECT count() AS transactions, sum(amount_cents) AS total_cents,
countIf(amount_cents >= 500000) AS high_value_count
FROM afg_fraud.transactions
WHERE account_id = {account_id:String}
  AND event_time >= fromUnixTimestamp64Milli({since_ms:Int64})
  AND event_time < fromUnixTimestamp64Milli({until_ms:Int64})"""
RECENT_SQL = """SELECT transaction_id, event_time, amount_cents, device_id, merchant_category, scenario_id
FROM afg_fraud.transactions WHERE account_id = {account_id:String}
  AND (scenario_id != 'demo_suspicious' OR transaction_id = {active_suspect_id:String})
ORDER BY event_time DESC LIMIT 20"""
FEED_SQL = """SELECT transaction_id, event_time, account_id, amount_cents, scenario_id
FROM afg_fraud.transactions
WHERE event_time >= now() - INTERVAL 15 MINUTE
ORDER BY event_time DESC LIMIT 12"""
DEVICES_SQL = """SELECT device_id, count() AS uses FROM afg_fraud.transactions
WHERE account_id = {account_id:String} AND event_time >= now() - INTERVAL 28 DAY
GROUP BY device_id ORDER BY uses DESC LIMIT 5"""
LINKED_SQL = """SELECT account_id, device_id, count() AS shared_transactions
FROM afg_fraud.transactions_by_device
WHERE device_id IN {device_ids:Array(String)} AND account_id != {account_id:String}
GROUP BY account_id, device_id ORDER BY shared_transactions DESC LIMIT 15"""
SIGNALS_SQL = """SELECT bucket_start, sum(transaction_count), sum(amount_cents)
FROM afg_fraud.account_hourly
WHERE account_id = {account_id:String} AND bucket_start >= toStartOfHour(now() - INTERVAL 24 HOUR)
GROUP BY bucket_start ORDER BY bucket_start"""


def timed_query(db, sql, parameters=None):
    query_id = "afg-dashboard-" + str(uuid.uuid4())
    started = time.perf_counter()
    rows = db.query(sql, parameters=parameters or {}, settings={"query_id": query_id}).result_rows
    return {"rows": rows, "client_ms": round((time.perf_counter() - started) * 1000, 2), "query_id": query_id, "sql": sql, "parameters": parameters or {}}


def totals(db):
    return db.query("SELECT sum(rows) FROM system.parts WHERE database = 'afg_fraud' AND table = 'transactions' AND active").result_rows[0][0]


def historical_count(db):
    return db.query("SELECT countIf(startsWith(transaction_id, 'hist-')) FROM afg_fraud.transactions").result_rows[0][0]


def account_choices(db):
    """Return account keys that have transactions in the prepared demo."""
    return [row[0] for row in db.query("""SELECT DISTINCT account_id
FROM afg_fraud.account_hourly
ORDER BY account_id LIMIT 20000""").result_rows]


def latest_suspicious(db):
    """Return the newest fresh event matching the explicit synthetic demo rule."""
    rows = db.query("""SELECT transaction_id, event_time, account_id, device_id, amount_cents
FROM afg_fraud.transactions
WHERE account_id = {account_id:String}
  AND device_id = {device_id:String}
  AND amount_cents >= 500000
  AND scenario_id = 'demo_suspicious'
  AND event_time >= now() - INTERVAL 15 MINUTE
ORDER BY event_time DESC LIMIT 1""", parameters={"account_id": DEMO_ACCOUNT, "device_id": SHARED_DEVICE}).result_rows
    if not rows:
        return None
    transaction_id, event_time, account_id, device_id, amount_cents = rows[0]
    return {"transaction_id": transaction_id, "event_time": event_time, "account_id": account_id,
            "device_id": device_id, "amount_cents": amount_cents}


def investigate(db, account_id, active_suspect_id=""):
    until_ms = int(time.time() * 1000)
    params = {"account_id": account_id, "since_ms": until_ms - 86400000, "until_ms": until_ms}
    summary = timed_query(db, ACCOUNT_SQL, params)
    recent = timed_query(db, RECENT_SQL, {"account_id": account_id, "active_suspect_id": active_suspect_id})
    devices = timed_query(db, DEVICES_SQL, {"account_id": account_id})
    ids = [row[0] for row in devices["rows"]]
    linked = timed_query(db, LINKED_SQL, {"account_id": account_id, "device_ids": ids}) if ids else {"rows": [], "client_ms": 0, "sql": LINKED_SQL, "query_id": ""}
    signals = timed_query(db, SIGNALS_SQL, {"account_id": account_id})
    return {"summary": summary, "recent": recent, "devices": devices, "linked": linked, "signals": signals}


def inject(db, timeout=10, poll_seconds=0.05):
    row = suspicious_row(datetime.now(timezone.utc))
    started = time.perf_counter()
    db.insert("afg_fraud.transactions", [row], column_names=COLUMNS)
    acknowledged = time.perf_counter()
    polls = 0
    while time.perf_counter() - started < timeout:
        polls += 1
        result = timed_query(db, "SELECT transaction_id FROM afg_fraud.transactions WHERE account_id = {account_id:String} AND transaction_id = {transaction_id:String} LIMIT 1", {"account_id": DEMO_ACCOUNT, "transaction_id": row[0]})
        if result["rows"]:
            return {"transaction_id": row[0], "account_id": DEMO_ACCOUNT, "acknowledgement_ms": round((acknowledged - started) * 1000, 2), "visibility_ms": round((time.perf_counter() - started) * 1000, 2), "polls": polls, "poll_interval_ms": int(poll_seconds * 1000)}
        time.sleep(poll_seconds)
    raise RuntimeError(f"Payment {row[0]} was not queryable within {timeout} seconds")


def server_stats(db, query_id):
    if not query_id:
        return None
    db.command("SYSTEM FLUSH LOGS")
    rows = db.query("SELECT query_duration_ms, read_rows, read_bytes, memory_usage FROM system.query_log WHERE type = 'QueryFinish' AND query_id = {query_id:String} ORDER BY event_time DESC LIMIT 1", parameters={"query_id": query_id}).result_rows
    return dict(zip(("server_ms", "rows_read", "bytes_read", "memory_bytes"), rows[0])) if rows else None


def ingestion_status():
    path = ROOT / ".runtime/ingestion.json"
    if not path.exists():
        return None
    try:
        status = json.loads(path.read_text())
        age = (datetime.now(timezone.utc) - datetime.fromisoformat(status["reported_at_utc"])).total_seconds()
        return status if status.get("running") and 0 <= age < 12 else None
    except (ValueError, KeyError, OSError):
        return None
