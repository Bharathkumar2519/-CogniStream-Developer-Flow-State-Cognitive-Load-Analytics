-- 1) Overall KPIs (the 4 dashboard cards)
SELECT
    (SELECT countIf(type = 'commit') FROM cognistream.github_events)       AS total_commits,
    (SELECT round(count() * 5 / 60, 1) FROM cognistream.ide_events)        AS ide_hours,
    (SELECT countIf(source = 'ci_bot') FROM cognistream.slack_events)      AS ci_interruptions,
    (SELECT countIf(type = 'ticket_closed') FROM cognistream.jira_events)  AS tickets_closed;

-- 2) KPIs by team
SELECT team, commits, ide_hours, ci_alerts, human_msgs, tickets
FROM (SELECT team, countIf(type = 'commit') AS commits
      FROM cognistream.github_events GROUP BY team) g
JOIN (SELECT team, round(count() * 5 / 60, 1) AS ide_hours
      FROM cognistream.ide_events GROUP BY team) i USING (team)
JOIN (SELECT team, countIf(source = 'ci_bot') AS ci_alerts, countIf(source = 'human') AS human_msgs
      FROM cognistream.slack_events GROUP BY team) s USING (team)
JOIN (SELECT team, countIf(type = 'ticket_closed') AS tickets
      FROM cognistream.jira_events GROUP BY team) j USING (team)
ORDER BY team;

-- 3) Daily CI/CD interruptions per team (for the trend chart later)
SELECT toDate(ts) AS day, team, countIf(source = 'ci_bot') AS ci_alerts
FROM cognistream.slack_events
GROUP BY day, team
ORDER BY day, team;