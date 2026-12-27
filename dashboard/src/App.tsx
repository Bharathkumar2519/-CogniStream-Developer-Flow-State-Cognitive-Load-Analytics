import { useEffect, useState } from "react";
import { Card, Metric, Text, Grid, Title, BarChart, LineChart } from "@tremor/react";
import Friction from "./Friction";

const API = "http://localhost:8000";

type TeamRow = {
  team: string; commits: number; ide_hours: number;
  ci_alerts: number; human_msgs: number; tickets: number;
};
type Summary = { by_team: TeamRow[] };
type DailyRow = { day: string; team: string; ci_alerts: number };

const sum = (rows: TeamRow[], k: keyof TeamRow) =>
  rows.reduce((a, r) => a + (r[k] as number), 0);

function Skeleton({ h = "h-24" }: { h?: string }) {
  return <div className={`${h} animate-pulse rounded-lg bg-gray-200`} />;
}

export default function App() {
  const [allDates, setAllDates] = useState<string[]>([]);
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [team, setTeam] = useState("all");
  const [summary, setSummary] = useState<Summary | null>(null);
  const [daily, setDaily] = useState<DailyRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const min = allDates[0] ?? "";
  const max = allDates[allDates.length - 1] ?? "";
  const invalid = !!start && !!end && start > end;

  useEffect(() => {
    fetch(`${API}/flow/options`)
      .then((r) => r.json())
      .then((o: { dates: string[] }) => {
        if (!o.dates.length) return;
        setAllDates(o.dates);
        setStart(o.dates[0]);
        setEnd(o.dates[o.dates.length - 1]);
      })
      .catch((e) => setError(String(e)));
  }, []);

  useEffect(() => {
    if (!start || !end || invalid) return;
    setLoading(true);
    const qs = `start=${start}&end=${end}`;
    Promise.all([
      fetch(`${API}/metrics/summary?${qs}`).then((r) => r.json()),
      fetch(`${API}/metrics/daily-ci?${qs}`).then((r) => r.json()),
    ])
      .then(([s, d]) => { setSummary(s); setDaily(d); setError(""); })
      .catch((e) => setError(String(e)))
      .finally(() => setLoading(false));
  }, [start, end, invalid]);

  const rows = (summary?.by_team ?? []).filter((r) => team === "all" || r.team === team);
  const teamCats = ["team_a", "team_b"].filter((t) => team === "all" || t === team);

  const kpis = [
    { label: "Total Commits", value: sum(rows, "commits").toLocaleString() },
    { label: "Hours in IDE", value: (Math.round(sum(rows, "ide_hours") * 10) / 10).toLocaleString() },
    { label: "CI/CD Slack Interruptions", value: sum(rows, "ci_alerts").toLocaleString() },
    { label: "Tickets Closed", value: sum(rows, "tickets").toLocaleString() },
  ];

  const trend = Object.values(
    daily
      .filter((r) => team === "all" || r.team === team)
      .reduce<Record<string, Record<string, string | number>>>((acc, r) => {
        acc[r.day] ??= { day: r.day };
        acc[r.day][r.team] = r.ci_alerts;
        return acc;
      }, {})
  );

  const preset = (n: number | "all") => {
    if (!allDates.length) return;
    setEnd(max);
    setStart(n === "all" ? min : allDates[Math.max(0, allDates.length - n)]);
  };

  const pill = (active: boolean) =>
    `rounded-full px-3 py-1 text-sm border ${
      active ? "bg-blue-600 text-white border-blue-600" : "bg-white text-gray-700 border-gray-300 hover:bg-gray-100"
    }`;

  return (
    <div className="min-h-screen bg-gray-50">
      <div className="sticky top-0 z-10 border-b border-gray-200 bg-gray-50/90 backdrop-blur">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center gap-4 px-8 py-3">
          <div className="mr-auto">
            <div className="text-lg font-semibold text-gray-900">CogniStream</div>
            <div className="text-xs text-gray-500">Developer flow-state &amp; cognitive load analytics</div>
          </div>

          <div className="flex gap-2">
            {[["all", "All teams"], ["team_a", "Team A"], ["team_b", "Team B"]].map(([v, l]) => (
              <button key={v} className={pill(team === v)} onClick={() => setTeam(v)}>{l}</button>
            ))}
          </div>

          <div className="flex items-center gap-2 text-sm">
            <input type="date" value={start} min={min} max={max}
                   onChange={(e) => setStart(e.target.value)}
                   className="rounded border border-gray-300 bg-white p-1.5" />
            <span className="text-gray-500">to</span>
            <input type="date" value={end} min={min} max={max}
                   onChange={(e) => setEnd(e.target.value)}
                   className="rounded border border-gray-300 bg-white p-1.5" />
          </div>

          <div className="flex gap-2">
            <button className={pill(false)} onClick={() => preset(5)}>Last 5 days</button>
            <button className={pill(false)} onClick={() => preset("all")}>All</button>
          </div>
        </div>
      </div>

      <div className="mx-auto max-w-7xl px-8 py-6">
        {invalid && <div className="mb-4 text-red-600">Start date must be on or before the end date.</div>}
        {error && <div className="mb-4 text-red-600">API error: {error}</div>}

        <Title className="mb-3">Activity overview</Title>
        {!summary ? (
          <Grid numItemsSm={2} numItemsLg={4} className="gap-4">
            {[0, 1, 2, 3].map((i) => <Skeleton key={i} />)}
          </Grid>
        ) : (
          <div className={loading ? "opacity-50 transition-opacity" : "transition-opacity"}>
            <Grid numItemsSm={2} numItemsLg={4} className="gap-4">
              {kpis.map((k) => (
                <Card key={k.label}>
                  <Text>{k.label}</Text>
                  <Metric>{k.value}</Metric>
                </Card>
              ))}
            </Grid>

            <Grid numItemsLg={2} className="mt-6 gap-4">
              <Card>
                <Title>CI/CD interruptions by team</Title>
                <BarChart data={rows} index="team" categories={["ci_alerts"]} />
              </Card>
              <Card>
                <Title>Daily CI/CD interruptions</Title>
                <LineChart data={trend} index="day" categories={teamCats} />
              </Card>
            </Grid>
          </div>
        )}

        {start && end && !invalid && <Friction start={start} end={end} team={team} />}
      </div>
    </div>
  );
}
