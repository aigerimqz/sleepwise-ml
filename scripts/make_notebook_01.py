"""Builds notebooks/01_data_pipeline_eda.ipynb (kept as a script so the notebook is easy to regenerate)."""
from pathlib import Path
import nbformat as nbf

nb = nbf.v4.new_notebook()
md, code = nbf.v4.new_markdown_cell, nbf.v4.new_code_cell
cells = [
md("""# 01 · NHANES data pipeline and EDA

**Goal:** turn six NHANES August 2021 – August 2023 files into one table with one row per adult:
model features (meal timing, caffeine, alcohol, activity, profile) and sleep targets (T1–T3).

Feature definitions follow published NHANES chrononutrition studies (Teixeira et al., 2024; Yan et al., 2024).
All the logic lives in `src/sleepwise/data.py`; this notebook runs it and explores the result."""),
code("""import sys, subprocess
from pathlib import Path
ROOT = Path.cwd().parent if Path.cwd().name == "notebooks" else Path.cwd()
sys.path.insert(0, str(ROOT / "src"))

import numpy as np, pandas as pd, matplotlib.pyplot as plt, seaborn as sns
from sleepwise import data as D

RAW, PROC, FIG = ROOT/"data"/"raw", ROOT/"data"/"processed", ROOT/"reports"/"figures"
PROC.mkdir(parents=True, exist_ok=True); FIG.mkdir(parents=True, exist_ok=True)
sns.set_theme(style="whitegrid", context="notebook")
pd.set_option("display.precision", 2)"""),
md("## 1. Load the raw files\nIf a file is missing, `scripts/download_data.py` downloads it from the CDC website."),
code("""if not all((RAW / f"{n}.xpt").exists() for n in D.FILES):
    subprocess.run([sys.executable, str(ROOT/"scripts"/"download_data.py")], check=True)
raw = D.load_raw(RAW)
pd.DataFrame({"file": list(raw), "rows": [len(v) for v in raw.values()], "columns": [v.shape[1] for v in raw.values()]})"""),
md("## 2. Build targets and features, apply cohort filters"),
code("""df, flow = D.build_dataset(raw)
flow"""),
code("""fig, ax = plt.subplots(figsize=(8, 3.6))
ax.barh(flow["step"][::-1], flow["n"][::-1], color="#3d6fb6")
for i, n in enumerate(flow["n"][::-1]):
    ax.text(n, i, f" {n:,}", va="center", fontsize=9)
ax.set_xlabel("participants"); ax.set_title("Participant flow")
plt.tight_layout(); plt.savefig(FIG/"01_participant_flow.png", dpi=200); plt.show()"""),
md("## 3. Leakage check\nNo model input may come from the sleep questionnaire (bed / wake times), the PHQ-9 sleep item, or another target."),
code("""D.leakage_check(D.FEATURES)
print("Leakage check passed for", len(D.FEATURES), "features:", D.FEATURES)"""),
md("## 4. Targets"),
code("""t = pd.DataFrame({
    "N with value": df[D.TARGETS].notna().sum(),
    "mean": df[D.TARGETS].mean(),
})
t"""),
code("""fig, axes = plt.subplots(1, 3, figsize=(13, 3.4))
sns.histplot(df["sleep_hours_wd"], bins=np.arange(2.75, 14.3, 0.5), ax=axes[0], color="#6a4fb3")
axes[0].axvline(7, color="#b4423a", ls="--"); axes[0].set_title("T2: weekday sleep (h); dashed = 7 h")
sns.histplot(df["social_jetlag_h"].dropna(), bins=np.arange(0, 8.25, 0.25), ax=axes[1], color="#2f8f86")
axes[1].axvline(2, color="#b4423a", ls="--"); axes[1].set_title("Social jetlag (h); dashed = 2 h")
prev = pd.Series({"T1 short sleep": df["short_sleep"].mean(), "T3 irregular": df["irregular"].mean()})
prev.plot.bar(ax=axes[2], color=["#3d6fb6", "#c07a1c"], rot=0); axes[2].set_ylim(0, 1)
axes[2].set_title("Share of positive class")
for i, v in enumerate(prev): axes[2].text(i, v + .02, f"{v:.0%}", ha="center")
plt.tight_layout(); plt.savefig(FIG/"02_targets.png", dpi=200); plt.show()"""),
md("## 5. Features"),
code("""summary = df[D.FEATURES].describe(percentiles=[.25, .5, .75]).T[["count", "mean", "25%", "50%", "75%"]]
summary["missing_%"] = 100 * df[D.FEATURES].isna().mean()
summary"""),
code("""def hhmm(h):
    h = h % 24
    return f"{int(h):02d}:{int(round((h % 1) * 60)) % 60:02d}"

fig, axes = plt.subplots(1, 3, figsize=(13, 3.4))
for ax, col, title in [(axes[0], "first_eat_time", "First meal (>= 50 kcal)"),
                       (axes[1], "last_eat_time", "Last meal (>= 50 kcal)"),
                       (axes[2], "eating_window", "Eating window (h)")]:
    sns.histplot(df[col].dropna(), bins=30, ax=ax, color="#3d6fb6"); ax.set_title(title)
for ax in axes[:2]:
    ticks = ax.get_xticks(); ax.set_xticks(ticks); ax.set_xticklabels([hhmm(x) for x in ticks])
plt.tight_layout(); plt.savefig(FIG/"03_meal_timing.png", dpi=200); plt.show()
print("median first meal:", hhmm(df.first_eat_time.median()), "| median last meal:", hhmm(df.last_eat_time.median()))"""),
md("""## 6. First look at associations (Spearman)
Simple rank correlations between each feature and the targets. This is **descriptive only**: it is not causal and not the model."""),
code("""corr = df[D.FEATURES + ["sleep_hours_wd", "social_jetlag_h"]].corr(method="spearman")
corr = corr.loc[D.FEATURES, ["sleep_hours_wd", "social_jetlag_h"]]
fig, ax = plt.subplots(figsize=(5, 6))
sns.heatmap(corr, annot=True, fmt=".2f", cmap="RdBu_r", center=0, vmin=-.3, vmax=.3, ax=ax, cbar=False)
ax.set_title("Spearman correlation with sleep")
plt.tight_layout(); plt.savefig(FIG/"04_spearman.png", dpi=200); plt.show()"""),
md("## 7. Young adults subgroup (18–30)\nHow many participants are close to the student population? Used later for the subgroup experiment."),
code("""young = df[df["age"] <= 30]
print(f"18-30 years: n = {len(young)}  | short sleep {young.short_sleep.mean():.0%}  | irregular {young.irregular.mean():.0%}")
print(f"31-60 years: n = {len(df) - len(young)}  | short sleep {df[df.age > 30].short_sleep.mean():.0%}  | irregular {df[df.age > 30].irregular.mean():.0%}")"""),
md("## 8. Save the dataset"),
code("""cols = ["SEQN"] + D.FEATURES + D.TARGETS + ["energy_kcal"]
df[cols].to_csv(PROC/"sleepwise_dataset.csv", index=False)
flow.to_csv(PROC/"participant_flow.csv", index=False)
print("saved", PROC/"sleepwise_dataset.csv", df[cols].shape)"""),
]
nb["cells"] = cells
nb["metadata"]["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
out = Path(__file__).resolve().parents[1] / "notebooks" / "01_data_pipeline_eda.ipynb"
nbf.write(nb, out)
print("written", out)
