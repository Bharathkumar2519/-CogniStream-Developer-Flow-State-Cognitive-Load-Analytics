import sys
from datetime import timedelta

import polars as pl

from pipeline.flow import (
    FLOW_MIN, HEARTBEAT_MIN, compute_sessions, fetch_ide, get_client,
)

KEYS = ["developer", "team", "session_id"]

BLOCK_SCHEMA = {
    "developer": pl.Utf8,
    "team": pl.Utf8,
    "session_id": pl.Int32,
    "block_start": pl.Datetime("us", "UTC"),
    "block_end": pl.Datetime("us", "UTC"),
    "duration_min": pl.Int64,
    "started_by": pl.Utf8,   # start | ci_bot | human
    "ended_by": pl.Utf8,     # end | ci_bot | human
    "is_flow": pl.Boolean,
    "day": pl.Date,
}


def fetch_slack(date: str) -> pl.DataFrame:
    r = get_client().query(
        "SELECT developer, ts, source, type FROM slack_events "
        f"WHERE toDate(ts) = '{date}' ORDER BY developer, ts"
    )
    if not r.result_rows:
        return pl.DataFrame(schema={"developer": pl.Utf8, "ts": pl.Datetime("us", "UTC"),
                                    "source": pl.Utf8, "type": pl.Utf8})
    return pl.DataFrame(r.result_rows, schema=r.column_names, orient="row").with_columns(
        pl.col("ts").dt.replace_time_zone("UTC")
    )


def compute_blocks(sessions: pl.DataFrame, slack: pl.DataFrame) -> pl.DataFrame:
    if sessions.height == 0:
        return pl.DataFrame(schema=BLOCK_SCHEMA)

    pad = timedelta(minutes=HEARTBEAT_MIN)
    base = sessions.select(KEYS + ["start_ts", "end_ts"])

    # interruptions that land inside a coding session
    inside = (
        base.join(slack.select(["developer", "ts", "source"]), on="developer", how="inner")
        .filter((pl.col("ts") >= pl.col("start_ts")) & (pl.col("ts") < pl.col("end_ts") + pad))
        .select(KEYS + ["ts", pl.col("source").alias("kind")])
        .with_columns(pl.lit(1).alias("ord"))
    )
    starts = base.select(KEYS + [pl.col("start_ts").alias("ts"),
                                 pl.lit("start").alias("kind"), pl.lit(0).alias("ord")])
    ends = base.select(KEYS + [(pl.col("end_ts") + pad).alias("ts"),
                               pl.lit("end").alias("kind"), pl.lit(2).alias("ord")])

    pts = pl.concat([starts, inside, ends]).sort(KEYS + ["ts", "ord"])

    return (
        pts.with_columns(
            pl.col("ts").shift(-1).over(KEYS).alias("block_end"),
            pl.col("kind").shift(-1).over(KEYS).alias("ended_by"),
        )
        .filter(pl.col("block_end").is_not_null())
        .rename({"ts": "block_start", "kind": "started_by"})
        .with_columns(
            (pl.col("block_end") - pl.col("block_start")).dt.total_minutes().alias("duration_min")
        )
        .filter(pl.col("duration_min") > 0)
        .with_columns(
            (pl.col("duration_min") >= FLOW_MIN).alias("is_flow"),
            pl.col("block_start").dt.date().alias("day"),
        )
        .select(list(BLOCK_SCHEMA.keys()))
    )


def summarize(blocks: pl.DataFrame) -> pl.DataFrame:
    return (
        blocks.group_by("team")
        .agg(
            coding_min=pl.col("duration_min").sum(),
            flow_min=pl.col("duration_min").filter(pl.col("is_flow")).sum(),
            blocks=pl.len(),
            flow_blocks=pl.col("is_flow").sum(),
            ci_breaks=(pl.col("ended_by") == "ci_bot").sum(),
            human_breaks=(pl.col("ended_by") == "human").sum(),
        )
        .with_columns((pl.col("flow_min") / pl.col("coding_min") * 100).round(1).alias("flow_pct"))
        .sort("team")
    )


if __name__ == "__main__":
    pl.Config.set_tbl_cols(-1)
    pl.Config.set_tbl_width_chars(200)

    date = sys.argv[1] if len(sys.argv) > 1 else "2026-12-09"
    dev = sys.argv[2] if len(sys.argv) > 2 else "alice"

    sessions = compute_sessions(fetch_ide(date))
    blocks = compute_blocks(sessions, fetch_slack(date))

    print(f"{date}: {sessions.height} sessions -> {blocks.height} blocks")
    print("minutes check (must match):", blocks["duration_min"].sum(), sessions["duration_min"].sum())
    print(summarize(blocks))
    print(f"\n{dev}'s blocks:")
    print(blocks.filter(pl.col("developer") == dev)
          .select(["block_start", "block_end", "duration_min", "started_by", "ended_by", "is_flow"]))