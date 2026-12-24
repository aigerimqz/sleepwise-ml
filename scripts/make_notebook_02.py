"""Builds notebooks/02_models.ipynb."""
from pathlib import Path
import nbformat as nbf

nb = nbf.v4.new_notebook()
md, code = nbf.v4.new_markdown_cell, nbf.v4.new_code_cell
cells = [
md("""# 02 · Models for T1–T3

| Task | Target | Type | Main metric |
|---|---|---|---|
| T1 | short sleep: weekday sleep < 7 h | classification | ROC-AUC |
| T2 | weekday sleep duration (h) | regression | MAE |
| T3 | irregular schedule: social jetlag ≥ 2 h | classification | ROC-AUC |

**Protocol**
1. One stratified 80/20 split (same people in the test set for all tasks); the test set is used **once**, at the end.
2. Model ladder on the same features and splits: Dummy → Logistic/Ridge → Random Forest → XGBoost.
3. Hyper-parameters chosen with 5-fold cross-validation on the training set only.
4. Test metrics with 95% bootstrap confidence intervals (1000 resamples).
5. Classification threshold chosen on out-of-fold training predictions (max F1), then frozen."""),
code("""import sys, json, time
from pathlib import Path
ROOT = Path.cwd().parent if Path.cwd().name == "notebooks" else Path.cwd()
sys.path.insert(0, str(ROOT / "src"))

import numpy as np, pandas as pd, matplotlib.pyplot as plt, seaborn as sns, joblib
from sklearn.model_selection import train_test_split, StratifiedKFold, KFold, GridSearchCV, cross_val_predict
from sklearn.metrics import roc_curve, roc_auc_score
from sleepwise.data import FEATURES, NON_MODIFIABLE
from sleepwise import modeling as M

PROC, FIG, REP, MOD = ROOT/"data"/"processed", ROOT/"reports"/"figures", ROOT/"reports", ROOT/"models"
MOD.mkdir(exist_ok=True)
sns.set_theme(style="whitegrid")
df = pd.read_csv(PROC/"sleepwise_dataset.csv")
print(df.shape)"""),
md("## 1. Train / test split"),
code("""train_idx, test_idx = train_test_split(df.index, test_size=0.2, stratify=df["short_sleep"], random_state=M.SEED)
split = pd.Series("train", index=df.index); split[test_idx] = "test"
pd.DataFrame({"SEQN": df["SEQN"], "split": split}).to_csv(PROC/"split.csv", index=False)
train, test = df.loc[train_idx], df.loc[test_idx]
print(f"train {len(train)}, test {len(test)} | short sleep: train {train.short_sleep.mean():.1%}, test {test.short_sleep.mean():.1%}")"""),
md("## 2. Training loop"),
code("""def run_classification(target):
    tr, te = train.dropna(subset=[target]), test.dropna(subset=[target])
    X, y, Xt, yt = tr[FEATURES], tr[target].astype(int), te[FEATURES], te[target].astype(int)
    pos_weight = (y == 0).sum() / (y == 1).sum()
    cv = StratifiedKFold(5, shuffle=True, random_state=M.SEED)
    rows, reports, fitted, probas = [], {}, {}, {}
    for name, (est, grid) in M.classifiers(pos_weight).items():
        t0 = time.time()
        gs = GridSearchCV(est, grid, cv=cv, scoring="roc_auc", n_jobs=1).fit(X, y)
        best = gs.best_estimator_
        oof = cross_val_predict(gs.best_estimator_, X, y, cv=cv, method="predict_proba")[:, 1]
        thr = M.best_f1_threshold(y, oof) if name != "Dummy" else 0.5
        p = best.predict_proba(Xt)[:, 1]
        i = gs.best_index_
        rows.append({"model": name, "best params": gs.best_params_ or "-",
                     "CV ROC-AUC": f"{gs.cv_results_['mean_test_score'][i]:.3f} ± {gs.cv_results_['std_test_score'][i]:.3f}",
                     "threshold": round(thr, 2), "time (s)": round(time.time() - t0, 1)})
        reports[name] = M.classification_report_ci(yt, p, thr)
        fitted[name], probas[name] = (best, thr, gs.best_params_), p
    return pd.DataFrame(rows), reports, fitted, probas, yt

def run_regression(target):
    tr, te = train.dropna(subset=[target]), test.dropna(subset=[target])
    X, y, Xt, yt = tr[FEATURES], tr[target], te[FEATURES], te[target]
    cv = KFold(5, shuffle=True, random_state=M.SEED)
    rows, reports, fitted, preds = [], {}, {}, {}
    for name, (est, grid) in M.regressors().items():
        t0 = time.time()
        gs = GridSearchCV(est, grid, cv=cv, scoring="neg_mean_absolute_error", n_jobs=1).fit(X, y)
        p = gs.best_estimator_.predict(Xt)
        i = gs.best_index_
        rows.append({"model": name, "best params": gs.best_params_ or "-",
                     "CV MAE (h)": f"{-gs.cv_results_['mean_test_score'][i]:.3f} ± {gs.cv_results_['std_test_score'][i]:.3f}",
                     "time (s)": round(time.time() - t0, 1)})
        reports[name] = M.regression_report_ci(yt, p)
        fitted[name], preds[name] = (gs.best_estimator_, None, gs.best_params_), p
    return pd.DataFrame(rows), reports, fitted, preds, yt"""),
md("## 3. T1 · Short sleep (< 7 h)"),
code("""cv1, rep1, fit1, prob1, y1 = run_classification("short_sleep")
cv1"""),
code("""t1 = M.ci_table(rep1); t1"""),
md("## 4. T2 · Weekday sleep duration"),
code("""cv2, rep2, fit2, pred2, y2 = run_regression("sleep_hours_wd")
cv2"""),
code("""t2 = M.ci_table(rep2); t2"""),
md("## 5. T3 · Irregular sleep schedule (social jetlag ≥ 2 h)"),
code("""cv3, rep3, fit3, prob3, y3 = run_classification("irregular")
cv3"""),
code("""t3 = M.ci_table(rep3); t3"""),
code("""for name, t in [("T1_short_sleep", t1), ("T2_sleep_hours", t2), ("T3_irregular", t3)]:
    t.to_csv(REP/f"test_metrics_{name}.csv")
pd.concat({"T1": cv1, "T2": cv2, "T3": cv3}).to_csv(REP/"cv_results.csv")"""),
md("## 6. Model comparison on the test set (95% CI)"),
code("""fig, axes = plt.subplots(1, 3, figsize=(14, 3.8))
for ax, rep, metric, title in [(axes[0], rep1, "ROC-AUC", "T1 short sleep · ROC-AUC"),
                               (axes[1], rep2, "MAE (h)", "T2 sleep duration · MAE (h, lower is better)"),
                               (axes[2], rep3, "ROC-AUC", "T3 irregular · ROC-AUC")]:
    names = list(rep)
    est = [rep[n][metric][0] for n in names]
    err = np.array([[rep[n][metric][0] - rep[n][metric][1], rep[n][metric][2] - rep[n][metric][0]] for n in names]).T
    colors = ["#9aa3b5", "#3d6fb6", "#2f8f86", "#6a4fb3"]
    ax.barh(names, est, xerr=err, color=colors, capsize=4)
    for i, v in enumerate(est): ax.text(v, i + 0.28, f"{v:.3f}", fontsize=9)
    if metric == "ROC-AUC": ax.axvline(0.5, color="#b4423a", ls="--", lw=1); ax.set_xlim(0.4, 0.8)
    ax.set_title(title, fontsize=11); ax.invert_yaxis()
plt.tight_layout(); plt.savefig(FIG/"05_model_comparison.png", dpi=200); plt.show()"""),
code("""fig, axes = plt.subplots(1, 2, figsize=(10, 4.2))
for ax, probs, yt, title in [(axes[0], prob1, y1, "T1 short sleep"), (axes[1], prob3, y3, "T3 irregular schedule")]:
    for name, c in zip(probs, ["#9aa3b5", "#3d6fb6", "#2f8f86", "#6a4fb3"]):
        fpr, tpr, _ = roc_curve(yt, probs[name])
        ax.plot(fpr, tpr, color=c, lw=2 if name == "XGBoost" else 1.3, label=f"{name} ({roc_auc_score(yt, probs[name]):.3f})")
    ax.plot([0, 1], [0, 1], ls="--", color="#bbb"); ax.set_title(f"ROC on the test set · {title}")
    ax.set_xlabel("false positive rate"); ax.set_ylabel("true positive rate"); ax.legend(fontsize=8, loc="lower right")
plt.tight_layout(); plt.savefig(FIG/"06_roc_test.png", dpi=200); plt.show()"""),
md("""## 7. Experiment: does a narrower population help?
Supervisor's hypothesis: a model trained on a narrower, more similar group (young adults) should work better for that group.
We train XGBoost (same hyper-parameters as above) on **all adults** vs **only 18–30**, and evaluate both on the **18–30 part of the test set**."""),
code("""params = fit1["XGBoost"][2]
young_test = test[test.age <= 30]
res = {}
for label, tr in [("trained on 18-60", train), ("trained on 18-30 only", train[train.age <= 30])]:
    y = tr.short_sleep.astype(int)
    m = M.classifiers((y == 0).sum() / (y == 1).sum())["XGBoost"][0].set_params(**params).fit(tr[FEATURES], y)
    p = m.predict_proba(young_test[FEATURES])[:, 1]
    res[label] = {"n train": len(tr), "ROC-AUC on test 18-30": M.fmt(M.bootstrap_ci(young_test.short_sleep.astype(int), p, roc_auc_score, stratified=True))}
print(f"test 18-30: n = {len(young_test)}, short sleep = {young_test.short_sleep.mean():.1%}")
pd.DataFrame(res).T"""),
md("## 8. Save models and metadata (used by the explanation notebook and the API)"),
code("""meta = {"data": "NHANES August 2021 - August 2023, adults 18-60", "n_train": int(len(train)), "n_test": int(len(test)),
        "seed": M.SEED, "features": FEATURES, "non_modifiable": NON_MODIFIABLE,
        "feature_ranges": {f: [float(df[f].quantile(0.01)), float(df[f].quantile(0.99))] for f in FEATURES}, "models": {}}
for task, fitted, rep in [("T1_short_sleep", fit1, rep1), ("T2_sleep_hours", fit2, rep2), ("T3_irregular", fit3, rep3)]:
    model, thr, params = fitted["XGBoost"]
    joblib.dump(model, MOD/f"{task}_xgb.joblib")
    meta["models"][task] = {"algorithm": "XGBoost", "params": params, "threshold": thr,
                            "test_metrics": {k: [round(float(x), 4) for x in v] for k, v in rep["XGBoost"].items()}}
(MOD/"metadata.json").write_text(json.dumps(meta, indent=2))
print("saved:", sorted(p.name for p in MOD.iterdir()))"""),
]
nb["cells"] = cells
nb["metadata"]["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
out = Path(__file__).resolve().parents[1] / "notebooks" / "02_models.ipynb"
nbf.write(nb, out)
print("written", out)
