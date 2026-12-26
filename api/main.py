import logging
import os
import time
from datetime import date as _date

import clickhouse_connect
from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from perf import install

log = logging.getLogger("cognistream.api")

# ---------- config (env vars, with dev defaults) ----------
CH = dict(
    host=os.getenv("CH_HOST", "clickhouse"),
    port=int(os.getenv("CH_PORT", "8123")),
    username=os.getenv("CH_USER", "cs_ro"),
    password=os.getenv("CH_PASSWORD", "cs_ro_pass"),
    database=os.getenv("CH_DATABASE", "cognistream"),
)
CACHE_TTL = int(os.getenv("CACHE_TTL", "30"))
ORIGINS = [
    o.strip()
    for o in os.getenv(
        "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    ).split(",")
]

app = FastAPI(title="CogniStream API")
install(app)
app.add_middleware(
    CORSMiddleware,
    allow_origins=ORIGINS,
    allow_methods=["GET"],
    allow_headers=["Content-Type"],
)

# ---------- query helper: parameterized, cached, safe errors ----------
_cache: dict = {}


def q(sql: str, params: dict | None = None, cache: bool = True):
    key = (sql, tuple(sorted((params or {}).items())))
    if cache:
        hit = _cache.get(key)
        if hit and time.monotonic() - hit[0] < CACHE_TTL:
            return hit[1]
    try:
        client = clickhouse_connect.get_client(**CH)
        r = client.query(sql, parameters=params)
        rows = [dict(zip(r.column_names, row)) for row in r.result_rows]
    except Exception:
        log.exception("ClickHouse query failed")  # details stay in the server log
        raise HTTPException(status_code=503, detail="Data store unavailable, try again shortly")
    if cache:
        if len(_cache) > 256:
            _cache.clear()
        _cache[key] = (time.monotonic(), rows)
    return rows


# ---------- input validation ----------
DATE_RE = r"^\d{4}-\d{2}-\d{2}$"


def valid_date(s: str) -> str:
    try:
        _date.fromisoformat(s)
    except ValueError:
        raise HTTPException(status_code=422, detail="date must be a real date in YYYY-MM-DD format")
    return s


def date_range(
    start: str = Query("1970-01-01", pattern=DATE_RE),
    end: str = Query("2100-01-01", pattern=DATE_RE),
) -> dict:
    valid_date(start)
    valid_date(end)
    if start > end:
        raise HTTPException(status_code=422, detail="start must be on or before end")
    return {"s": start, "e": end}


# ---------- health ----------
@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/health/db")
def health_db():
    q("SELECT 1 AS ok", cache=False)
    return {"status": "ok"}


# ---------- Week 2: base metrics ----------
@app.get("/metrics/summary")
def summary(r: dict = Depends(date_range)):
    overall = q("""
        SELECT
            (SELECT countIf(type = 'commit') FROM github_events
              WHERE toDate(ts) BETWEEN {s:Date} AND {e:Date})       AS total_commits,
            (SELECT round(count() * 5 / 60, 1) FROM ide_events
              WHERE toDate(ts) BETWEEN {s:Date} AND {e:Date})       AS ide_hours,
            (SELECT countIf(source = 'ci_bot') FROM slack_events
              WHERE toDate(ts) BETWEEN {s:Date} AND {e:Date})       AS ci_interruptions,
            (SELECT countIf(type = 'ticket_closed') FROM jira_events
              WHERE toDate(ts) BETWEEN {s:Date} AND {e:Date})       AS tickets_closed
    """, r)[0]
    by_team = q("""
        SELECT team, commits, ide_hours, ci_alerts, human_msgs, tickets
        FROM (SELECT team, countIf(type = 'commit') AS commits
              FROM github_events
              WHERE toDate(ts) BETWEEN {s:Date} AND {e:Date} GROUP BY team) g
        JOIN (SELECT team, round(count() * 5 / 60, 1) AS ide_hours
              FROM ide_events
              WHERE toDate(ts) BETWEEN {s:Date} AND {e:Date} GROUP BY team) i USING (team)
        JOIN (SELECT team, countIf(source = 'ci_bot') AS ci_alerts,
                     countIf(source = 'human') AS human_msgs
              FROM slack_events
              WHERE toDate(ts) BETWEEN {s:Date} AND {e:Date} GROUP BY team) s USING (team)
        JOIN (SELECT team, countIf(type = 'ticket_closed') AS tickets
              FROM jira_events
              WHERE toDate(ts) BETWEEN {s:Date} AND {e:Date} GROUP BY team) j USING (team)
        ORDER BY team
    """, r)
    return {"overall": overall, "by_team": by_team}


@app.get("/metrics/daily-ci")
def daily_ci(r: dict = Depends(date_range)):
    return q("""
        SELECT toString(toDate(ts)) AS day, team, countIf(source = 'ci_bot') AS ci_alerts
        FROM slack_events
        WHERE toDate(ts) BETWEEN {s:Date} AND {e:Date}
        GROUP BY day, team
        ORDER BY day, team
    """, r)


# ---------- Week 3: flow state / context-switching tax ----------
@app.get("/flow/tax-by-team")
def tax_by_team(r: dict = Depends(date_range)):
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
            WHERE day BETWEEN {s:Date} AND {e:Date}
            GROUP BY team
        )
        ORDER BY team
    """, r)


@app.get("/flow/daily")
def flow_daily(r: dict = Depends(date_range)):
    return q("""
        SELECT
            toString(day) AS day,
            team,
            round(100 * flow_min / nullIf(coding_min, 0), 1) AS flow_pct,
            round(100 * (toInt64(potential_flow_min) - toInt64(flow_min))
                  / nullIf(potential_flow_min, 0), 1)        AS tax_pct
        FROM (
            SELECT day, team, coding_min, flow_min, potential_flow_min
            FROM flow_daily
            WHERE day BETWEEN {s:Date} AND {e:Date}
        )
        ORDER BY day, team
    """, r)


@app.get("/flow/triggers")
def flow_triggers(r: dict = Depends(date_range)):
    return q("""
        SELECT team, ended_by AS cause, count() AS n
        FROM flow_blocks
        WHERE ended_by IN ('ci_bot', 'human')
          AND day BETWEEN {s:Date} AND {e:Date}
        GROUP BY team, ended_by
        ORDER BY team, cause
    """, r)


@app.get("/flow/options")
def flow_options():
    dates = [r["day"] for r in q(
        "SELECT DISTINCT toString(day) AS day FROM flow_blocks ORDER BY day")]
    devs = q("SELECT DISTINCT developer, team FROM flow_blocks ORDER BY team, developer")
    return {"dates": dates, "developers": devs}


@app.get("/flow/timeline")
def flow_timeline(
    date: str = Query(..., pattern=DATE_RE),
    developer: str = Query(..., pattern=r"^[a-z0-9_-]{1,32}$"),
):
    valid_date(date)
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
