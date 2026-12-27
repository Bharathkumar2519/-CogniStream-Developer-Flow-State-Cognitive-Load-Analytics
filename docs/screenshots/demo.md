# CogniStream demo script (about 7 minutes)

## Before you start

- [ ] `docker compose ps` shows 4 containers up
- [ ] Airflow: DAG unpaused, all runs green
- [ ] Dashboard open at http://localhost:5173
- [ ] Browser tabs ready: Airflow graph view, dashboard, a terminal in the project root
- [ ] `docker exec cs-clickhouse clickhouse-client -u cs --password cs_pass -q "SELECT 1"` works

## 1. The problem (30 s)

"Teams measure commits and tickets. Those measure output, not what blocks deep work. CogniStream
measures flow: how long a developer can code without being interrupted, and what interrupts them."

## 2. Architecture (60 s)

Show the diagram in the README. "Mock APIs for GitHub, Slack, IDE and Jira. Airflow extracts daily,
Polars cleans, ClickHouse stores, a flow-logic step computes the metric, FastAPI serves it, React and
Tremor show it."

## 3. Orchestration (60 s)

Airflow graph view: "Each day: four extract tasks, four load tasks, then compute_flow. Re-running a
day is safe because loads delete and re-insert that day, so no duplicates."
Optional: clear a run and show it go green again.

## 4. ClickHouse (60 s)

Show the proof queries:

```powershell
docker exec cs-clickhouse clickhouse-client -u cs --password cs_pass -q "SELECT table, sum(rows) AS rows, formatReadableSize(sum(data_compressed_bytes)) AS compressed FROM system.parts WHERE database='cognistream' AND active GROUP BY table" --format PrettyCompact
docker exec cs-clickhouse clickhouse-client -u cs --password cs_pass -q "EXPLAIN indexes = 1 SELECT count() FROM cognistream.ide_events WHERE team='team_a' AND ts >= '2026-12-09' AND ts < '2026-12-10'"
```

"Columnar MergeTree, partitioned by month and sorted by team, developer, time, so time-range queries
skip most of the data."

## 5. The flow logic (60 s)

"IDE heartbeats become sessions when the gap is under 10 minutes. Every Slack event inside a session
splits it. A block of 90+ minutes is a flow block. The tax recomputes flow ignoring CI-bot alerts and
compares."

## 6. Dashboard (2 min)

1. Overview cards and charts: same commits and IDE hours for both teams, very different CI alerts.
2. Tax cards: read out the two numbers.
3. Switch the timeline to a Team A developer, then a Team B developer: "Red is cut short by a CI
   alert, green is real flow."
4. Click Team A, then Last 5 days, to show filters and loading states.

## 7. API quality (45 s)

Show `/docs`, then the 503 handling: "Stop ClickHouse and the API returns a clean 503 instead of a
stack trace. The API uses a read-only database user and parameterized queries, so inputs cannot
inject SQL." Mention the 11 tests.

## Likely questions

- **Is the data real?** No, it is synthetic with a deliberately planted pattern. The pipeline is what
  is being demonstrated; with real exports the same code would measure real teams.
- **Why ClickHouse?** Columnar storage and sort-key pruning make time-series aggregation over
  millions of events fast.
- **Why Polars?** Fast, typed DataFrames with lazy and window functions that fit the session logic.
- **How is the tax defined?** Potential flow (CI alerts ignored) minus actual flow, divided by potential.
- **What would production need?** Real API connectors, Postgres for Airflow, auth on the API, and
  incremental loads.