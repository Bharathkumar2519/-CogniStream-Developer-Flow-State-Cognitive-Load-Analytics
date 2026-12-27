import { useEffect, useMemo, useState } from "react";
import { Card, Metric, Text, Grid, Title, BarChart, LineChart } from "@tremor/react";

const API = "http://localhost:8000";

type TaxRow = {
  team: string; coding_min: number; flow_min: number; potential_flow_min: number;
  flow_pct: number | null; tax_pct: number | null;
  flow_blocks: number; ci_breaks: number; human_breaks: number;
};
type DailyRow = { day: string; team: string; flow_pct: number | null; tax_pct: number | null };
type CauseRow = { team: string; cause: string; n: number };
type Options = { dates: string[]; developers: { developer: string; team: string }[] };
type Block = {
  start_time: string; end_time: string; start_min: number; end_min: number;
  duration_min: number; started_by: string; ended_by: string; is_flow: number;
};

const get = <T,>(path: string): Promise<T> =>
  fetch(`${API}${path}`).then((r) => {
    if (!r.ok) throw new Error(`${path} -> ${r.status}`);
    return r.json();
  });

const pivot = (rows: DailyRow[], key: "flow_pct" | "tax_pct") =>
  Object.values(
    rows.reduce<Record<string, Record<string, string | number | null>>>((acc, r) => {
      acc[r.day] ??= { day: r.day };
      acc[r.day][r.team] = r[key];
      return acc;
    }, {})
  );

function Skeleton({ h = "h-40" }: { h?: string }) {
  return <div className={`${h} animate-pulse rounded-lg bg-gray-200`} />;
}

function Timeline({ blocks }: { blocks: Block[] }) {
  if (!blocks.length) return <Text>No coding activity for this day.</Text>;
  const min = Math.min(...blocks.map((b) => b.start_min));
  const max = Math.max(...blocks.map((b) => b.end_min));
  const span = max - min || 1;
  const color = (b: Block) =>
    b.is_flow ? "bg-emerald-500"
    : b.ended_by === "ci_bot" ? "bg-red-400"
    : b.ended_by === "human" ? "bg-amber-400"
    : "bg-gray-300";

  return (
    <div>
      <div className="relative h-14 w-full overflow-hidden rounded bg-gray-100">
        {blocks.map((b, i) => (
          <div
            key={i}
            title={`${b.start_time}-${b.end_time} UTC | ${b.duration_min} min | ended by ${b.ended_by}`}
            className={`absolute top-0 h-full border-r border-white ${color(b)}`}
            style={{
              left: `${((b.start_min - min) / span) * 100}%`,
              width: `${(b.duration_min / span) * 100}%`,
            }}
          />
        ))}
      </div>
      <div className="mt-2 flex justify-between text-xs text-gray-500">
        <span>{blocks[0].start_time} UTC</span>
        <span>{blocks[blocks.length - 1].end_time} UTC</span>
      </div>
      <div className="mt-3 flex flex-wrap gap-4 text-sm text-gray-600">
        <span><span className="mr-1 inline-block h-3 w-3 rounded bg-emerald-500" />Flow block (90+ min)</span>
        <span><span className="mr-1 inline-block h-3 w-3 rounded bg-red-400" />Cut short by CI/CD alert</span>
        <span><span className="mr-1 inline-block h-3 w-3 rounded bg-amber-400" />Cut short by human message</span>
        <span><span className="mr-1 inline-block h-3 w-3 rounded bg-gray-300" />End of session</span>
      </div>
    </div>
  );
}

type Props = { start: string; end: string; team: string };

