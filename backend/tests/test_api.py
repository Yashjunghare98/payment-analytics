"""Run from backend folder:  python -m pytest -v
Uses the seeded demo database (run python -m app.services.seed first)."""
import io

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.core.security import hash_password, verify_password
from app.services.insights import generate_insights, budget_status

client = TestClient(app)


@pytest.fixture(scope="module")
def headers():
    r = client.post("/auth/login", data={"username": "user1@demo.com", "password": "demo1234"})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


# ---------- security ----------
def test_password_hash_roundtrip():
    h = hash_password("secret123")
    assert h != "secret123"
    assert verify_password("secret123", h)
    assert not verify_password("wrong", h)


def test_same_password_gives_different_hashes():
    assert hash_password("abc12345") != hash_password("abc12345")


# ---------- auth ----------
def test_health():
    assert client.get("/").json()["status"] == "ok"


def test_login_wrong_password():
    r = client.post("/auth/login", data={"username": "user1@demo.com", "password": "nope"})
    assert r.status_code == 401


def test_protected_endpoint_needs_token():
    assert client.get("/analytics/summary").status_code == 401


# ---------- analytics ----------
def test_summary(headers):
    r = client.get("/analytics/summary", headers=headers)
    assert r.status_code == 200
    body = r.json()
    assert body["total_spend"] > 0
    assert 0 <= body["failure_rate_pct"] <= 100


def test_category_filter(headers):
    r = client.get("/analytics/categories", params={"category": "Food"}, headers=headers)
    assert r.status_code == 200
    assert all(row["category"] == "Food" for row in r.json())


def test_hourly_has_24_hours(headers):
    assert len(client.get("/analytics/hourly", headers=headers).json()) == 24


def test_export_is_csv(headers):
    r = client.get("/analytics/export", headers=headers)
    assert r.status_code == 200
    assert r.text.startswith("id,txn_time")


# ---------- insights ----------
def test_insights_ignore_tiny_base():
    rows = []
    for month, amt in [("2026-10", 100), ("2026-11", 5000)]:
        rows.append({"status": "SUCCESS", "month": month, "category": "Shopping",
                     "amount": amt, "hour": 12})
    out = generate_insights(pd.DataFrame(rows), {})
    assert not any("Shopping spending" in i["message"] for i in out)


def test_budget_status_over():
    df = pd.DataFrame([{"status": "SUCCESS", "month": "2026-11", "category": "Food",
                        "amount": 1500, "hour": 12}])
    res = budget_status(df, {"Food": 1000})
    assert res["budgets"][0]["status"] == "over"


# ---------- ML endpoints ----------
def test_anomalies_and_forecast(headers):
    assert client.get("/ml/anomalies", headers=headers).status_code == 200
    f = client.get("/ml/forecast", headers=headers)
    assert f.status_code == 200
    assert len(f.json()["forecast"]) == 30


# ---------- upload and data isolation ----------
def test_upload_rejects_bad_rows_and_new_user_is_isolated():
    import uuid
    email = f"pytest_{uuid.uuid4().hex[:8]}@example.com"   # new user every run
    client.post("/auth/register", json={"name": "Pytest User", "email": email, "password": "pass1234"})
    tok = client.post("/auth/login", data={"username": email, "password": "pass1234"}).json()["access_token"]
    h = {"Authorization": f"Bearer {tok}"}

    assert client.get("/analytics/summary", headers=h).json()["transactions"] == 0

    csv = ("txn_time,amount,category,merchant,payment_mode,status,city\n"
           "2026-12-01 10:30:00,450,Food,Swiggy,UPI,SUCCESS,Nanded\n"
           "2026-12-01 10:30:00,450,Food,Swiggy,UPI,SUCCESS,Nanded\n"
           "2026-12-03 08:00:00,-50,Travel,Uber,UPI,SUCCESS,Nanded\n")
    r = client.post("/upload", headers=h, files={"file": ("t.csv", io.BytesIO(csv.encode()), "text/csv")})
    assert r.status_code == 200
    assert r.json()["rows_loaded"] == 1

