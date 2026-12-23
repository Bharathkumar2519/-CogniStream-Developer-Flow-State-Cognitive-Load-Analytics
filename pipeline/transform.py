import json
from pathlib import Path
import polars as pl

LANDING = Path("/opt/airflow/data/landing")

COLUMNS = {
    "ide":    ["developer", "team", "ts", "event", "file", "keystrokes"],
    "slack":  ["developer", "team", "ts", "source", "channel", "type"],
    "github": ["developer", "team", "ts", "type", "repo", "lines_changed"],
    "jira":   ["developer", "team", "ts", "type", "ticket"],
}
INT_COLS = {"keystrokes", "lines_changed"}


def _schema(source: str) -> dict:
    s = {c: pl.Utf8 for c in COLUMNS[source]}
    for c in INT_COLS & set(s):
        s[c] = pl.Int64
    s["ts"] = pl.Datetime("us", "UTC")
    return s


def transform(source: str, date: str) -> pl.DataFrame:
    path = LANDING / source / f"{date}.json"
    rows = json.loads(path.read_text()) if path.exists() else []
    cols = COLUMNS[source]

    if not rows:
        return pl.DataFrame(schema=_schema(source))

    df = pl.DataFrame(rows)

    # make sure every expected column exists
    for c in cols:
        if c not in df.columns:
            df = df.with_columns(pl.lit(None).alias(c))
    df = df.select(cols)

    df = (
        df.with_columns(
            pl.col("developer").cast(pl.Utf8).str.strip_chars().str.to_lowercase(),
            pl.col("team").cast(pl.Utf8).str.strip_chars().str.to_lowercase(),
            pl.col("ts").cast(pl.Utf8).str.to_datetime(time_zone="UTC", strict=False),
        )
        .drop_nulls(["developer", "team", "ts"])
        .unique(maintain_order=True)
        .sort("ts")
    )

    for c in INT_COLS & set(cols):
        df = df.with_columns(pl.col(c).cast(pl.Int64, strict=False).fill_null(0).clip(lower_bound=0))

    for c in cols:
        if c not in INT_COLS and c != "ts":
            df = df.with_columns(pl.col(c).cast(pl.Utf8).fill_null(""))

    return df