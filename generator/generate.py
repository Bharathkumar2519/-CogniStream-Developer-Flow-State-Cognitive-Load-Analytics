import json, random, sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

random.seed(42)
OUT = Path(__file__).resolve().parent.parent / "data" / "raw"
DAYS = 14
TEAMS = {"team_a": ["alice", "arjun", "asha", "ayaan", "anika"],
         "team_b": ["bala", "bhavya", "bharat", "bindu", "bobby"]}

def day_events(day, team, dev):
    ide, slack, github, jira = [], [], [], []
    start = day.replace(hour=9, minute=random.randint(0, 30))
    end = day.replace(hour=18)

    # IDE activity: a heartbeat every 5 min while "coding" (with random gaps)
    t = start
    while t < end:
        if random.random() < 0.85:
            ide.append({"developer": dev, "team": team, "ts": t.isoformat(),
                        "event": "coding_heartbeat",
                        "file": random.choice(["api.py", "app.tsx", "etl.py", "utils.py"]),
                        "keystrokes": random.randint(20, 400)})
        t += timedelta(minutes=5)

    # Slack: Team A = random CI/CD bot pings all day; Team B = batched at 12:30 and 17:00
    if team == "team_a":
        for _ in range(random.randint(8, 14)):
            ts = start + timedelta(minutes=random.randint(0, 520))
            slack.append({"developer": dev, "team": team, "ts": ts.isoformat(),
                          "source": "ci_bot", "channel": "#ci-alerts", "type": "build_failed"})
    else:
        for hh, mm in [(12, 30), (17, 0)]:
            ts = day.replace(hour=hh, minute=mm)
            slack.append({"developer": dev, "team": team, "ts": ts.isoformat(),
                          "source": "ci_bot", "channel": "#ci-alerts", "type": "build_summary"})
    # human chat, both teams
    for _ in range(random.randint(3, 8)):
        ts = start + timedelta(minutes=random.randint(0, 520))
        slack.append({"developer": dev, "team": team, "ts": ts.isoformat(),
                      "source": "human", "channel": "#dev-chat", "type": "message"})

    # GitHub commits + PRs
    for _ in range(random.randint(1, 6)):
        ts = start + timedelta(minutes=random.randint(30, 500))
        github.append({"developer": dev, "team": team, "ts": ts.isoformat(),
                       "type": "commit", "repo": "cognistream-core",
                       "lines_changed": random.randint(5, 300)})
    if random.random() < 0.3:
        ts = start + timedelta(minutes=random.randint(200, 500))
        github.append({"developer": dev, "team": team, "ts": ts.isoformat(),
                       "type": "pull_request", "repo": "cognistream-core", "lines_changed": 0})

    # Jira
    if random.random() < 0.5:
        ts = start + timedelta(minutes=random.randint(60, 500))
        jira.append({"developer": dev, "team": team, "ts": ts.isoformat(),
                     "type": "ticket_closed", "ticket": f"CS-{random.randint(100, 999)}"})
    return ide, slack, github, jira

def main():
    base = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    for d in range(DAYS, 0, -1):
        day = base - timedelta(days=d)
        if day.weekday() >= 5:   # skip weekends
            continue
        buckets = {"ide": [], "slack": [], "github": [], "jira": []}
        for team, devs in TEAMS.items():
            for dev in devs:
                i, s, g, j = day_events(day, team, dev)
                buckets["ide"] += i; buckets["slack"] += s
                buckets["github"] += g; buckets["jira"] += j
        folder = OUT / day.strftime("%Y-%m-%d")
        folder.mkdir(parents=True, exist_ok=True)
        for name, rows in buckets.items():
            (folder / f"{name}.json").write_text(json.dumps(rows))
        print(f"{day.date()}: " + ", ".join(f"{k}={len(v)}" for k, v in buckets.items()))

if __name__ == "__main__":
    main()