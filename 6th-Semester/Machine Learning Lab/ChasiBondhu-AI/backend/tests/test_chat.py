from fastapi.testclient import TestClient
from main import app

client = TestClient(app)


def ask(msg):
    return client.post("/api/chat", json={"message": msg}).json()


def test_health():
    r = client.get("/api/health").json()
    assert r["forecast_month"] == "January 2026" and r["grid_points"] == 104


def test_dhaka_forecast():
    r = ask("Forecast for Dhaka")
    assert r["intent"] == "forecast_place"
    assert r["data"]["grid_id"] == "GRID_061"
    assert round(r["data"]["values"]["temp"], 1) == 17.2
    assert "Average temperature: 17.2 °C" in r["reply"]


def test_sylhet_rain_only():
    r = ask("Will it rain in Sylhet next month?")
    assert r["data"]["grid_id"] == "GRID_079"
    assert list(r["data"]["values"]) == ["rain"]


def test_history():
    r = ask("Typical July rainfall in Khulna")
    assert r["intent"] == "history" and "374 mm" in r["reply"]


def test_coldest():
    r = ask("Which place will be coldest?")
    assert r["data"]["items"][0]["grid_id"] == "GRID_087"


def test_accuracy():
    assert "RMSE 0.82" in ask("How accurate is the model?")["reply"]
