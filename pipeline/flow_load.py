import sys

import polars as pl

from pipeline.blocks import compute_blocks, fetch_slack
from pipeline.flow import compute_sessions, fetch_ide, get_client


def daily_summary(blocks: pl.DataFrame, potential: pl.DataFrame) -> pl.DataFrame:
    actual = blocks.group_by(["team", "day"]).agg(
        coding_min=pl.col("duration_min").sum(),
        flow_min=pl.col("duration_min").filter(pl.col("is_flow")).sum(),
        blocks=pl.len(),
        flow_blocks=pl.col("is_flow").sum(),
        ci_breaks=(pl.col("ended_by") == "ci_bot").sum(),
        human_breaks=(pl.col("ended_by") == "human").sum(),
    )
    pot = potential.group_by(["team", "day"]).agg(
        potential_flow_min=pl.col("duration_min").filter(pl.col("is_flow")).sum()
    )
    return (
        actual.join(pot, on=["team", "day"], how="left")
        .with_columns(pl.col("potential_flow_min").fill_null(0))
        .sort(["team", "day"])
    )


def run_day(date: str) -> None:
    sessions = compute_sessions(fetch_ide(date))
    slack = fetch_slack(date)
    blocks = compute_blocks(sessions, slack)
    # counterfactual: pretend CI-bot alerts never happened
    potential = compute_blocks(sessions, slack.filter(pl.col("source") == "human"))

    client = get_client()
    for table in ("flow_blocks", "flow_daily"):  # idempotent: wipe the day first
        client.command(
            f"ALTER TABLE {table} DELETE WHERE day = '{date}' SETTINGS mutations_sync = 2"
        )

    if blocks.height == 0:
        print(f"{date}: no coding activity, nothing to load")
        return

    out = blocks.with_columns(pl.col("is_flow").cast(pl.UInt8))
    client.insert("flow_blocks", out.rows(), column_names=out.columns)

    daily = daily_summary(blocks, potential)
    client.insert("flow_daily", daily.rows(), column_names=daily.columns)
    print(f"{date}: {out.height} blocks, {daily.height} daily rows loaded")


if __name__ == "__main__":
    arg = sys.argv[1] if len(sys.argv) > 1 else "2026-12-09"
    if arg == "all":
        r = get_client().query(
            "SELECT DISTINCT toString(toDate(ts)) d FROM ide_events ORDER BY d"
        )
        for (d,) in r.result_rows:
            run_day(d)
    else:
        run_day(arg)