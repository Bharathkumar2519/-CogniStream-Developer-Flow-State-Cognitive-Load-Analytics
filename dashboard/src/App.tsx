import { useEffect, useState } from "react";
import { Card, Metric, Text, Grid, Title, BarChart, LineChart } from "@tremor/react";
import Friction from "./Friction";

const API = "http://localhost:8000";

type Overall = { total_commits: number; ide_hours: number; ci_interruptions: number; tickets_closed: number };
type TeamRow = { team: string; commits: number; ide_hours: number; ci_alerts: number; human_msgs: number; tickets: number };
type Summary = { overall: Overall; by_team: TeamRow[] };
type DailyRow = { day: string; team: string; ci_alerts: number };

export default function App() {
  const [summary, setSummary] = useState<Summary | null>(null);
  const [daily, setDaily] = useState<DailyRow[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    Promise.all([
      fetch(`${API}/metrics/summary`).then((r) => r.json()),
      fetch(`${API}/metrics/daily-ci`).then((r) => r.json()),
    ])
      .then(([s, d]) => { setSummary(s); setDaily(d); })
      .catch((e) => setError(String(e)));
  }, []);

  if (error) return <div className="p-8 text-red-600">API error: {error}</div>;
  if (!summary) return <div className="p-8">Loading…</div>;

  const o = summary.overall;
  const kpis = [
    { label: "Total Commits", value: o.total_commits.toLocaleString() },
    { label: "Hours in IDE", value: o.ide_hours.toLocaleString() },
    { label: "CI/CD Slack Interruptions", value: o.ci_interruptions.toLocaleString() },
    { label: "Tickets Closed", value: o.tickets_closed.toLocaleString() },
  ];

  const trend = Object.values(
    daily.reduce<Record<string, Record<string, string | number>>>((acc, r) => {
      acc[r.day] ??= { day: r.day };
      acc[r.day][r.team] = r.ci_alerts;
      return acc;
    }, {})
  );

  return (
    <div className="p-8 bg-gray-50 min-h-screen">
      <Title className="mb-6">CogniStream</Title>
      <Grid numItemsSm={2} numItemsLg={4} className="gap-4">
        {kpis.map((k) => (
          <Card key={k.label}>
            <Text>{k.label}</Text>
            <Metric>{k.value}</Metric>
          </Card>
        ))}
      </Grid>

      <Grid numItemsLg={2} className="gap-4 mt-6">
        <Card>
          <Title>CI/CD interruptions by team</Title>
          <BarChart data={summary.by_team} index="team" categories={["ci_alerts"]} />
        </Card>
        <Card>
          <Title>Daily CI/CD interruptions</Title>
          <LineChart data={trend} index="day" categories={["team_a", "team_b"]} />
        </Card>
      </Grid>

      <Friction />
    </div>
  );
}