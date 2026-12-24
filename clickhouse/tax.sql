SELECT
    team,
    sum(coding_min)                                   AS coding_min,
    sum(flow_min)                                     AS flow_min,
    sum(potential_flow_min)                           AS potential_flow_min,
    round(100 * sum(flow_min) / sum(coding_min), 1)   AS flow_pct,
    round(100 * (sum(potential_flow_min) - sum(flow_min)) / sum(potential_flow_min), 1)
                                                      AS context_switching_tax_pct,
    sum(ci_breaks)                                    AS ci_breaks
FROM cognistream.flow_daily
GROUP BY team
ORDER BY team;