"""KBTU student survey (Google Form, December 2026) -> the same features and targets as the NHANES model.

The survey is used ONLY as an external test set: no training, tuning or threshold selection is done on it.
Answers are interval options, so each interval is replaced by its midpoint.
"""
from __future__ import annotations

import re

import numpy as np
import pandas as pd

from .data import DAY_START, SHORT_SLEEP_H, SJL_THRESHOLD_H

# approximate caffeine per serving (to be cited in the report as an assumption)
MG_COFFEE, MG_TEA, MG_ENERGY = 95.0, 40.0, 80.0
STANDARD_DRINK_G = 14.0          # grams of alcohol in one US standard drink (NIAAA)
SPORT_SESSION_MIN = 45.0         # assumed length of one sport session

COLS = {
    "age": "Ваш возраст", "sex": "Пол",
    "first": "Во сколько вы обычно первый раз едите",
    "last": "Во сколько вы обычно последний раз едите",
    "meals": "Сколько раз в день вы обычно едите",
    "coffee": "[Кофе", "tea": "[Чай", "energy": "[Энергетик",
    "last_caff": "последний напиток с кофеином",
    "alcohol": "Как часто вы употребляете алкоголь",
    "attention": "Для проверки внимательности",
    "sport": "Как часто вы занимаетесь спортом",
    "sitting": "проводите сидя",
    "steps": "шагов в день",
    "quality": "качество своего сна",
    "bed_wd": "В будни: во сколько вы обычно засыпаете",
    "wake_wd": "В будни: во сколько вы обычно просыпаетесь",
    "bed_we": "В выходные или дни без пар: во сколько вы обычно засыпаете",
    "wake_we": "В выходные или дни без пар: во сколько вы обычно просыпаетесь",
}


def _find(df: pd.DataFrame, key: str) -> str:
    hits = [c for c in df.columns if COLS[key] in c]
    if len(hits) != 1:
        raise KeyError(f"column for '{key}' not found uniquely: {hits}")
    return hits[0]


def _hm(s: str) -> float:
    h, m = s.split(":")
    return int(h) + int(m) / 60


def interval_time(answer) -> float:
    """'8:00–8:30' -> 8.25; 'до 7:00' -> 6.75; 'после 14:00' -> 14.25 (clock hours, not anchored)."""
    if not isinstance(answer, str):
        return np.nan
    a = answer.strip().replace("—", "–").replace("-", "–")
    times = re.findall(r"\d{1,2}:\d{2}", a)
    if a.startswith("до") and times:
        return (_hm(times[0]) - 0.25) % 24
    if a.startswith("после") and times:
        return (_hm(times[0]) + 0.25) % 24
    if len(times) == 2:
        t0, t1 = _hm(times[0]), _hm(times[1])
        if t1 < t0:          # e.g. 23:30–0:00
            t1 += 24
        return ((t0 + t1) / 2) % 24
    return np.nan


def _anchor(h):
    return np.where(np.asarray(h, float) < DAY_START, np.asarray(h, float) + 24, np.asarray(h, float))


def _count(answer) -> float:
    a = str(answer).strip()
    return {"4+": 4.0, "6 и больше": 6.0, "1–2": 1.5}.get(a, pd.to_numeric(a, errors="coerce"))


def clean(raw: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Returns (clean answers, flow table)."""
    df = raw.copy()
    flow = [("survey responses", len(df))]

    def step(label, mask):
        nonlocal df
        df = df[mask].copy()
        flow.append((label, len(df)))

    step('passed the attention check (chose "3")', pd.to_numeric(df[_find(df, "attention")], errors="coerce") == 3)
    step("aged 18 or older", df[_find(df, "age")].astype(str).str.strip() != "17 и младше")
    return df.reset_index(drop=True), flow


def to_features(df: pd.DataFrame) -> pd.DataFrame:
    out = pd.DataFrame(index=df.index)
    age = df[_find(df, "age")].astype(str).str.strip()
    out["age"] = age.replace({"25–29": "27", "30 и старше": "32"}).pipe(pd.to_numeric, errors="coerce")
    out["sex_male"] = (df[_find(df, "sex")] == "Мужской").astype(int)
    out["bmi"] = np.nan                                       # not asked in the survey

    out["first_eat_time"] = _anchor(df[_find(df, "first")].map(interval_time))
    out["last_eat_time"] = _anchor(df[_find(df, "last")].map(interval_time))
    out["eating_window"] = out["last_eat_time"] - out["first_eat_time"]
    out["ate_after_21"] = (out["last_eat_time"] >= 21).astype(int)
    out["n_eating_occasions"] = df[_find(df, "meals")].map(_count)

    cups = {k: df[_find(df, k)].map(_count) for k in ["coffee", "tea", "energy"]}
    out["caffeine_mg"] = cups["coffee"] * MG_COFFEE + cups["tea"] * MG_TEA + cups["energy"] * MG_ENERGY
    last_c = df[_find(df, "last_caff")]
    out["no_caffeine"] = (out["caffeine_mg"] <= 0).astype(int)
    lct = pd.Series(_anchor(last_c.map(interval_time)), index=df.index)
    lct = lct.mask(last_c.eq("до 12:00"), 11.0).mask(last_c.eq("после 22:00"), 23.0)
    lct = lct.where(last_c.ne("Не пью"), np.nan)
    lct = lct.mask(out["no_caffeine"] == 1, DAY_START)        # same coding as NHANES
    out["last_caffeine_time"] = lct                           # NaN = drinks caffeine but said "Не пью" (inconsistent)

    alc = {"Не употребляю": 0, "Реже 1 раза в месяц": 0.5 / 30.4, "1-3 раза в месяц": 2 / 30.4,
           "1-2 раза в неделю": 1.5 / 7, "3 раза в неделю и чаще": 3.5 / 7}
    out["alcohol_g"] = df[_find(df, "alcohol")].map(alc) * 2 * STANDARD_DRINK_G   # ~2 drinks per occasion

    sessions = {"Не занимаюсь": 0, "Примерно 1 раз в неделю": 1, "2–3 раза в неделю": 2.5, "4 раза и чаще": 4.5}
    out["moderate_min_wk"] = df[_find(df, "sport")].map(sessions) * SPORT_SESSION_MIN
    out["vigorous_min_wk"] = 0.0
    sit = {"Меньше 4": 3, "4–6": 5, "6–8": 7, "8–10": 9, "Больше 10": 11}
    out["sedentary_min_day"] = df[_find(df, "sitting")].map(sit) * 60

    # targets, computed exactly as for NHANES
    for part in ["wd", "we"]:
        bed = df[_find(df, f"bed_{part}")].map(interval_time)
        wake = df[_find(df, f"wake_{part}")].map(interval_time)
        dur = np.mod(wake - bed, 24)
        out[f"dur_{part}"] = dur
        out[f"mid_{part}"] = np.where(bed < 12, bed + 24, bed) + dur / 2
    out["sleep_hours_wd"] = out["dur_wd"].where(out["dur_wd"].between(3, 14))
    out["short_sleep"] = (out["sleep_hours_wd"] < SHORT_SLEEP_H).astype(float).where(out["sleep_hours_wd"].notna())
    out["social_jetlag_h"] = (out["mid_we"] - out["mid_wd"]).abs()
    out["irregular"] = (out["social_jetlag_h"] >= SJL_THRESHOLD_H).astype(float)
    out["sleep_quality_0_10"] = pd.to_numeric(df[_find(df, "quality")], errors="coerce")
    return out
