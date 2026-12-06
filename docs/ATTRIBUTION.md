# Sources and attribution

The code, schema, synthetic events, dashboard, screenshot, and measurements in this repository were created for the fictional AFG demonstration. The AFG logo in the dashboard was reused from the owner's working slide deck. No code or dataset was copied from the references below. AFG is not a real bank.

- [Gojek Product + Tech: Detecting Fraudsters in Near Real-Time With ClickHouse](https://medium.com/gojekengineering/detecting-fraudsters-in-near-real-time-with-clickhouse-f15c9f564c36) informed the general problem framing: an established batch fraud workflow needs fresher analytical queries. The AFG scenario and measurements are independent.
- [ClickHouse MergeTree documentation](https://clickhouse.com/docs/reference/engines/table-engines/mergetree-family/mergetree) informed the table sorting and index explanation.
- [ClickHouse incremental materialized-view documentation](https://clickhouse.com/docs/concepts/features/materialized-views/incremental-materialized-view) informed the insert-time view design and its cost trade-off.
- [ClickHouse Python integration documentation](https://clickhouse.com/integrations/python) documents the `clickhouse-connect` client used here.

ClickHouse, `clickhouse-connect`, Streamlit, and the other Python packages remain separate third-party dependencies under their own licences. This repository does not vendor their source. The [MIT licence](../LICENSE) covers original project files.
