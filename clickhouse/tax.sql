SELECT
    team,
    c_min AS coding_min,
    f_min AS flow_min,
    p_min AS potential_flow_min,
    round(100 * f_min / c_min, 1) AS flow_pct,
    round(100 * (toInt64(p_min) - toInt64(f_min)) / p_min, 1) AS context_switching_tax_pct,
    cib AS ci_breaks
FROM (
    SELECT team, sum(coding_min) AS c_min, sum(flow_min) AS f_min,
           sum(potential_flow_min) AS p_min, sum(ci_breaks) AS cib
    FROM cognistream.flow_daily
    GROUP BY team
)
ORDER BY team;