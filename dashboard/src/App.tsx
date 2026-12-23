import { Card, Metric, Text, Grid, Title, BarChart } from "@tremor/react";

const kpis = [
  { label: "Total Commits", value: "1,284" },
  { label: "Hours in IDE", value: "612" },
  { label: "Slack Interruptions", value: "3,940" },
  { label: "Tickets Closed", value: "97" },
];

const data = [
  { team: "Team A", interruptions: 2400 },
  { team: "Team B", interruptions: 1540 },
];

export default function App() {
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
      <Card className="mt-6">
        <Title>Slack interruptions by team</Title>
        <BarChart data={data} index="team" categories={["interruptions"]} />
      </Card>
    </div>
  );
}