def test_weekly_forecast_has_range(headers):
    r = client.get("/ml/forecast", params={"granularity": "weekly"}, headers=headers)
    assert r.status_code == 200
    f = r.json()["forecast"]
    assert len(f) == 4
    assert all(x["lower"] <= x["spend"] <= x["upper"] for x in f)


def test_forecast_eval_available(headers):
    r = client.get("/ml/forecast-eval", headers=headers)
    assert r.status_code == 200
    assert "selected_model" in r.json()

def test_anomalies_include_factors(headers):
    rows = client.get("/ml/anomalies", headers=headers).json()
    assert all("factors" in r for r in rows)


def test_anomaly_drivers_sum_to_100(headers):
    r = client.get("/ml/anomaly-drivers", headers=headers)
    assert r.status_code == 200
    total = sum(d["share_pct"] for d in r.json()["drivers"])
    assert abs(total - 100) < 1

def test_smart_overview(headers):
    r = client.get("/smart/overview", headers=headers)
    assert r.status_code == 200
    body = r.json()
    assert 0 <= body["health"]["score"] <= 100
    parts = sum(c["points"] for c in body["health"]["components"])
    assert abs(parts - body["health"]["score"]) < 0.6
    assert all(o["status"] in ("on track", "at risk", "likely over") for o in body["outlook"])


def test_smart_overview_empty_user():
    import uuid
    email = f"pytest_{uuid.uuid4().hex[:8]}@example.com"
    client.post("/auth/register", json={"name": "Empty User", "email": email, "password": "pass1234"})
    tok = client.post("/auth/login", data={"username": email, "password": "pass1234"}).json()["access_token"]
    r = client.get("/smart/overview", headers={"Authorization": f"Bearer {tok}"})
    assert r.status_code == 200
    assert r.json()["health"] is None


def test_health_score_penalises_overspend():
    from app.services.smart import health_score
    rows = []
    for m in ["2026-08", "2026-09", "2026-10", "2026-11"]:
        for w in range(4):
            rows.append({"status": "SUCCESS", "month": m, "category": "Food", "amount": 250,
                         "txn_time": pd.Timestamp(f"{m}-{5 + w * 7:02d}")})
    df = pd.DataFrame(rows)
    assert health_score(df, {"Food": 2000})["score"] > health_score(df, {"Food": 500})["score"]

def test_assistant_rules_mode(headers, monkeypatch):
    from app.core.config import settings
    monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", "")   # never call the real API in tests
    r = client.post("/assistant/ask", json={"question": "How much did I spend on Food last month?"},
                    headers=headers)
    assert r.status_code == 200
    body = r.json()
    assert body["mode"] == "rules" and "Rs" in body["answer"]


def test_assistant_unrelated_question(headers, monkeypatch):
    from app.core.config import settings
    monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", "")
    r = client.post("/assistant/ask", json={"question": "tell me a joke"}, headers=headers)
    assert r.status_code == 200
    assert "spending" in r.json()["answer"].lower()


def test_assistant_rejects_long_question(headers):
    r = client.post("/assistant/ask", json={"question": "a" * 400}, headers=headers)
    assert r.status_code == 422


def test_assistant_tools_match_data_and_validate():
    from app.services.assistant import run_tool
    df = pd.DataFrame([
        {"status": "SUCCESS", "month": "2026-10", "category": "Food", "amount": 100, "merchant": "A"},
        {"status": "SUCCESS", "month": "2026-11", "category": "Food", "amount": 300, "merchant": "A"},
        {"status": "SUCCESS", "month": "2026-11", "category": "Fuel", "amount": 50, "merchant": "B"},
        {"status": "FAILED", "month": "2026-11", "category": "Food", "amount": 999, "merchant": "A"},
    ])
    r = run_tool("total_spend", {"period": "this_month", "category": "food"}, df, {})
    assert r["total_spend"] == 300                      # failed payment excluded, case-insensitive category
    assert "error" in run_tool("delete_everything", {}, df, {})
    assert "error" in run_tool("total_spend", {"category": "Nonsense"}, df, {})