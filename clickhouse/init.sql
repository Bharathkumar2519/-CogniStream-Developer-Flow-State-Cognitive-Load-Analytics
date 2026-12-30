CREATE DATABASE IF NOT EXISTS cognistream;

CREATE TABLE IF NOT EXISTS cognistream.ide_events
(
    developer   LowCardinality(String),
    team        LowCardinality(String),
    ts          DateTime('UTC'),
    event       LowCardinality(String),
    file        String,
    keystrokes  UInt32
)
ENGINE = MergeTree
PARTITION BY toYYYYMM(ts)
ORDER BY (team, developer, ts);

CREATE TABLE IF NOT EXISTS cognistream.slack_events
(
    developer   LowCardinality(String),
    team        LowCardinality(String),
    ts          DateTime('UTC'),
    source      LowCardinality(String),
    channel     LowCardinality(String),
    type        LowCardinality(String)
)
ENGINE = MergeTree
PARTITION BY toYYYYMM(ts)
ORDER BY (team, developer, ts);

CREATE TABLE IF NOT EXISTS cognistream.github_events
(
    developer     LowCardinality(String),
    team          LowCardinality(String),
    ts            DateTime('UTC'),
    type          LowCardinality(String),
    repo          LowCardinality(String),
    lines_changed UInt32
)
ENGINE = MergeTree
PARTITION BY toYYYYMM(ts)
ORDER BY (team, developer, ts);

CREATE TABLE IF NOT EXISTS cognistream.jira_events
(
    developer   LowCardinality(String),
    team        LowCardinality(String),
    ts          DateTime('UTC'),
    type        LowCardinality(String),
    ticket      String
)
ENGINE = MergeTree
PARTITION BY toYYYYMM(ts)
ORDER BY (team, developer, ts);
