import sys
from datetime import timedelta

import clickhouse_connect
import polars as pl

IDLE_GAP_MIN = 10    # gap between heartbeats that ends a coding session
HEARTBEAT_MIN = 5    # each heartbeat represents 5 minutes of activity
FLOW_MIN = 90        # sessions this long count as deep work (project spec: 90+ mins)

SESSION_SCHEMA = {
    "developer": pl.Utf8,
    "team": pl.Utf8,
    "session_id": pl.Int32,
    "start_ts": pl.Datetime("us", "UTC"),
    "end_ts": pl.Datetime("us", "UTC"),
    "heartbeats": pl.UInt32,
    "duration_min": pl.Int64,
    "is_deep_work": pl.Boolean,
    "day": pl.Date,
}


def get_client():
    return clickhouse_connect.get_client(
        host="clickhouse", port=8123,
        username="cs", password="cs_pass", database="cognistream",
    )


def fetch_ide(date: str) -> pl.DataFrame:
    r = get_client().query(
        "SELECT developer, team, ts FROM ide_events "
        f"WHERE toDate(ts) = '{date}' ORDER BY developer, ts"
    )
    if not r.result_rows:
        return pl.DataFrame(schema={"developer": pl.Utf8, "team": pl.Utf8,
                                    "ts": pl.Datetime("us", "UTC")})
    return pl.DataFrame(r.result_rows, schema=r.column_names, orient="row").with_columns(
        pl.col("ts").dt.replace_time_zone("UTC")
    )


def compute_sessions(ide: pl.DataFrame, idle_gap_min: int = IDLE_GAP_MIN) -> pl.DataFrame:
    if ide.height == 0:
        return pl.DataFrame(schema=SESSION_SCHEMA)

    gap = pl.col("ts").diff().over("developer")

    ide = (
        ide.sort(["developer", "ts"])
        .with_columns(
            (gap.is_null() | (gap > timedelta(minutes=idle_gap_min))).alias("new_session")
        )
        .with_columns(
            pl.col("new_session").cast(pl.Int32).cum_sum().over("developer").alias("session_id")
        )
    )

    return (
        ide.group_by(["developer", "team", "session_id"])
        .agg(
            pl.col("ts").min().alias("start_ts"),
            pl.col("ts").max().alias("end_ts"),
            pl.len().alias("heartbeats"),
        )
        .with_columns(
            ((pl.col("end_ts") - pl.col("start_ts")).dt.total_minutes() + HEARTBEAT_MIN)
            .alias("duration_min")
        )
        .with_columns(
            (pl.col("duration_min") >= FLOW_MIN).alias("is_deep_work"),
            pl.col("start_ts").dt.date().alias("day"),
        )
        .sort(["developer", "start_ts"])
    )


def summarize(s: pl.DataFrame) -> None:
    print(
        s.group_by("team")
        .agg(
            sessions=pl.len(),
            avg_min=pl.col("duration_min").mean().round(1),
            longest_min=pl.col("duration_min").max(),
            deep_work_sessions=pl.col("is_deep_work").sum(),
        )
        .sort("team")
    )


if __name__ == "__main__":
    date = sys.argv[1] if len(sys.argv) > 1 else "2026-12-09"
    sessions = compute_sessions(fetch_ide(date))
    print(f"{date}: {sessions.height} sessions")
    summarize(sessions)
    print(sessions.sort("duration_min", descending=True).head(5))