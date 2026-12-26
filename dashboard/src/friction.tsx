import { useEffect, useState } from "react";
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
            title={`${b.start_time}-${b.end_time} UTC · ${b.duration_min} min · ended by ${b.ended_by}`}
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

export default function Friction() {
  const [tax, setTax] = useState<TaxRow[]>([]);
  const [daily, setDaily] = useState<DailyRow[]>([]);
  const [causes, setCauses] = useState<CauseRow[]>([]);
  const [opts, setOpts] = useState<Options>({ dates: [], developers: [] });
  const [date, setDate] = useState("");
  const [dev, setDev] = useState("");
  const [blocks, setBlocks] = useState<Block[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    Promise.all([
      get<TaxRow[]>("/flow/tax-by-team"),
      get<DailyRow[]>("/flow/daily"),
      get<CauseRow[]>("/flow/triggers"),
      get<Options>("/flow/options"),
    ])
      .then(([t, d, c, o]) => {
        setTax(t); setDaily(d); setCauses(c); setOpts(o);
        if (o.dates.length) setDate(o.dates[o.dates.length - 1]);
        if (o.developers.length) setDev(o.developers[0].developer);
      })
      .catch((e) => setError(String(e)));
  }, []);

  useEffect(() => {
    if (!date || !dev) return;
    get<Block[]>(`/flow/timeline?date=${date}&developer=${dev}`)
      .then(setBlocks)
      .catch((e) => setError(String(e)));
  }, [date, dev]);

  if (error) return <div className="mt-8 text-red-600">Flow API error: {error}</div>;
  if (!tax.length) return <div className="mt-8">Loading flow data…</div>;

  const causeData = Object.values(
    causes.reduce<Record<string, Record<string, string | number>>>((acc, r) => {
      acc[r.team] ??= { team: r.team, ci_bot: 0, human: 0 };
      acc[r.team][r.cause] = r.n;
      return acc;
    }, {})
  );

  return (
    <div className="mt-10">
      <Title className="mb-1 text-xl">Context-Switching Tax</Title>
      <Text className="mb-4">
        Tax = share of the flow time a team could have had (ignoring automated CI/CD alerts) that
        those alerts destroyed.
      </Text>

      <Grid numItemsSm={2} className="gap-4">
        {tax.map((t) => (
          <Card key={t.team}>
            <Text>{t.team} loses to CI/CD alerts</Text>
            <Metric>{t.tax_pct === null ? "–" : `${t.tax_pct}%`}</Metric>
            <Text className="mt-2">
              Flow = {t.flow_pct ?? "–"}% of coding time · {t.flow_blocks} flow blocks ·{" "}
              {t.ci_breaks} CI breaks · {t.human_breaks} human breaks
            </Text>
          </Card>
        ))}
      </Grid>

      <Grid numItemsLg={2} className="mt-6 gap-4">
        <Card>
          <Title>Flow minutes: actual vs potential</Title>
          <BarChart data={tax} index="team" categories={["flow_min", "potential_flow_min"]} />
        </Card>
        <Card>
          <Title>What breaks flow (blocks ended by)</Title>
          <BarChart data={causeData} index="team" categories={["ci_bot", "human"]} stack />
        </Card>
      </Grid>

      <Card className="mt-6">
        <Title>Daily flow % of coding time</Title>
        <LineChart
          data={pivot(daily, "flow_pct")}
          index="day"
          categories={["team_a", "team_b"]}
          valueFormatter={(v) => `${v}%`}
        />
      </Card>

      <Card className="mt-6">
        <Title>Flow timeline: when and why a developer's focus broke</Title>
        <div className="my-4 flex flex-wrap gap-4">
          <select className="rounded border border-gray-300 bg-white p-2" value={dev}
                  onChange={(e) => setDev(e.target.value)}>
            {opts.developers.map((d) => (
              <option key={d.developer} value={d.developer}>{d.developer} ({d.team})</option>
            ))}
          </select>
          <select className="rounded border border-gray-300 bg-white p-2" value={date}
                  onChange={(e) => setDate(e.target.value)}>
            {opts.dates.map((d) => <option key={d} value={d}>{d}</option>)}
          </select>
        </div>
        <Timeline blocks={blocks} />
      </Card>
    </div>
  );
}