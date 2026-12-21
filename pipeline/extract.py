import json
from pathlib import Path
import requests

BASE = "http://mock-api:8001"
LANDING = Path("/opt/airflow/data/landing")

def extract(source: str, date: str) -> str:
    r = requests.get(f"{BASE}/{source}/events", params={"date": date}, timeout=30)
    r.raise_for_status()
    rows = r.json()
    out = LANDING / source / f"{date}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(rows))
    print(f"{source} {date}: {len(rows)} rows -> {out}")
    return str(out)