"""Batch predictions: read people from the database, predict, save the results. Runs every 5 minutes.

The people come from the NHANES test set. Answers from the site are not saved here.
"""

import os
import sqlite3
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from sleepwise.data import FEATURES
from sleepwise.predict import MODELS, risk_level

DB = os.environ.get("BATCH_DB", str(ROOT / "batch" / "sleepwise.db"))
MINUTES = float(os.environ.get("BATCH_MINUTES", 5))
NEW_PEOPLE = 50


def create_tables(db):
    columns = ", ".join(f"{name} REAL" for name in FEATURES)
    db.execute(f"CREATE TABLE IF NOT EXISTS input_data (id INTEGER PRIMARY KEY, {columns})")
    db.execute(
        "CREATE TABLE IF NOT EXISTS predictions (id INTEGER PRIMARY KEY, short_sleep TEXT, "
        "irregular_schedule TEXT, sleep_hours REAL, prediction_timestamp TEXT)"
    )


def add_new_people(db):
    """Copy the next 50 people from the test set, as if new data arrived."""
    folder = ROOT / "data" / "processed"
    people = pd.read_csv(folder / "sleepwise_dataset.csv")
    people = people[pd.read_csv(folder / "split.csv").split.values == "test"].reset_index(drop=True)
    done = db.execute("SELECT COUNT(*) FROM input_data").fetchone()[0]
    new = people.loc[done : done + NEW_PEOPLE - 1, FEATURES].astype(float)
    new.index += 1
    new.to_sql("input_data", db, if_exists="append", index_label="id")


def predict_new(db):
    """Predict for people who do not have a result yet."""
    rows = pd.read_sql(
        "SELECT * FROM input_data WHERE id NOT IN (SELECT id FROM predictions)", db, index_col="id"
    )
    if rows.empty:
        return 0
    x = rows[FEATURES].astype(float)
    result = pd.DataFrame(index=rows.index)
    for task, column in [("T1", "short_sleep"), ("T3", "irregular_schedule")]:
        scores = MODELS[task].predict_proba(x)[:, 1]
        result[column] = [risk_level(task, score) for score in scores]
    result["sleep_hours"] = MODELS["T2"].predict(x).astype(float).round(1)
    result["prediction_timestamp"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    result.to_sql("predictions", db, if_exists="append", index_label="id")
    return len(result)


def run():
    db = sqlite3.connect(DB)
    try:
        create_tables(db)
        add_new_people(db)
        count = predict_new(db)
        db.commit()
        total = db.execute("SELECT COUNT(*) FROM predictions").fetchone()[0]
    finally:
        db.close()
    print(f"{datetime.now():%H:%M:%S} new predictions: {count}, total: {total}", flush=True)


if __name__ == "__main__":
    while True:
        run()
        if "--once" in sys.argv:
            break
        time.sleep(MINUTES * 60)
