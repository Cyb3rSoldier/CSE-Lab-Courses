from fastapi.testclient import TestClient
from main import app

client = TestClient(app)


def ask(msg):
    return client.post("/api/chat", json={"message": msg}).json()


def test_health():
    assert client.get("/api/health").json()["districts"] == 64


def test_district_forecast_and_alias():
    assert ask("Forecast for Kurigram")["data"]["grid_id"] == "Kurigram"
    assert ask("Forecast for Comilla")["data"]["grid_id"] == "Cumilla"


def test_coordinates_use_polygons():
    assert ask("Forecast for 24.37, 88.60")["data"]["grid_id"] == "Rajshahi"


def test_history_and_ranking():
    assert ask("Typical July rainfall in Khulna")["intent"] == "history"
    assert len(ask("Which place will be coldest?")["data"]["items"]) == 3


def test_accuracy():
    assert "RMSE 0.82" in ask("How accurate is the model?")["reply"]
