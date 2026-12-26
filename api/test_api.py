from fastapi.testclient import TestClient

from main import app

client = TestClient(app)


def test_health():
    assert client.get("/health").json() == {"status": "ok"}


def test_db_health():
    assert client.get("/health/db").status_code == 200


def test_summary_shape():
    body = client.get("/metrics/summary").json()
    assert {"total_commits", "ide_hours", "ci_interruptions", "tickets_closed"} <= set(body["overall"])
    assert len(body["by_team"]) == 2


def test_tax_invariants():
    rows = client.get("/flow/tax-by-team").json()
    assert len(rows) == 2
    for r in rows:
        assert r["potential_flow_min"] >= r["flow_min"]   # removing CI alerts can't reduce flow
        assert 0 <= r["flow_pct"] <= 100


def test_team_a_taxed_more_than_team_b():
    rows = {r["team"]: r for r in client.get("/flow/tax-by-team").json()}
    assert rows["team_a"]["tax_pct"] > rows["team_b"]["tax_pct"]


def test_timeline_rejects_bad_input():
    bad_dates = ["bad", "2026-13-45", "2026-12-9"]
    for d in bad_dates:
        assert client.get("/flow/timeline", params={"date": d, "developer": "alice"}).status_code == 422
    inj = client.get("/flow/timeline", params={"date": "2026-12-09", "developer": "alice' OR 1=1 --"})
    assert inj.status_code == 422


def test_timeline_ok():
    r = client.get("/flow/timeline", params={"date": "2026-12-09", "developer": "alice"})
    assert r.status_code == 200
    assert len(r.json()) == 21   # matches the 21 blocks we verified in step 3.2


def test_range_filter_narrows_results():
    full = {r["team"]: r for r in client.get("/flow/tax-by-team").json()}
    one = {r["team"]: r for r in client.get(
        "/flow/tax-by-team", params={"start": "2026-12-09", "end": "2026-12-09"}).json()}
    assert one["team_a"]["coding_min"] == 2550
    assert one["team_a"]["coding_min"] < full["team_a"]["coding_min"]


def test_bad_range_rejected():
    r = client.get("/flow/daily", params={"start": "2026-12-10", "end": "2026-12-01"})
    assert r.status_code == 422

def test_flow_daily_ok():
    rows = client.get("/flow/daily", params={"start": "2026-12-09", "end": "2026-12-10"}).json()
    assert len(rows) == 4                      # 2 weekdays x 2 teams
    assert {r["team"] for r in rows} == {"team_a", "team_b"}
    assert rows[0]["day"] == "2026-12-09"

def test_flow_daily_ok():
    rows = client.get("/flow/daily", params={"start": "2026-12-09", "end": "2026-12-10"}).json()
    assert len(rows) == 4                      # 2 weekdays x 2 teams
    assert {r["team"] for r in rows} == {"team_a", "team_b"}
    assert rows[0]["day"] == "2026-12-09"


def test_timing_header_present():
    r = client.get("/health")
    assert "x-process-time-ms" in r.headers


def test_flow_daily_ok():
    rows = client.get("/flow/daily", params={"start": "2026-12-09", "end": "2026-12-10"}).json()
    assert len(rows) == 4                      # 2 weekdays x 2 teams
    assert {r["team"] for r in rows} == {"team_a", "team_b"}
    assert rows[0]["day"] == "2026-12-09"


def test_flow_daily_ok():
    rows = client.get("/flow/daily", params={"start": "2026-12-09", "end": "2026-12-10"}).json()
    assert len(rows) == 4                      # 2 weekdays x 2 teams
    assert {r["team"] for r in rows} == {"team_a", "team_b"}
    assert rows[0]["day"] == "2026-12-09"
