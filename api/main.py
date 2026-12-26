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


def q(sql: str, params: dict | None = None):
    client = clickhouse_connect.get_client(
        host="clickhouse", port=8123,
        username="cs", password="cs_pass", database="cognistream",
    )
    r = client.query(sql, parameters=params)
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


# ---------- Week 3: flow state / context-switching tax ----------

@app.get("/flow/tax-by-team")
def tax_by_team():
    return q("""
        SELECT
            team,
            c_min AS coding_min,
            f_min AS flow_min,
            p_min AS potential_flow_min,
            round(100 * f_min / nullIf(c_min, 0), 1) AS flow_pct,
            round(100 * (toInt64(p_min) - toInt64(f_min)) / nullIf(p_min, 0), 1) AS tax_pct,
            fb AS flow_blocks,
            cib AS ci_breaks,
            hb AS human_breaks
        FROM (
            SELECT
                team,
                sum(coding_min)         AS c_min,
                sum(flow_min)           AS f_min,
                sum(potential_flow_min) AS p_min,
                sum(flow_blocks)        AS fb,
                sum(ci_breaks)          AS cib,
                sum(human_breaks)       AS hb
            FROM flow_daily
            GROUP BY team
        )
        ORDER BY team
    """)

@app.get("/flow/daily")
def flow_daily():
    return q("""
        SELECT
            toString(day) AS day,
            team,
            round(100 * flow_min / nullIf(coding_min, 0), 1) AS flow_pct,
            round(100 * (toInt64(potential_flow_min) - toInt64(flow_min))
                  / nullIf(potential_flow_min, 0), 1)        AS tax_pct
        FROM flow_daily
        ORDER BY day, team
    """)


@app.get("/flow/triggers")
def flow_triggers():
    return q("""
        SELECT team, ended_by AS cause, count() AS n
        FROM flow_blocks
        WHERE ended_by IN ('ci_bot', 'human')
        GROUP BY team, ended_by
        ORDER BY team, cause
    """)


@app.get("/flow/options")
def flow_options():
    dates = [r["day"] for r in q(
        "SELECT DISTINCT toString(day) AS day FROM flow_blocks ORDER BY day")]
    devs = q("SELECT DISTINCT developer, team FROM flow_blocks ORDER BY team, developer")
    return {"dates": dates, "developers": devs}


@app.get("/flow/timeline")
def flow_timeline(date: str, developer: str):
    return q("""
        SELECT
            formatDateTime(block_start, '%H:%i') AS start_time,
            formatDateTime(block_end, '%H:%i')   AS end_time,
            toHour(block_start) * 60 + toMinute(block_start) AS start_min,
            toHour(block_end) * 60 + toMinute(block_end)     AS end_min,
            duration_min, started_by, ended_by, is_flow
        FROM flow_blocks
        WHERE day = {d:Date} AND developer = {dev:String}
        ORDER BY block_start
    """, {"d": date, "dev": developer})