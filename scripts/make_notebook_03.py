"""Builds notebooks/03_explain_whatif.ipynb."""
from pathlib import Path
import nbformat as nbf

nb = nbf.v4.new_notebook()
md, code = nbf.v4.new_markdown_cell, nbf.v4.new_code_cell
cells = [
md("""# 03 · Explanations (SHAP) and what-if analysis

**Which model is explained.** In notebook 02 Logistic regression, Random forest and XGBoost are statistically
indistinguishable on the test set (all 95% CIs overlap). We explain **XGBoost** because it handles missing values natively
and gives exact, fast TreeSHAP values; the conclusions below are about associations learned from observational data,
**not causal effects**.

Steps
1. Global SHAP: which features matter overall (T1, T3).
2. Stability: are the top features the same across the 5 cross-validation folds? (RQ2)
3. Local explanation for one person.
4. What-if: change one habit, predict again; compare the direction with published evidence (RQ3)."""),
code("""import sys, json
from pathlib import Path
ROOT = Path.cwd().parent if Path.cwd().name == "notebooks" else Path.cwd()
sys.path.insert(0, str(ROOT / "src"))

import numpy as np, pandas as pd, matplotlib.pyplot as plt, seaborn as sns, joblib, shap
from sklearn.model_selection import StratifiedKFold
from sleepwise.data import FEATURES, NON_MODIFIABLE
from sleepwise import modeling as M

PROC, FIG, REP, MOD = ROOT/"data"/"processed", ROOT/"reports"/"figures", ROOT/"reports", ROOT/"models"
sns.set_theme(style="whitegrid")
df = pd.read_csv(PROC/"sleepwise_dataset.csv")
split = pd.read_csv(PROC/"split.csv")
train, test = df[split.split.eq("train").values], df[split.split.eq("test").values]
meta = json.loads((MOD/"metadata.json").read_text())
models = {t: joblib.load(MOD/f"{t}_xgb.joblib") for t in meta["models"]}
print({t: meta["models"][t]["params"] for t in meta["models"]})"""),
md("## 1. Global SHAP"),
code("""shap_vals = {}
for task, title, fname in [("T1_short_sleep", "T1 short sleep (log-odds)", "07_shap_T1.png"),
                           ("T3_irregular", "T3 irregular schedule (log-odds)", "07_shap_T3.png"),
                           ("T2_sleep_hours", "T2 sleep duration (hours)", "07_shap_T2.png")]:
    explainer = shap.TreeExplainer(models[task])
    sv = explainer(test[FEATURES])
    shap_vals[task] = sv
    plt.figure()
    shap.plots.beeswarm(sv, max_display=10, show=False)
    plt.title(title); plt.tight_layout(); plt.savefig(FIG/fname, dpi=200, bbox_inches="tight"); plt.show()"""),
code("""imp = pd.DataFrame({t: np.abs(shap_vals[t].values).mean(0) for t in shap_vals}, index=FEATURES)
imp = imp.div(imp.sum()).mul(100).round(1).sort_values("T1_short_sleep", ascending=False)
imp.columns = ["T1 %", "T3 %", "T2 %"]
imp.to_csv(REP/"shap_importance.csv"); imp"""),
md("""## 2. Stability of the top features across folds (RQ2)
For each of the 5 folds we refit XGBoost (same hyper-parameters) on the fold's training part and compute mean |SHAP| on its validation part."""),
code("""def fold_ranks(task, target):
    d = train.dropna(subset=[target])
    X, y = d[FEATURES], d[target].astype(int)
    cv = StratifiedKFold(5, shuffle=True, random_state=M.SEED)
    tops, ranks = [], []
    for k, (a, b) in enumerate(cv.split(X, y)):
        ya = y.iloc[a]
        m = M.classifiers((ya == 0).sum() / (ya == 1).sum())["XGBoost"][0].set_params(**meta["models"][task]["params"])
        m.fit(X.iloc[a], ya)
        s = np.abs(shap.TreeExplainer(m)(X.iloc[b]).values).mean(0)
        r = pd.Series(s, index=FEATURES).rank(ascending=False)
        ranks.append(r.rename(f"fold {k+1}")); tops.append(set(r[r <= 5].index))
    ranks = pd.concat(ranks, axis=1)
    core = set.intersection(*tops)
    jac = np.mean([len(tops[i] & tops[j]) / len(tops[i] | tops[j]) for i in range(5) for j in range(i + 1, 5)])
    return ranks, core, jac

stab = {}
for task, target in [("T1_short_sleep", "short_sleep"), ("T3_irregular", "irregular")]:
    ranks, core, jac = fold_ranks(task, target)
    stab[task] = ranks
    print(f"{task}: features in the top-5 of all 5 folds = {sorted(core)} | mean Jaccard of top-5 sets = {jac:.2f}")"""),
code("""fig, axes = plt.subplots(1, 2, figsize=(12, 5))
for ax, task in zip(axes, stab):
    r = stab[task].loc[stab[task].mean(axis=1).sort_values().index]
    sns.heatmap(r, annot=True, fmt=".0f", cmap="Blues_r", cbar=False, ax=ax, vmin=1, vmax=15)
    ax.set_title(f"{task}: SHAP rank per fold (1 = most important)")
plt.tight_layout(); plt.savefig(FIG/"08_shap_stability.png", dpi=200); plt.show()"""),
md("## 3. Local explanation for one person (as the web app would show it)"),
code("""def hhmm(h): h = h % 24; return f"{int(h):02d}:{int(round((h % 1) * 60)) % 60:02d}"
p1 = models["T1_short_sleep"].predict_proba(test[FEATURES])[:, 1]
i = int(np.argsort(p1)[-15])                       # a person with high predicted risk
person = test.iloc[i]
sv = shap_vals["T1_short_sleep"][i]
contrib = pd.Series(sv.values, index=FEATURES).sort_values(key=abs, ascending=False)
print(f"predicted p(short sleep) = {p1[i]:.2f} | actual weekday sleep = {person.sleep_hours_wd} h")
print("top-3 factors:")
for f in contrib.index[:3]:
    v = person[f]; shown = hhmm(v) if "time" in f else round(v, 1)
    tag = "" if f not in NON_MODIFIABLE else "  (not changeable, no tip)"
    print(f"  {f} = {shown}: {'raises' if contrib[f] > 0 else 'lowers'} risk{tag}")
plt.figure(); shap.plots.waterfall(sv, max_display=8, show=False)
plt.tight_layout(); plt.savefig(FIG/"09_local_explanation.png", dpi=200, bbox_inches="tight"); plt.show()"""),
md("""## 4. What-if analysis (RQ3)
Each scenario changes one habit for the people it applies to, keeps everything else fixed, and predicts again.
Related features are updated together (e.g. an earlier last meal also changes the eating window).
The result is the **average change in the model's prediction**, a model estimate, **not** a guaranteed effect."""),
code("""def s_caffeine_time(d):
    m = (d.no_caffeine == 0) & (d.last_caffeine_time > 14); d = d.copy(); d.loc[m, "last_caffeine_time"] = 14.0; return d, m
def s_caffeine_half(d):
    m = d.caffeine_mg > 0; d = d.copy(); d.loc[m, "caffeine_mg"] = d.loc[m, "caffeine_mg"] / 2; return d, m
def s_last_meal(d):
    m = d.last_eat_time > 19.5; d = d.copy()
    d.loc[m, "last_eat_time"] = np.maximum(19.5, d.loc[m, "first_eat_time"])
    d["eating_window"] = d.last_eat_time - d.first_eat_time; d["ate_after_21"] = (d.last_eat_time >= 21).astype(int); return d, m
def s_alcohol(d):
    m = d.alcohol_g > 0; d = d.copy(); d.loc[m, "alcohol_g"] = 0.0; return d, m
def s_activity(d):
    m = d.moderate_min_wk.fillna(0) < 150; d = d.copy(); d.loc[m, "moderate_min_wk"] = 150.0; return d, m

scenarios = {"last caffeine no later than 14:00": (s_caffeine_time, "decrease (strong evidence)"),
             "caffeine amount halved": (s_caffeine_half, "decrease (strong evidence)"),
             "last meal no later than 19:30": (s_last_meal, "decrease (mixed evidence)"),
             "no alcohol": (s_alcohol, "decrease (strong evidence)"),
             "moderate activity raised to 150 min/wk": (s_activity, "unclear in our sources")}

rng = np.random.default_rng(M.SEED)
def mean_ci(x):
    boots = [rng.choice(x, len(x)).mean() for _ in range(1000)]
    return x.mean(), np.percentile(boots, 2.5), np.percentile(boots, 97.5)

rows = []
X = test[FEATURES]
base1 = models["T1_short_sleep"].predict_proba(X)[:, 1]; base2 = models["T2_sleep_hours"].predict(X)
for name, (fn, expected) in scenarios.items():
    Xs, m = fn(test[FEATURES])
    d1 = (models["T1_short_sleep"].predict_proba(Xs[FEATURES])[:, 1] - base1)[m.values]
    d2 = (models["T2_sleep_hours"].predict(Xs[FEATURES]) - base2)[m.values] * 60
    e1, e2 = mean_ci(d1), mean_ci(d2)
    rows.append({"scenario": name, "people affected": int(m.sum()),
                 "Δ p(short sleep), pp": f"{100*e1[0]:+.1f} [{100*e1[1]:+.1f}, {100*e1[2]:+.1f}]",
                 "Δ sleep, min": f"{e2[0]:+.1f} [{e2[1]:+.1f}, {e2[2]:+.1f}]",
                 "model direction (risk)": "decrease" if e1[2] < 0 else ("increase" if e1[1] > 0 else "no clear change"),
                 "literature": expected, "_d1": e1})
wi = pd.DataFrame(rows)
wi.drop(columns="_d1").to_csv(REP/"whatif.csv", index=False)
wi.drop(columns="_d1")"""),
code("""fig, ax = plt.subplots(figsize=(9.5, 3.6))
est = [100 * r[0] for r in wi._d1]; lo = [100 * (r[0] - r[1]) for r in wi._d1]; hi = [100 * (r[2] - r[0]) for r in wi._d1]
ax.barh(wi.scenario, est, xerr=[lo, hi], color="#c07a1c", capsize=4); ax.axvline(0, color="#333", lw=1)
ax.set_xlabel("average change in predicted risk of short sleep, percentage points (95% CI)")
ax.set_title("What-if: model estimates, not causal effects"); ax.invert_yaxis()
plt.tight_layout(); plt.savefig(FIG/"10_whatif.png", dpi=200); plt.show()"""),
]
nb["cells"] = cells
nb["metadata"]["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
out = Path(__file__).resolve().parents[1] / "notebooks" / "03_explain_whatif.ipynb"
nbf.write(nb, out)
print("written", out)
