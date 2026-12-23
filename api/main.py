import clickhouse_connect
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="CogniStream API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def q(sql: str):
    client = clickhouse_connect.get_client(
        host="clickhouse", port=8123,
        username="cs", password="cs_pass", database="cognistream",
    )
    r = client.query(sql)
    return [dict(zip(r.column_names, row)) for row in r.result_rows]


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/metrics/summary")
def summary():
    overall = q("""
        SELECT
            (SELECT countIf(type = 'commit') FROM github_events)       AS total_commits,
            (SELECT round(count() * 5 / 60, 1) FROM ide_events)        AS ide_hours,
            (SELECT countIf(source = 'ci_bot') FROM slack_events)      AS ci_interruptions,
            (SELECT countIf(type = 'ticket_closed') FROM jira_events)  AS tickets_closed
    """)[0]
    by_team = q("""
        SELECT team, commits, ide_hours, ci_alerts, human_msgs, tickets
        FROM (SELECT team, countIf(type = 'commit') AS commits
              FROM github_events GROUP BY team) g
        JOIN (SELECT team, round(count() * 5 / 60, 1) AS ide_hours
              FROM ide_events GROUP BY team) i USING (team)
        JOIN (SELECT team, countIf(source = 'ci_bot') AS ci_alerts,
                     countIf(source = 'human') AS human_msgs
              FROM slack_events GROUP BY team) s USING (team)
        JOIN (SELECT team, countIf(type = 'ticket_closed') AS tickets
              FROM jira_events GROUP BY team) j USING (team)
        ORDER BY team
    """)
    return {"overall": overall, "by_team": by_team}


@app.get("/metrics/daily-ci")
def daily_ci():
    return q("""
        SELECT toString(toDate(ts)) AS day, team, countIf(source = 'ci_bot') AS ci_alerts
        FROM slack_events
        GROUP BY day, team
        ORDER BY day, team
    """)