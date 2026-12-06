"""AFG — Financial Crime Investigation Console, Phase 3."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import streamlit as st

from dashboard.data import FEED_SQL, historical_count, ingestion_status, inject, investigate, server_stats, timed_query, totals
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
</style>
""", unsafe_allow_html=True)
st.markdown('<div class="afg-kicker">Aussie Financial Group · fictional demonstration bank</div><div class="afg-accent"></div>', unsafe_allow_html=True)
st.title("Financial Crime Investigation Console")
st.markdown('<p class="afg-sub">Fresh data in. Fast answers out. Investigate synthetic payments alongside ten million historical events.</p>', unsafe_allow_html=True)


@st.cache_data(ttl=60)
def cached_historical_count():
    return historical_count(client())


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
    columns[3].metric("Last event visibility", f"{last['visibility_ms']:.1f} ms" if last else "Awaiting injection", help="Client elapsed time from submission until a query returned the unique transaction ID.")
    if status:
        st.caption(f"Generator target {status['requested_events_per_second']:,}/s · batch {status['batch_size']:,} · last interval {status['interval_seconds']:.1f}s · failed or ambiguous {status['failed_or_ambiguous']:,}")
    else:
        st.caption("Start the generator in another terminal to show measured live throughput. Metrics refresh every five seconds.")

    st.divider()
    action, selector = st.columns([1, 2])
    with action:
        if st.button("Inject suspicious transaction", type="primary", use_container_width=True):
            try:
                st.session_state.last_injection = inject(db)
                st.session_state.account = DEMO_ACCOUNT
                last = st.session_state.last_injection
                st.success(f"{last['transaction_id']} is queryable after {last['visibility_ms']:.2f} ms")
            except Exception as exc:
                st.error(f"Injection failed: {exc}")
    with selector:
        account = st.text_input("Investigate account", key="account", max_chars=64, help="Synthetic account ID, for example AFG-DEMO-001").strip()
    if not account:
        st.info("Enter a synthetic account ID to investigate.")
        return

    try:
        case = investigate(db, account)
        feed = timed_query(db, FEED_SQL)
    except Exception as exc:
        st.error(f"Investigation query failed: {exc}")
        return

    summary = case["summary"]
    count, cents, high_value = summary["rows"][0]
    st.subheader(f"Account {account}")
    a, b, c, d = st.columns(4)
    a.metric("Payments · last 24h", f"{count:,}")
    b.metric("Spending · last 24h", money(cents))
    c.metric("High-value payments", f"{high_value:,}", help="Payments of at least AUD 5,000 in the last 24 hours; a synthetic signal, not a fraud verdict.")
    d.metric("Account query · client", f"{summary['client_ms']:.2f} ms")

    left, right = st.columns([1.6, 1])
    with left:
        st.markdown("#### Recent account payments")
        recent = [{"Transaction": r[0], "Event time (UTC)": str(r[1]), "Amount": money(r[2]), "Device": r[3], "Category": r[4], "Scenario": r[5]} for r in case["recent"]["rows"]]
        if recent:
            st.dataframe(recent, hide_index=True, use_container_width=True)
        else:
            st.info("No transactions found for this account.")
    with right:
        st.markdown("#### Linked accounts")
        linked = [{"Account": r[0], "Shared device": r[1], "Payments": r[2]} for r in case["linked"]["rows"]]
        if linked:
            st.dataframe(linked, hide_index=True, use_container_width=True)
        else:
            st.info("No other accounts found on the account's recent devices.")
        st.caption(f"Based on {len(case['devices']['rows'])} recent device(s); a shared device is an investigative lead, not proof of fraud.")

    bottom_left, bottom_right = st.columns([1.6, 1])
    with bottom_left:
        st.markdown("#### Live transaction feed")
        events = [{"Transaction": r[0], "Event time (UTC)": str(r[1]), "Account": r[2], "Amount": money(r[3]), "Scenario": r[4]} for r in feed["rows"]]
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
st.caption("AFG is fictional. All payments are synthetic. This console supports investigation; it does not authorise or block payments.")