export default function Friction({ start, end, team }: Props) {
  const [tax, setTax] = useState<TaxRow[]>([]);
  const [daily, setDaily] = useState<DailyRow[]>([]);
  const [causes, setCauses] = useState<CauseRow[]>([]);
  const [opts, setOpts] = useState<Options>({ dates: [], developers: [] });
  const [date, setDate] = useState("");
  const [dev, setDev] = useState("");
  const [blocks, setBlocks] = useState<Block[]>([]);
  const [loaded, setLoaded] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const qs = `start=${start}&end=${end}`;
  const shown = (t: string) => team === "all" || t === team;

  useEffect(() => {
    get<Options>("/flow/options").then(setOpts).catch((e) => setError(String(e)));
  }, []);

  useEffect(() => {
    setLoading(true);
    Promise.all([
      get<TaxRow[]>(`/flow/tax-by-team?${qs}`),
      get<DailyRow[]>(`/flow/daily?${qs}`),
      get<CauseRow[]>(`/flow/triggers?${qs}`),
    ])
      .then(([t, d, c]) => { setTax(t); setDaily(d); setCauses(c); setError(""); setLoaded(true); })
      .catch((e) => setError(String(e)))
      .finally(() => setLoading(false));
  }, [qs]);

  const devOptions = useMemo(
    () => opts.developers.filter((d) => team === "all" || d.team === team),
    [opts, team]
  );
  const dateOptions = useMemo(
    () => opts.dates.filter((d) => d >= start && d <= end),
    [opts, start, end]
  );

  // keep the dropdown selections valid when filters change
  useEffect(() => {
    if (devOptions.length && !devOptions.some((d) => d.developer === dev)) setDev(devOptions[0].developer);
  }, [devOptions, dev]);
  useEffect(() => {
    if (dateOptions.length && !dateOptions.includes(date)) setDate(dateOptions[dateOptions.length - 1]);
  }, [dateOptions, date]);

  useEffect(() => {
    if (!date || !dev || !dateOptions.includes(date)) { setBlocks([]); return; }
    get<Block[]>(`/flow/timeline?date=${date}&developer=${dev}`)
      .then(setBlocks)
      .catch((e) => setError(String(e)));
  }, [date, dev, dateOptions]);

  if (error && !loaded) return <div className="mt-8 text-red-600">Flow API error: {error}</div>;
  if (!loaded) {
    return (
      <div className="mt-10">
        <Skeleton h="h-8" />
        <div className="mt-4 grid gap-4 sm:grid-cols-2"><Skeleton /><Skeleton /></div>
        <div className="mt-4"><Skeleton h="h-64" /></div>
      </div>
    );
  }

  const taxS = tax.filter((r) => shown(r.team));
  const dailyS = daily.filter((r) => shown(r.team));
  const teamCats = ["team_a", "team_b"].filter(shown);
  const causeData = Object.values(
    causes.filter((r) => shown(r.team)).reduce<Record<string, Record<string, string | number>>>((acc, r) => {
      acc[r.team] ??= { team: r.team, ci_bot: 0, human: 0 };
      acc[r.team][r.cause] = r.n;
      return acc;
    }, {})
  );

  return (
    <div className="mt-12">
      <Title className="mb-1 text-xl">Context-Switching Tax</Title>
      <Text className="mb-4">
        Tax = share of the flow time a team could have had (ignoring automated CI/CD alerts) that
        those alerts destroyed. Showing {start} to {end}.
      </Text>

      {error && <div className="mb-3 text-red-600">Flow API error: {error}</div>}
      {!taxS.length ? (
        <Card><Text>No coding activity in this date range.</Text></Card>
      ) : (
        <div className={loading ? "opacity-50 transition-opacity" : "transition-opacity"}>
          <Grid numItemsSm={2} className="gap-4">
            {taxS.map((t) => (
              <Card key={t.team}>
                <Text>{t.team} loses to CI/CD alerts</Text>
                <Metric>{t.tax_pct === null ? "-" : `${t.tax_pct}%`}</Metric>
                <Text className="mt-2">
                  Flow = {t.flow_pct ?? "-"}% of coding time | {t.flow_blocks} flow blocks |{" "}
                  {t.ci_breaks} CI breaks | {t.human_breaks} human breaks
                </Text>
              </Card>
            ))}
          </Grid>

          <Grid numItemsLg={2} className="mt-6 gap-4">
            <Card>
              <Title>Flow minutes: actual vs potential</Title>
              <BarChart data={taxS} index="team" categories={["flow_min", "potential_flow_min"]} />
            </Card>
            <Card>
              <Title>What breaks flow (blocks ended by)</Title>
              <BarChart data={causeData} index="team" categories={["ci_bot", "human"]} stack />
            </Card>
          </Grid>

          <Card className="mt-6">
            <Title>Daily flow % of coding time</Title>
            <LineChart
              data={pivot(dailyS, "flow_pct")}
              index="day"
              categories={teamCats}
              valueFormatter={(v) => `${v}%`}
            />
          </Card>
        </div>
      )}

      <Card className="mt-6">
        <Title>Flow timeline: when and why a developer's focus broke</Title>
        <div className="my-4 flex flex-wrap gap-4">
          <select className="rounded border border-gray-300 bg-white p-2" value={dev}
                  onChange={(e) => setDev(e.target.value)}>
            {devOptions.map((d) => (
              <option key={d.developer} value={d.developer}>{d.developer} ({d.team})</option>
            ))}
          </select>
          <select className="rounded border border-gray-300 bg-white p-2" value={date}
                  onChange={(e) => setDate(e.target.value)}>
            {dateOptions.map((d) => <option key={d} value={d}>{d}</option>)}
          </select>
        </div>
        <Timeline blocks={blocks} />
      </Card>
    </div>
  );
}
