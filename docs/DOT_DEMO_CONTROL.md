# Presenter control with Dot

The optional [presentation controller](../scripts/presentation-control.sh) lets a connected Dot prepare this local demo, start or pause the synthetic feed, and check status without the presenter using Terminal. It controls only the `afg_fraud_demo` Docker Compose project. It does not seed, benchmark, restore, or delete data.

Connect Dot to the **Mac holding the prepared demo** through the ChatGPT desktop app and allow local computer access. Keep that Mac online with the app open. Dot's cloud computer cannot reach a Docker project bound to this Mac's localhost. Dot requires a connection to receive and execute requests; a physically disconnected presentation has not yet been validated.

Before the audience arrives, ask Dot:

> On my connected Mac, in the prepared local clone of `clickhouse-fraud-analytics-demo`, run `sh scripts/presentation-control.sh ready`. Tell me whether both services are healthy and the smoke checks passed.

The `ready` action starts ClickHouse and the Streamlit dashboard, checks the data, and opens the local dashboard. It also starts the local control worker used by the dashboard's **Start live feed**, **Pause live feed**, and optional **Restore saved baseline** buttons. When presenting, you can use those buttons or ask Dot:

> On my connected Mac, in that same prepared clone, run `sh scripts/presentation-control.sh live`. Tell me when the synthetic feed has started.

Afterward, ask Dot to run the same command with `pause` or `stop`. Use `status` for a read-only container check. The dashboard's **Inject suspicious transaction** button remains a browser action during the presentation.

The controller uses the project containing the script by default. If the prepared `.env` and data are in another copy, set `AFG_DEMO_DIR` to that project's directory for each command. Complete the normal setup and seeding first, and start Docker/Colima before asking Dot to run `ready`. Run `ready` well before the talk; leave `live` until you want to show ingestion. To enable the UI restore button, set `DEMO_BASELINE_SNAPSHOT` in the prepared project's ignored `.env` and run `ready` again.
