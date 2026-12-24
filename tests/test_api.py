from fastapi.testclient import TestClient

from api.main import app
from sleepwise.data import FEATURES
from sleepwise.predict import make_features, to_hours

client = TestClient(app)

PERSON = {
    "first_meal": "09:00",
    "last_meal": "22:30",
    "meals_per_day": 4,
    "coffee_cups": 2,
    "tea_cups": 0,
    "last_caffeine": "18:00",
    "alcohol_drinks": 0,
    "moderate_min_week": 60,
    "vigorous_min_week": 0,
    "sitting_hours_day": 9,
    "age": 21,
    "sex": "female",
    "height_cm": 165,
    "weight_kg": 58,
}


def test_time_after_midnight():
    assert to_hours("00:30") == 24.5
    assert to_hours("05:00") == 5


def test_features():
    row = make_features(PERSON).iloc[0]
    assert row.eating_window == 13.5
    assert row.ate_after_21 == 1
    assert row.caffeine_mg == 190


def test_no_caffeine():
    row = make_features({**PERSON, "coffee_cups": 0}).iloc[0]
    assert row.no_caffeine == 1
    assert row.last_caffeine_time == 5


def test_predict():
    result = client.post("/predict", json=PERSON).json()
    assert result["T1"]["level"] == "low"
    assert result["T3"]["level"] == "high"
    assert 4 < result["T2"]["hours"] < 12
    assert len(result["T1"]["factors"]) == 3


def test_codes():
    result = client.post("/predict", json=PERSON).json()
    codes = {factor["code"] for task in ["T1", "T3"] for factor in result[task]["factors"]}
    assert codes <= set(FEATURES)
    assert result["tips"]
    known = {"eat_earlier", "caffeine_earlier", "no_alcohol", "move_more"}
    assert {tip["code"] for tip in result["tips"]} <= known


def test_what_if():
    body = {"person": PERSON, "changes": {"last_meal": "19:00"}}
    result = client.post("/whatif", json=body).json()
    assert result["after"]["T3"]["score"] < result["before"]["T3"]["score"]


def test_age_cannot_be_changed():
    body = {"person": PERSON, "changes": {"age": 40}}
    assert client.post("/whatif", json=body).status_code == 422


def test_wrong_values():
    assert client.post("/predict", json={**PERSON, "age": 12}).status_code == 422
    response = client.post("/predict", json={**PERSON, "last_meal": "08:00"})
    assert response.status_code == 422
    assert response.json()["detail"][0]["type"] == "meal_order"


def test_what_if_wrong_meal_order():
    body = {"person": PERSON, "changes": {"last_meal": "08:00"}}
    response = client.post("/whatif", json=body)
    assert response.status_code == 422
    assert response.json()["detail"][0]["type"] == "meal_order"
