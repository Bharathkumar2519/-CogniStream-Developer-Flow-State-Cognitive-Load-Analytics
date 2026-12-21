import json
from pathlib import Path
from fastapi import FastAPI

app = FastAPI(title="CogniStream Mock APIs")
RAW = Path("/data/raw")

def load(date: str, name: str):
    f = RAW / date / f"{name}.json"
    return json.loads(f.read_text()) if f.exists() else []

@app.get("/github/events")
def github(date: str): return load(date, "github")

@app.get("/slack/events")
def slack(date: str): return load(date, "slack")

@app.get("/ide/events")
def ide(date: str): return load(date, "ide")

@app.get("/jira/events")
def jira(date: str): return load(date, "jira")