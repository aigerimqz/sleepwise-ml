"""SleepWise data pipeline: NHANES August 2021 - August 2023 -> one row per adult.

Steps
1. load the six .xpt files
2. build sleep targets (T1, T2, T3) from SLQ_L
3. build meal-timing / caffeine / alcohol features from the day-1 dietary recall
4. build activity and profile features
5. apply the cohort filters
6. run the leakage check

Feature definitions follow published NHANES chrononutrition studies:
- first / last meal = first / last eating occasion with >= 50 kcal (Teixeira et al., 2024)
- the day starts at 05:00, so 00:30 is coded as 24.5 h (Yan et al., 2024)
- implausible energy intake is excluded (<500 or >3500 kcal for women,
  <800 or >4000 kcal for men; Teixeira et al., 2024, after Willett, 1998)
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

FILES = ["DEMO_L", "SLQ_L", "DR1IFF_L", "DR1TOT_L", "PAQ_L", "BMX_L"]
CDC_URL = "https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2021/DataFiles/{name}.xpt"

DAY_START = 5.0          # hours; eating times before 05:00 belong to the previous evening
MEAL_KCAL = 50.0         # minimum energy of an eating occasion counted as a meal
AGE_MIN, AGE_MAX = 18, 60
SHORT_SLEEP_H = 7.0      # T1 threshold (AASM/SRS: adults need 7+ h)
SJL_THRESHOLD_H = 2.0    # T3 threshold for social jetlag

FEATURES = [
    "first_eat_time", "last_eat_time", "eating_window", "n_eating_occasions", "ate_after_21",
    "caffeine_mg", "last_caffeine_time", "no_caffeine", "alcohol_g",
    "moderate_min_wk", "vigorous_min_wk", "sedentary_min_day",
    "age", "sex_male", "bmi",
]
NON_MODIFIABLE = ["age", "sex_male", "bmi"]
TARGETS = ["sleep_hours_wd", "short_sleep", "social_jetlag_h", "irregular"]


# ---------------------------------------------------------------- loading
def load_raw(raw_dir: str | Path) -> dict[str, pd.DataFrame]:
    raw_dir = Path(raw_dir)
    out = {}
    for name in FILES:
        path = raw_dir / f"{name}.xpt"
        if not path.exists():
            raise FileNotFoundError(f"{path} is missing - run scripts/download_data.py")
        df = pd.read_sas(path, format="xport", encoding="latin-1")
        df.columns = [c.upper() for c in df.columns]
        # SAS transport files store 0 as ~5.4e-79; turn these back into exact zeros
        num = df.select_dtypes("number").columns
        df[num] = df[num].mask(df[num].abs() < 1e-10, 0.0)
        out[name] = df
    return out


# ---------------------------------------------------------------- helpers
def clock_to_hours(value) -> float:
    """'23:30' / '23:30:00' / seconds since midnight -> decimal hours (NaN if invalid)."""
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return np.nan
    if isinstance(value, bytes):
        value = value.decode("latin-1")
    if isinstance(value, str):
        value = value.strip()
        if ":" not in value:
            return np.nan                       # refused / don't know codes such as '77777'
        parts = value.split(":")
        try:
            h, m = int(parts[0]), int(parts[1])
        except ValueError:
            return np.nan
        if not (0 <= h <= 23 and 0 <= m <= 59):
            return np.nan
        return h + m / 60
    value = float(value)                      # numeric: seconds since midnight
    if value < 0 or value >= 86400:
        return np.nan
    return value / 3600


def anchor(hours, start: float):
    """Shift clock hours so the 'day' starts at `start` (e.g. 00:30 -> 24.5 for start=5)."""
    hours = np.asarray(hours, dtype=float)
    return np.where(hours < start, hours + 24, hours)


# ---------------------------------------------------------------- targets
def build_sleep_targets(slq: pd.DataFrame) -> pd.DataFrame:
    df = pd.DataFrame({"SEQN": slq["SEQN"]})
    times = {}
    for col, name in [("SLQ300", "bed_wd"), ("SLQ310", "wake_wd"),
                      ("SLQ320", "bed_we"), ("SLQ330", "wake_we")]:
        times[name] = slq[col].map(clock_to_hours)
    # bedtimes on a noon-anchored scale (23:00 -> 23, 01:00 -> 25)
    for part in ["wd", "we"]:
        bed_clock = np.asarray(times[f"bed_{part}"], dtype=float)
        wake_clock = np.asarray(times[f"wake_{part}"], dtype=float)
        bed = anchor(bed_clock, 12.0)
        dur = np.mod(wake_clock - bed_clock, 24)          # hours from falling asleep to waking
        dur = np.where(dur > 0, dur, np.nan)
        df[f"mid_{part}"] = bed + dur / 2
        df[f"dur_calc_{part}"] = dur

    sld = pd.to_numeric(slq["SLD012"], errors="coerce")
    # SLD012 is rounded to 0.5 h and censored: 2 = less than 3 h, 14 = 14 h or more
    sld = sld.where((sld > 2) & (sld < 14))
    df["sleep_hours_wd"] = sld.values
    df["short_sleep"] = (df["sleep_hours_wd"] < SHORT_SLEEP_H).astype(float)
    df.loc[df["sleep_hours_wd"].isna(), "short_sleep"] = np.nan

    df["social_jetlag_h"] = (df["mid_we"] - df["mid_wd"]).abs()
    df["irregular"] = (df["social_jetlag_h"] >= SJL_THRESHOLD_H).astype(float)
    df.loc[df["social_jetlag_h"].isna(), "irregular"] = np.nan
    return df[["SEQN"] + TARGETS]


# ---------------------------------------------------------------- diet features
def build_diet_features(iff: pd.DataFrame, tot: pd.DataFrame) -> pd.DataFrame:
    foods = iff[["SEQN", "DR1_020", "DR1IKCAL", "DR1ICAFF"]].copy()
    foods["t"] = anchor(foods["DR1_020"].map(clock_to_hours), DAY_START)
    foods = foods.dropna(subset=["t"])

    # one eating occasion = all items reported at the same clock time
    occ = foods.groupby(["SEQN", "t"], as_index=False).agg(
        kcal=("DR1IKCAL", "sum"), caff=("DR1ICAFF", "sum"))

    meals = occ[occ["kcal"] >= MEAL_KCAL]
    timing = meals.groupby("SEQN")["t"].agg(first_eat_time="min", last_eat_time="max")
    timing["eating_window"] = timing["last_eat_time"] - timing["first_eat_time"]
    timing["ate_after_21"] = (timing["last_eat_time"] >= 21).astype(int)

    n_occ = occ[occ["kcal"] >= 1].groupby("SEQN").size().rename("n_eating_occasions")
    last_caff = occ[occ["caff"] > 0].groupby("SEQN")["t"].max().rename("last_caffeine_time")

    t = tot[["SEQN", "DR1DRSTZ", "DR1TKCAL", "DR1TCAFF", "DR1TALCO"]].rename(columns={
        "DR1TKCAL": "energy_kcal", "DR1TCAFF": "caffeine_mg", "DR1TALCO": "alcohol_g"})
    out = (t.set_index("SEQN")
             .join(timing, how="left")
             .join(n_occ, how="left")
             .join(last_caff, how="left")
             .reset_index())
    out["no_caffeine"] = (out["caffeine_mg"].fillna(0) <= 0).astype(int)
    # people with no caffeine get the start of the day ("no late caffeine"); the flag keeps the information
    out.loc[out["no_caffeine"] == 1, "last_caffeine_time"] = DAY_START
    return out


# ---------------------------------------------------------------- activity + profile
def _weekly_minutes(paq: pd.DataFrame, freq_col: str, unit_col: str, min_col: str) -> pd.Series:
    freq = pd.to_numeric(paq[freq_col], errors="coerce")
    freq = freq.where(freq < 7777)
    unit = paq[unit_col]
    if unit.dtype == object:
        unit = unit.map(lambda v: v.decode() if isinstance(v, bytes) else v)
    per_week = {"D": 7.0, "W": 1.0, "M": 7 / 30.4, "Y": 7 / 365.0}
    factor = unit.map(lambda u: per_week.get(str(u).strip().upper(), np.nan))
    minutes = pd.to_numeric(paq[min_col], errors="coerce")
    minutes = minutes.where(minutes < 7777)
    weekly = freq * factor * minutes
    weekly = weekly.where(freq.notna() | weekly.notna(), np.nan)
    # frequency 0 means no activity of that kind
    weekly = weekly.mask(freq == 0, 0.0)
    return weekly.clip(upper=7 * 24 * 60)


def build_activity_profile(paq: pd.DataFrame, demo: pd.DataFrame, bmx: pd.DataFrame) -> pd.DataFrame:
    act = pd.DataFrame({"SEQN": paq["SEQN"]})
    act["moderate_min_wk"] = _weekly_minutes(paq, "PAD790Q", "PAD790U", "PAD800").values
    act["vigorous_min_wk"] = _weekly_minutes(paq, "PAD810Q", "PAD810U", "PAD820").values
    sed = pd.to_numeric(paq["PAD680"], errors="coerce")
    act["sedentary_min_day"] = sed.where(sed <= 1440).values

    prof = pd.DataFrame({
        "SEQN": demo["SEQN"],
        "age": pd.to_numeric(demo["RIDAGEYR"], errors="coerce"),
        "sex_male": (pd.to_numeric(demo["RIAGENDR"], errors="coerce") == 1).astype(int),
        "pregnant": (pd.to_numeric(demo.get("RIDEXPRG"), errors="coerce") == 1).astype(int)
        if "RIDEXPRG" in demo else 0,
    })
    bmi = bmx[["SEQN", "BMXBMI"]].rename(columns={"BMXBMI": "bmi"})
    return prof.merge(bmi, on="SEQN", how="left").merge(act, on="SEQN", how="left")


# ---------------------------------------------------------------- full pipeline
def build_dataset(raw: dict[str, pd.DataFrame]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Returns (dataset, flow) where flow is the participant flow table for the report."""
    targets = build_sleep_targets(raw["SLQ_L"])
    diet = build_diet_features(raw["DR1IFF_L"], raw["DR1TOT_L"])
    prof = build_activity_profile(raw["PAQ_L"], raw["DEMO_L"], raw["BMX_L"])

    df = prof.merge(targets, on="SEQN", how="left").merge(diet, on="SEQN", how="left")
    flow = [("NHANES 2021-2023 participants (DEMO_L)", len(df))]

    def step(label, mask):
        nonlocal df
        df = df[mask].copy()
        flow.append((label, len(df)))

    step(f"aged {AGE_MIN}-{AGE_MAX}", df["age"].between(AGE_MIN, AGE_MAX))
    step("not pregnant", df["pregnant"] == 0)
    step("reliable day-1 dietary recall (DR1DRSTZ = 1)", df["DR1DRSTZ"] == 1)
    plausible = np.where(df["sex_male"] == 1,
                         df["energy_kcal"].between(800, 4000),
                         df["energy_kcal"].between(500, 3500))
    step("plausible energy intake", plausible)
    step("at least one eating occasion >= 50 kcal", df["first_eat_time"].notna())
    step("valid weekday sleep duration (T1, T2)", df["sleep_hours_wd"].notna())

    df = df.drop(columns=["pregnant", "DR1DRSTZ"])
    return df.reset_index(drop=True), pd.DataFrame(flow, columns=["step", "n"])


def leakage_check(feature_names: list[str]) -> None:
    """Fails if any model input is derived from the sleep questionnaire or depression scale."""
    banned = ("SLQ", "SLD", "SLEEP", "BED", "WAKE", "MID_", "JETLAG", "DPQ", "PHQ")
    bad = [f for f in feature_names if any(b in f.upper() for b in banned)]
    if bad:
        raise ValueError(f"Leakage: features derived from sleep or PHQ-9 items: {bad}")
    overlap = set(feature_names) & set(TARGETS)
    if overlap:
        raise ValueError(f"Leakage: targets used as features: {overlap}")
