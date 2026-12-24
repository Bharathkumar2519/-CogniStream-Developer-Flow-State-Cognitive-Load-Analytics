CREATE TABLE IF NOT EXISTS cognistream.flow_blocks
(
    developer    LowCardinality(String),
    team         LowCardinality(String),
    session_id   Int32,
    block_start  DateTime('UTC'),
    block_end    DateTime('UTC'),
    duration_min UInt32,
    started_by   LowCardinality(String),
    ended_by     LowCardinality(String),
    is_flow      UInt8,
    day          Date
)
ENGINE = MergeTree
PARTITION BY toYYYYMM(day)
ORDER BY (team, developer, block_start);

CREATE TABLE IF NOT EXISTS cognistream.flow_daily
(
    day                Date,
    team               LowCardinality(String),
    coding_min         UInt32,
    flow_min           UInt32,
    potential_flow_min UInt32,
    blocks             UInt32,
    flow_blocks        UInt32,
    ci_breaks          UInt32,
    human_breaks       UInt32
)
ENGINE = MergeTree
PARTITION BY toYYYYMM(day)
ORDER BY (team, day);
