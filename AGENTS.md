# Repository guidelines

This repository is a synthetic, local ClickHouse fraud analytics demonstration for the fictional Aussie Financial Group (AFG).

- Keep all events synthetic. Do not add real financial data, credentials, private `.env` files, database volumes, or offline bundles.
- Keep ClickHouse and the dashboard bound to localhost by default. Preserve the dedicated Compose project, ports, and volumes.
- Report measured results with workload, hardware, sample count, and limitations. Do not present target rates as achieved throughput.
- Use integer cents for payment amounts, bounded batches and queries, and parameterized account and device lookups.
- Run unit tests, shell syntax checks, and the read-only database smoke checks for relevant changes.
- Keep the setup and runbook usable by someone who did not build the project.
