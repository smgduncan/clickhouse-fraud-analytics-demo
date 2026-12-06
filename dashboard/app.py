"""AFG — Financial Crime Investigation Console, Phase 3."""

import sys
from html import escape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import streamlit as st
import pandas as pd

from dashboard.control import request_action, worker_state
from dashboard.accounts import account_label
from dashboard.links import clickhouse_base_url, sql_console_url, transaction_url
from dashboard.data import FEED_SQL, account_choices, historical_count, ingestion_status, inject, investigate, latest_suspicious, server_stats, timed_query, totals
from generator.config import client
from generator.events import DEMO_ACCOUNT


st.set_page_config(page_title="AFG | Financial Crime Investigation", page_icon="◆", layout="wide")
st.markdown("""
<style>
  .stApp { background: #f7f8f6; color: #18211e; }
  .block-container { max-width: 1420px; padding-top: 5rem; }
  h1, h2, h3 { letter-spacing: -0.035em; color: #18211e; }
  div[data-testid="stMetric"] { background: white; border: 1px solid #e5e8e4; border-radius: 14px; padding: 16px 18px; }
  div[data-testid="stMetricLabel"] { color: #5d6861; }
  div[data-testid="stMetricValue"] { color: #18211e; }
  button[kind="primary"] { background: #202b24 !important; color: #ffffff !important; border: 2px solid #e0be37 !important; font-weight: 700; }
  .afg-kicker { color: #69736b; font-size: .78rem; font-weight: 700; letter-spacing: .15em; text-transform: uppercase; }
  .afg-accent { width: 58px; height: 5px; background: #f3cc36; border-radius: 4px; margin: 12px 0 18px; }
  .afg-sub { color: #56625a; margin-top: -.5rem; }
  a.afg-event-link { display: inline-block; padding: .6rem 1rem; border: 2px solid #e0be37; border-radius: .5rem; background: #202b24; color: white !important; font-weight: 700; text-decoration: none !important; }
  a.afg-event-link:hover { background: #111b15; border-color: #f3cc36; }
  div[data-testid="stImage"]:has(img[alt="AFG logo"]) { background: #18211e; border-radius: 12px; padding: 8px 14px; width: fit-content; }
</style>
""", unsafe_allow_html=True)
st.image("dashboard/afg-logo.png", width=270, alt="AFG logo")
st.markdown('<div class="afg-kicker">Fictional demonstration bank</div><div class="afg-accent"></div>', unsafe_allow_html=True)
st.title("Financial Crime Investigation Console")
st.markdown('<p class="afg-sub">Fresh data in. Fast answers out. Investigate synthetic payments alongside ten million historical events.</p>', unsafe_allow_html=True)


@st.cache_data(ttl=60)
def cached_historical_count():
    return historical_count(client())


@st.cache_data(ttl=300)
def cached_account_choices():
    return account_choices(client())


def money(cents):
    cents = int(cents or 0)
    return f"A${cents // 100:,}.{cents % 100:02d}"


