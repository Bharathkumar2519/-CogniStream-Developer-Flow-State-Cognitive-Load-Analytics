import clickhouse_connect
import polars as pl

TABLES = {
    "ide": "ide_events",
    "slack": "slack_events",
    "github": "github_events",
    "jira": "jira_events",
}


def get_client():
    return clickhouse_connect.get_client(
        host="clickhouse", port=8123,
        username="cs", password="cs_pass",
        database="cognistream",
    )


def load(source: str, date: str, df: pl.DataFrame) -> int:
    table = TABLES[source]
    client = get_client()

    # idempotent: wipe that day's rows, then insert fresh
    client.command(
        f"ALTER TABLE {table} DELETE WHERE toDate(ts) = '{date}' "
        f"SETTINGS mutations_sync = 2"
    )

    if df.height == 0:
        print(f"{source} {date}: 0 rows (nothing to load)")
        return 0

    client.insert(table, df.rows(), column_names=df.columns)
    print(f"{source} {date}: loaded {df.height} rows into {table}")
    return df.height