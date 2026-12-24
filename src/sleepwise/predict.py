"""Predictions for one person: answers to features, risk levels, main factors and what-if."""

import json
from pathlib import Path

import joblib
import pandas as pd
import xgboost as xgb

from .data import DAY_START, FEATURES

MODELS_DIR = Path(__file__).resolve().parents[2] / "models"
FILES = {"T1": "T1_short_sleep", "T2": "T2_sleep_hours", "T3": "T3_irregular"}
COFFEE_MG = 95
TEA_MG = 47
DRINK_G = 14
MIN_GAIN = 0.01

LIMITS = json.loads((MODELS_DIR / "risk_levels.json").read_text(encoding="utf-8"))
MODELS = {task: joblib.load(MODELS_DIR / f"{name}_xgb.joblib") for task, name in FILES.items()}

PROFILE = ["age", "sex_male", "bmi"]


def to_hours(time):
    """Turn HH:MM into hours. The day starts at 05:00, so 00:30 becomes 24.5."""
    hour, minute = map(int, time.split(":"))
    value = hour + minute / 60
    return value + 24 if value < DAY_START else value


def make_features(person):
    """Turn the answers from the form into one row of model features."""
    first, last = to_hours(person["first_meal"]), to_hours(person["last_meal"])
    caffeine = person["coffee_cups"] * COFFEE_MG + person["tea_cups"] * TEA_MG
    row = {
        "first_eat_time": first,
        "last_eat_time": last,
        "eating_window": last - first,
        "n_eating_occasions": person["meals_per_day"],
        "ate_after_21": int(last >= 21),
        "caffeine_mg": caffeine,
        "last_caffeine_time": to_hours(person["last_caffeine"]) if caffeine else DAY_START,
        "no_caffeine": int(caffeine == 0),
        "alcohol_g": person["alcohol_drinks"] * DRINK_G,
        "moderate_min_wk": person["moderate_min_week"],
        "vigorous_min_wk": person["vigorous_min_week"],
        "sedentary_min_day": person["sitting_hours_day"] * 60,
        "age": person["age"],
        "sex_male": int(person["sex"] == "male"),
        "bmi": person["weight_kg"] / (person["height_cm"] / 100) ** 2,
    }
    return pd.DataFrame([row])[FEATURES].astype(float)


def risk_level(task, score):
    if score < LIMITS[task]["low"]:
        return "low"
    return "medium" if score < LIMITS[task]["high"] else "high"


def predict(person):
    x = make_features(person)
    result = {}
    for task in ["T1", "T3"]:
        score = float(MODELS[task].predict_proba(x)[0, 1])
        result[task] = {"level": risk_level(task, score), "score": round(score, 3)}
    result["T2"] = {"hours": round(float(MODELS["T2"].predict(x)[0]), 1)}
    return result


def explain(person, task, top=3):
    """Features with the largest SHAP values for this person."""
    shap = MODELS[task].get_booster().predict(xgb.DMatrix(make_features(person)), pred_contribs=True)
    values = pd.Series(shap[0][:-1], index=FEATURES)
    main = values.abs().sort_values(ascending=False).index[:top]
    return [
        {
            "code": f,
            "direction": "raises" if values[f] > 0 else "lowers",
            "habit": f not in PROFILE,
        }
        for f in main
    ]


def tips(person):
    """Try four habit changes and keep those that lower a model score for this person."""
    options = []
    if to_hours(person["last_meal"]) > 19.5 and to_hours(person["first_meal"]) < 19.5:
        options.append(("eat_earlier", {"last_meal": "19:30"}, "mixed"))
    if person["coffee_cups"] + person["tea_cups"] > 0 and to_hours(person["last_caffeine"]) > 14:
        options.append(("caffeine_earlier", {"last_caffeine": "14:00"}, "strong"))
    if person["alcohol_drinks"] > 0:
        options.append(("no_alcohol", {"alcohol_drinks": 0}, "strong"))
    if person["moderate_min_week"] < 150:
        options.append(("move_more", {"moderate_min_week": 150}, "unclear"))
    now, found = predict(person), []
    for code, changes, evidence in options:
        after = predict({**person, **changes})
        gain = max(now[t]["score"] - after[t]["score"] for t in ["T1", "T3"])
        if gain >= MIN_GAIN:
            found.append({"code": code, "changes": changes, "evidence": evidence, "gain": gain})
    found.sort(key=lambda tip: -tip["gain"])
    return [{k: tip[k] for k in ["code", "changes", "evidence"]} for tip in found]