@st.fragment(run_every="5s")
def console():
    if "account" not in st.session_state:
        st.session_state.account = DEMO_ACCOUNT
    if "last_injection" not in st.session_state:
        st.session_state.last_injection = None
    if "inspected_query" not in st.session_state:
        st.session_state.inspected_query = None

    try:
        db = client()
        row_count = totals(db)
        historical = cached_historical_count()
        accounts = cached_account_choices()
        alert = latest_suspicious(db)
    except Exception as exc:
        st.error(f"ClickHouse is unavailable: {exc}")
        st.info("From the project directory, run `docker compose up -d --wait`, then refresh this page.")
        return

    status = ingestion_status()
    last = st.session_state.last_injection
    columns = st.columns(4)
    columns[0].metric("Historical transactions", f"{historical:,}")
    columns[1].metric("Total rows in ClickHouse", f"{row_count:,}")
    columns[2].metric("Live acknowledged rate", f"{status['interval_events_per_second']:,.0f}/s" if status else "Paused", help="Successful generator insert acknowledgements during its latest five-second report; stale reports are hidden.")
    columns[3].metric("Last injected payment visibility", f"{last['visibility_ms']:.1f} ms" if last else "Inject to test", help="Measured when you click Inject suspicious transaction: time from submission until a query finds that payment. The live feed does not update this metric. Refreshing or restarting the dashboard clears this session measurement.")
    if status:
        st.caption(f"Generator target {status['requested_events_per_second']:,}/s · batch {status['batch_size']:,} · last interval {status['interval_seconds']:.1f}s · failed or ambiguous {status['failed_or_ambiguous']:,}")
    else:
        st.caption("Start the synthetic feed below. Its measured rate appears after the first five-second report.")
    st.caption("The default presentation feed targets 1,000/s; slide six reports separate 10,000/s benchmark trials.")

    control = worker_state()
    if control["state"] == "failed":
        st.error("The last demo control failed. Check the local controller log before retrying.")
    elif control["state"] == "restoring":
        st.warning("Restoring the saved baseline. The dashboard will reconnect when it is ready.")
    elif control["state"] == "restored":
        st.success("Saved baseline restored. The demo is ready for another run.")

    start, pause, reset, injection = st.columns([1, 1, 1.6, 1.6])
    if control["online"]:
        with start:
            if st.button("Start live feed", disabled=bool(status) or control["pending"], use_container_width=True):
                try:
                    request_action("start")
                    st.info("Starting the synthetic feed. The measured rate appears shortly.")
                except RuntimeError as exc:
                    st.error(str(exc))
        with pause:
            if st.button("Pause live feed", disabled=control["pending"], use_container_width=True):
                try:
                    request_action("pause")
                    st.info("Pausing the synthetic feed.")
                except RuntimeError as exc:
                    st.error(str(exc))
        with reset:
            with st.popover("Restore saved baseline", use_container_width=True):
                if not control["reset_enabled"]:
                    st.info("Configure a verified baseline snapshot on this Mac to enable restore.")
                else:
                    st.warning("This discards all events added since the saved snapshot and briefly restarts this demo.")
                    confirmed = st.checkbox("Discard events added since the snapshot")
                    if st.button("Restore baseline now", disabled=not confirmed or control["pending"]):
                        try:
                            request_action("restore")
                            st.info("Restore requested. Wait for the dashboard to reconnect.")
                        except RuntimeError as exc:
                            st.error(str(exc))
    else:
        st.caption("Local demo controls are offline. Ask Dot to prepare the demo on this Mac.")

    with injection:
        if st.button("Inject suspicious transaction", type="primary", disabled=control["pending"], use_container_width=True):
            try:
                st.session_state.last_injection = inject(db)
                st.session_state.account = DEMO_ACCOUNT
                last = st.session_state.last_injection
                alert = latest_suspicious(db)
                st.success(f"{last['transaction_id']} is queryable after {last['visibility_ms']:.2f} ms")
            except Exception as exc:
                st.error(f"Injection failed: {exc}")

    tools_url = clickhouse_base_url()
    st.markdown(
        "<strong>Inspect ClickHouse</strong> · "
        f'<a href="{tools_url}/clickstack">ClickStack</a> · '
        f'<a href="{escape(sql_console_url(), quote=True)}">SQL console</a> · '
        f'<a href="{tools_url}/dashboards?user=afg">System dashboards</a>',
        unsafe_allow_html=True,
    )

    st.divider()
    _, selector, _ = st.columns([1, 2, 1])
    with selector:
        account = st.selectbox("Investigate account", accounts, key="account", format_func=account_label,
                               help="Search synthetic accounts with transactions by typing a name or account number.") if accounts else None
    if not account:
        st.info("No accounts with transactions are available yet.")
        return

    try:
        case = investigate(db, account, alert["transaction_id"] if alert else "")
        feed = timed_query(db, FEED_SQL)
    except Exception as exc:
        st.error(f"Investigation query failed: {exc}")
        return

    if alert:
        if st.session_state.get("seen_alert_id") != alert["transaction_id"]:
            st.toast("New synthetic payment alert · review required", icon="🚨")
            st.session_state.seen_alert_id = alert["transaction_id"]
        with st.container(border=True):
            st.error("Synthetic rule alert · review required")
            st.markdown(f"**{money(alert['amount_cents'])} payment** · `{alert['transaction_id']}`")
            st.caption(f"{alert['event_time']} UTC · account `{account_label(alert['account_id'])}` · device `{alert['device_id']}`")
            st.caption("Demo rule: at least AUD 5,000 on the shared demo device. This is an investigation lead, not a fraud verdict.")
            if account == alert["account_id"]:
                linked = [row for row in case["linked"]["rows"] if row[1] == alert["device_id"]]
                st.markdown(
                    "**Investigation started**\n\n"
                    "1. **Verify the event** — payment found in ClickHouse.\n"
                    f"2. **Review account history** — {case['summary']['rows'][0][0]:,} payments in the last 24 hours.\n"
                    f"3. **Trace the device** — {len(linked)} other account(s) linked to this device.\n"
                    "4. **Human assessment** — review the evidence before taking action."
                )
            else:
                st.info(f"Investigate account `{account_label(alert['account_id'])}` to follow this alert.")
            with st.expander("Copy prompt for an investigation agent"):
                prompt = (
                    f"Investigate this fictional, synthetic payment alert using read-only, bounded ClickHouse queries.\n"
                    f"Transaction: {alert['transaction_id']}\nAccount: {account_label(alert['account_id'])}\n"
                    f"ClickHouse account_id: {alert['account_id']}\n"
                    f"Device: {alert['device_id']}\nEvent time (UTC): {alert['event_time']}\n\n"
                    "Verify the payment amount and event time; summarize the account's last 24 hours; "
                    "identify other accounts sharing this device in the last 28 days; and explain any unusual patterns. "
                    "Return the SQL, observed results, uncertainties, and suggested human review steps. "
                    "Do not approve or block a payment, declare fraud, or modify data."
                )
                st.code(prompt, language=None, wrap_lines=True)
            st.markdown(
                f'<a class="afg-event-link" href="{escape(transaction_url(alert["transaction_id"]), quote=True)}">'
                "Open this payment in ClickHouse ↗</a>",
                unsafe_allow_html=True,
            )

    summary = case["summary"]
    count, cents, high_value = summary["rows"][0]
    st.subheader(f"Account {account_label(account)}")
    a, b, c, d = st.columns(4)
    a.metric("Payments · last 24h", f"{count:,}")
    b.metric("Spending · last 24h", money(cents))
    c.metric("High-value payments", f"{high_value:,}", help="Payments of at least AUD 5,000 in the last 24 hours; a synthetic signal, not a fraud verdict.")
    d.metric("Account query · client", f"{summary['client_ms']:.2f} ms")

    left, right = st.columns([1.6, 1])
    with left:
        st.markdown("#### Recent account payments")
        recent = [{"Status": "🚨 SUSPECT" if alert and r[0] == alert["transaction_id"] else "Routine", "Transaction": r[0], "Event time (UTC)": str(r[1]), "Amount": money(r[2]), "Device": r[3], "Category": r[4], "Scenario": r[5]} for r in case["recent"]["rows"]]
        if recent:
            recent_table = pd.DataFrame(recent)
            def highlight_suspect(row):
                style = "background-color: #fce8e6; color: #751c19; font-weight: 700" if row["Status"] == "🚨 SUSPECT" else ""
                return [style] * len(row)
            st.dataframe(recent_table.style.apply(highlight_suspect, axis=1), hide_index=True, use_container_width=True)
        else:
            st.info("No transactions found for this account.")
        st.caption("This view shows the current suspect payment only. Earlier synthetic suspect injections are hidden; account totals still include stored events.")
    with right:
        st.markdown("#### Linked accounts")
        linked = [{"Account": account_label(r[0]), "Shared device": r[1], "Payments": r[2]} for r in case["linked"]["rows"]]
        if linked:
            st.dataframe(linked, hide_index=True, use_container_width=True)
        else:
            st.info("No other accounts found on the account's recent devices.")
        st.caption(f"Based on {len(case['devices']['rows'])} recent device(s); a shared device is an investigative lead, not proof of fraud.")

    bottom_left, bottom_right = st.columns([1.6, 1])
    with bottom_left:
        st.markdown("#### Live transaction feed")
        events = [{"Transaction": r[0], "Event time (UTC)": str(r[1]), "Account": account_label(r[2]), "Amount": money(r[3]), "Scenario": r[4]} for r in feed["rows"]]
        if events:
            st.dataframe(events, hide_index=True, use_container_width=True)
        else:
            st.info("No events in the last 15 minutes. Start ingestion or inject a payment.")
    with bottom_right:
        st.markdown("#### Hourly account signals")
        signal_rows = [{"Hour (UTC)": str(r[0]), "Payments": r[1]} for r in case["signals"]["rows"]]
        if signal_rows:
            st.bar_chart(signal_rows, x="Hour (UTC)", y="Payments")
        else:
            st.info("No hourly signals available for this account.")
        st.caption("UTC-hour buckets are shown; use the exact 24-hour metrics above for the rolling window.")

    with st.expander("SQL query and execution statistics"):
        st.code(summary["sql"], language="sql")
        st.caption(f"Query ID: {summary['query_id']} · client elapsed: {summary['client_ms']:.2f} ms")
        if st.button("Inspect server statistics and index plan"):
            try:
                stats = server_stats(db, summary["query_id"])
                explain = db.query("EXPLAIN indexes = 1 " + summary["sql"], parameters=summary["parameters"]).result_rows
                st.session_state.inspected_query = {"query_id": summary["query_id"], "stats": stats, "explain": "\n".join(row[0] for row in explain)}
            except Exception as exc:
                st.warning(f"Execution details unavailable: {exc}")
        inspected = st.session_state.inspected_query
        if inspected:
            st.caption(f"Inspected query: {inspected['query_id']}")
            if inspected["stats"]:
                st.json(inspected["stats"])
            else:
                st.info("Server query log has not recorded this query yet.")
            st.code(inspected["explain"], language="text")


console()
st.caption("AFG is fictional. All payments are synthetic. This console supports investigation; it does not authorise or block payments. · [GitHub repository](https://github.com/smgduncan/clickhouse-fraud-analytics-demo)")
