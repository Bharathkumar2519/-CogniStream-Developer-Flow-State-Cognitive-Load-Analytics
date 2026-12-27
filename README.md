# CogniStream: Developer Flow-State & Cognitive Load Analytics

Engineering productivity is usually measured with "lines of code" or "tickets closed". Those numbers
show output but ignore the friction that blocks deep, focused work. CogniStream measures that
friction: it finds uninterrupted coding blocks and quantifies the **Context-Switching Tax**, the share
of potential flow time destroyed by poorly timed, automated CI/CD Slack alerts.

## Architecture

```mermaid
flowchart LR
    A["Mock developer APIs<br/>GitHub / Slack / IDE / Jira<br/>FastAPI :8001"] -->|extract| B["Airflow DAG<br/>daily + catchup"]
    B -->|landing JSON| C["Polars<br/>clean, dedupe, type"]
    C -->|idempotent load| D[("ClickHouse<br/>MergeTree event tables")]
    D --> E["Polars flow logic<br/>sessions, blocks, tax"]
    E -->|flow_blocks, flow_daily| D
    D -->|read-only user| F["FastAPI :8000<br/>validate, cache, gzip"]
    F --> G["React + Tremor dashboard<br/>:5173"]
```

Airflow task graph, per day:

```
extract_github -> load_github --\
extract_slack  -> load_slack  ---\
extract_ide    -> load_ide    ----> compute_flow
extract_jira   -> load_jira   ---/
```

## Stack

| Layer | Tech |
|---|---|
| Orchestration | Apache Airflow 2.10 |
| OLAP store | ClickHouse 24.8 (MergeTree, monthly partitions, `ORDER BY (team, developer, ts)`) |
| Processing | Python + Polars |
| API | FastAPI (parameterized queries, read-only DB user, 30 s cache, gzip, timing header) |
| Dashboard | React + Vite + Tremor.js + Tailwind 3 |
| Runtime | Docker Compose |

## How flow is measured

1. **Coding session:** consecutive IDE heartbeats (one per 5 minutes). A gap over 10 minutes ends the session.
2. **Interruption:** any Slack event (CI bot or human) that lands inside a session splits it.
3. **Flow block:** an uninterrupted block of 90+ minutes.
4. **Context-Switching Tax** = (potential flow minutes - actual flow minutes) / potential flow minutes,
   where *potential* is recomputed ignoring CI-bot alerts. It answers: "how much of the flow we could
   have had did automated alerts destroy?"

## Quick start

Prerequisites: Docker Desktop, Python 3.11+, Node 18+.

```powershell
git clone <this repo>
cd <repo folder>

# 1. Generate mock data (14 days, 2 teams x 5 developers)
python -m venv .venv
.venv\Scripts\activate
python generator\generate.py

# 2. Start ClickHouse, Airflow, mock APIs and the API
docker compose up -d

# 3. Create tables and the read-only API user
Get-Content clickhouse\init.sql  -Raw | docker exec -i cs-clickhouse clickhouse-client -u cs --password cs_pass --multiquery
Get-Content clickhouse\flow.sql  -Raw | docker exec -i cs-clickhouse clickhouse-client -u cs --password cs_pass --multiquery
Get-Content clickhouse\users.sql -Raw | docker exec -i cs-clickhouse clickhouse-client -u cs --password cs_pass --multiquery

# 4. Run the pipeline: set START_DATE in airflow/dags/cognistream_ingest.py to the earliest
#    folder name in data/raw, then unpause the DAG (it backfills one run per day)
docker exec cs-airflow airflow dags unpause cognistream_ingest

# 5. Dashboard
cd dashboard
npm install --legacy-peer-deps
npm run dev
```

Open:

- Dashboard: http://localhost:5173
- Airflow: http://localhost:8080 (user `admin`; password: `docker exec cs-airflow cat /opt/airflow/standalone_admin_password.txt`)
- API docs: http://localhost:8000/docs

## API

| Endpoint | Purpose |
|---|---|
| `GET /metrics/summary?start&end` | KPI totals and per-team breakdown |
| `GET /metrics/daily-ci?start&end` | Daily CI/CD interruptions per team |
| `GET /flow/tax-by-team?start&end` | Flow %, potential flow, tax % per team |
| `GET /flow/daily?start&end` | Daily flow % per team |
| `GET /flow/triggers?start&end` | What ended flow blocks (CI bot vs human) |
| `GET /flow/timeline?date&developer` | One developer's blocks for a day |
| `GET /flow/options` | Available dates and developers |
| `GET /health`, `GET /health/db` | Liveness and database check |

Dates are validated (`422` on bad input), failures return a clean `503`, and every response carries an
`X-Process-Time-ms` header.

## Tests

```powershell
cd api
$env:CH_HOST = "localhost"
pip install pytest httpx fastapi clickhouse-connect
python -m pytest -q
```

## Results (synthetic data)

| | Team A | Team B |
|---|---|---|
| CI/CD alerts | 650 | 120 |
| Flow % of coding time (all days) | 12.5% | 41.7% |
| Context-Switching Tax | 77.7% | 21.8% |

Both teams code for about the same hours and commit about the same amount. The difference is how
often automated alerts interrupt them.

## Project layout

```
airflow/dags/       DAG: extract -> load -> compute_flow
pipeline/           extract, transform (Polars), load, flow, blocks, flow_load
clickhouse/         init.sql, flow.sql, users.sql, metrics.sql, tax.sql
mock_api/           FastAPI service standing in for GitHub/Slack/IDE/Jira
generator/          mock event generator
api/                FastAPI app, middleware, tests
dashboard/          React + Tremor frontend
docker-compose.yml
```

## Limitations

- **Data is synthetic.** The generator deliberately gives Team A frequent CI alerts and Team B batched
  ones. The pipeline detects that effect; it does not prove it exists in real teams.
- The tax is a counterfactual estimate. Some CI alerts are genuinely necessary, so it is an upper bound
  on what better alert policy could recover.
- Thresholds (10 min idle gap, 90 min flow) are configurable constants in `pipeline/flow.py`.
- Airflow runs in `standalone` mode with SQLite, for development only. Production would use Postgres
  and the Celery or Kubernetes executor.
- All times are UTC.

## Screenshots

![Airflow graph](docs/screenshots/airflow-graph.png)
![Dashboard overview](docs/screenshots/dashboard-overview.png)
![Flow timeline](docs/screenshots/flow-timeline.png)
![ClickHouse proof](docs/screenshots/clickhouse-proof.png)
![Context-Switching Tax](docs/screenshots/dashboard-tax.png)

## Troubleshooting

- **Docker cannot pull images / `no such host`:** DNS issue. In Docker Desktop, open Settings, then
  Docker Engine, and add `"dns": ["8.8.8.8", "1.1.1.1"]`, then Apply & restart.
- **`npm run dev` says missing script:** run it from inside `dashboard/`.
- **Dashboard shows a 503:** check `docker logs cs-api --since 5m` for the ClickHouse error code.