"""Builds notebooks/04_survey_external_validation.ipynb."""
from pathlib import Path
import nbformat as nbf

nb = nbf.v4.new_notebook()
md, code = nbf.v4.new_markdown_cell, nbf.v4.new_code_cell
cells = [
md("""# 04 · External validation on KBTU students (pilot)

An anonymous Google Form (December 2026) asked students the same habits as the model's features, plus weekday and weekend sleep times.

**The survey is an external test set only.** Models are trained on NHANES; nothing is trained, tuned or thresholded on the survey.

Differences from NHANES that limit the comparison:
- answers are intervals (midpoints are used) and describe a *usual* day, while NHANES diet is one recalled day;
- BMI was not asked, so models are retrained on NHANES **without BMI** for this check;
- sport frequency replaces NHANES activity minutes (sessions × 45 min, counted as moderate activity);
- caffeine per serving is approximate (coffee 95 mg, tea 40 mg, energy drink 80 mg);
- convenience sample of ~100 students: wide confidence intervals, a pilot rather than proof."""),
code("""import sys, json
from pathlib import Path
ROOT = Path.cwd().parent if Path.cwd().name == "notebooks" else Path.cwd()
sys.path.insert(0, str(ROOT / "src"))

import numpy as np, pandas as pd, matplotlib.pyplot as plt, seaborn as sns
from sklearn.metrics import roc_auc_score, mean_absolute_error
from sleepwise.data import FEATURES
from sleepwise import modeling as M, survey as S

PROC, FIG, REP, MOD = ROOT/"data"/"processed", ROOT/"reports"/"figures", ROOT/"reports", ROOT/"models"
sns.set_theme(style="whitegrid")
nh = pd.read_csv(PROC/"sleepwise_dataset.csv")
split = pd.read_csv(PROC/"split.csv")
train, test = nh[split.split.eq("train").values], nh[split.split.eq("test").values]
meta = json.loads((MOD/"metadata.json").read_text())"""),
md("## 1. Clean the survey"),
code("""raw = pd.read_csv(ROOT/"data"/"survey"/"survey_raw.csv")
ans, flow = S.clean(raw)
sv = S.to_features(ans)
sv.drop(columns=[c for c in sv.columns if c.startswith(("dur_", "mid_"))]).to_csv(ROOT/"data"/"survey"/"survey_features.csv", index=False)
pd.DataFrame(flow, columns=["step", "n"])"""),
md("## 2. How different are KBTU students from NHANES adults?"),
code("""def hhmm(h): h = h % 24; return f"{int(h):02d}:{int(round((h % 1) * 60)) % 60:02d}"
def describe(d):
    return {"n": len(d), "median first meal": hhmm(d.first_eat_time.median()), "median last meal": hhmm(d.last_eat_time.median()),
            "eat after 21:00": f"{d.ate_after_21.mean():.0%}", "median caffeine, mg": round(d.caffeine_mg.median()),
            "weekday sleep, h (mean)": round(d.sleep_hours_wd.mean(), 2), "short sleep (<7 h)": f"{d.short_sleep.mean():.0%}",
            "social jetlag, h (mean)": round(d.social_jetlag_h.mean(), 2), "irregular (>=2 h)": f"{d.irregular.mean():.0%}"}
comp = pd.DataFrame({"NHANES 18-60": describe(nh), "NHANES 18-30": describe(nh[nh.age <= 30]), "KBTU students": describe(sv)})
comp.to_csv(REP/"survey_vs_nhanes.csv"); comp"""),
code("""fig, axes = plt.subplots(1, 3, figsize=(14, 3.6))
groups = [("NHANES 18-60", nh, "#9aa3b5"), ("NHANES 18-30", nh[nh.age <= 30], "#3d6fb6"), ("KBTU students", sv, "#c07a1c")]
for ax, col, title in [(axes[0], "last_eat_time", "Last meal (clock time)"),
                       (axes[1], "sleep_hours_wd", "Weekday sleep (h)"),
                       (axes[2], "social_jetlag_h", "Social jetlag (h)")]:
    for name, d, c in groups:
        kw = dict(fill=True, alpha=.15) if name == "KBTU students" else dict(fill=False)
        sns.kdeplot(d[col].dropna(), ax=ax, label=name, color=c, lw=2.2, **kw)
    ax.set_title(title); ax.set_xlabel("")
axes[0].set_xlim(16, 27); axes[0].set_xticks([18, 21, 24, 27]); axes[0].set_xticklabels([hhmm(x) for x in [18, 21, 24, 27]])
axes[1].set_xlim(2, 13); axes[2].set_xlim(0, 8)
axes[2].axvline(2, color="#b4423a", ls="--", lw=1); axes[1].axvline(7, color="#b4423a", ls="--", lw=1)
axes[0].legend(fontsize=8)
plt.tight_layout(); plt.savefig(FIG/"11_survey_vs_nhanes.png", dpi=200); plt.show()"""),
md("""## 3. Models without BMI (BMI was not asked)
Same model types and hyper-parameters as in notebook 02, retrained on the NHANES training set without `bmi`.
First we check on the NHANES test set how much removing BMI costs, then we evaluate on the students."""),
code("""F = [f for f in FEATURES if f != "bmi"]
rows, preds = [], {}
for task, target in [("T1_short_sleep", "short_sleep"), ("T3_irregular", "irregular")]:
    tr = train.dropna(subset=[target]); y = tr[target].astype(int)
    cands = M.classifiers((y == 0).sum() / (y == 1).sum())
    models = {"Logistic regression": cands["Logistic regression"][0].set_params(model__C=0.01),
              "XGBoost": cands["XGBoost"][0].set_params(**meta["models"][task]["params"])}
    for name, m in models.items():
        m.fit(tr[F], y)
        te = test.dropna(subset=[target]); s = sv.dropna(subset=[target])
        p_te, p_sv = m.predict_proba(te[F])[:, 1], m.predict_proba(s[F])[:, 1]
        preds[(task, name)] = (s[target].astype(int).values, p_sv)
        rows.append({"task": task, "model": name,
                     "NHANES test ROC-AUC": M.fmt(M.bootstrap_ci(te[target].astype(int), p_te, roc_auc_score, stratified=True)),
                     "KBTU ROC-AUC": M.fmt(M.bootstrap_ci(s[target].astype(int), p_sv, roc_auc_score, stratified=True)),
                     "KBTU n (positive)": f"{len(s)} ({int(s[target].sum())})",
                     "KBTU mean predicted risk": f"{p_sv.mean():.0%}", "KBTU observed rate": f"{s[target].mean():.0%}"})

tr = train.dropna(subset=["sleep_hours_wd"])
for name, m in {"Dummy (NHANES mean)": M.regressors()["Dummy"][0],
                "XGBoost": M.regressors()["XGBoost"][0].set_params(**meta["models"]["T2_sleep_hours"]["params"])}.items():
    m.fit(tr[F], tr.sleep_hours_wd)
    s = sv.dropna(subset=["sleep_hours_wd"])
    rows.append({"task": "T2_sleep_hours", "model": name,
                 "NHANES test ROC-AUC": "MAE " + M.fmt(M.bootstrap_ci(test.sleep_hours_wd, m.predict(test[F]), mean_absolute_error)),
                 "KBTU ROC-AUC": "MAE " + M.fmt(M.bootstrap_ci(s.sleep_hours_wd, m.predict(s[F]), mean_absolute_error)),
                 "KBTU n (positive)": str(len(s)), "KBTU mean predicted risk": f"{m.predict(s[F]).mean():.2f} h",
                 "KBTU observed rate": f"{s.sleep_hours_wd.mean():.2f} h"})
ext = pd.DataFrame(rows); ext.to_csv(REP/"survey_external_validation.csv", index=False); ext"""),
md("""## 4. Extra survey questions (not used by the model)
Sleep quality (0–10) has no counterpart in NHANES 2021–2023, so it is shown only descriptively; it can become a target in the diploma."""),
code("""print(f"mean sleep quality: {sv.sleep_quality_0_10.mean():.1f} / 10")
print(sv[["sleep_quality_0_10", "sleep_hours_wd", "social_jetlag_h", "last_eat_time", "caffeine_mg"]]
      .corr(method="spearman")["sleep_quality_0_10"].drop("sleep_quality_0_10").round(2))"""),
]
nb["cells"] = cells
nb["metadata"]["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
out = Path(__file__).resolve().parents[1] / "notebooks" / "04_survey_external_validation.ipynb"
nbf.write(nb, out)
print("written", out)
