"""Model definitions, validation and evaluation helpers for SleepWise."""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.dummy import DummyClassifier, DummyRegressor
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.metrics import (average_precision_score, brier_score_loss, f1_score, mean_absolute_error,
                             mean_squared_error, r2_score, roc_auc_score)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier, XGBRegressor

SEED = 42


def classifiers(pos_weight: float) -> dict:
    """name -> (estimator, small hyper-parameter grid). Imputation/scaling live inside the pipeline,
    so they are fitted on training folds only (no preprocessing leakage)."""
    return {
        "Dummy": (DummyClassifier(strategy="prior"), {}),
        "Logistic regression": (Pipeline([
            ("impute", SimpleImputer(strategy="median")),
            ("scale", StandardScaler()),
            ("model", LogisticRegression(class_weight="balanced", max_iter=2000))]),
            {"model__C": [0.01, 0.1, 1.0]}),
        "Random forest": (Pipeline([
            ("impute", SimpleImputer(strategy="median")),
            ("model", RandomForestClassifier(n_estimators=300, class_weight="balanced_subsample",
                                             n_jobs=2, random_state=SEED))]),
            {"model__max_depth": [4, 8], "model__min_samples_leaf": [10, 30]}),
        "XGBoost": (XGBClassifier(n_estimators=300, subsample=0.8, colsample_bytree=0.8,
                                  scale_pos_weight=pos_weight, eval_metric="logloss",
                                  n_jobs=2, random_state=SEED),
                    {"max_depth": [2, 3, 4], "learning_rate": [0.03, 0.1]}),
    }


def regressors() -> dict:
    return {
        "Dummy": (DummyRegressor(strategy="mean"), {}),
        "Ridge regression": (Pipeline([
            ("impute", SimpleImputer(strategy="median")),
            ("scale", StandardScaler()),
            ("model", Ridge())]),
            {"model__alpha": [1.0, 10.0, 100.0]}),
        "Random forest": (Pipeline([
            ("impute", SimpleImputer(strategy="median")),
            ("model", RandomForestRegressor(n_estimators=300, n_jobs=2, random_state=SEED))]),
            {"model__max_depth": [4, 8], "model__min_samples_leaf": [10, 30]}),
        "XGBoost": (XGBRegressor(n_estimators=300, subsample=0.8, colsample_bytree=0.8,
                                 n_jobs=2, random_state=SEED),
                    {"max_depth": [2, 3, 4], "learning_rate": [0.03, 0.1]}),
    }


def bootstrap_ci(y_true, y_pred, metric, n_boot: int = 1000, seed: int = SEED, stratified: bool = False):
    """Point estimate and 95% percentile bootstrap CI of a metric on the test set."""
    y_true, y_pred = np.asarray(y_true), np.asarray(y_pred)
    rng = np.random.default_rng(seed)
    n = len(y_true)
    stats = []
    for _ in range(n_boot):
        if stratified:
            idx = np.concatenate([rng.choice(np.where(y_true == c)[0], size=(y_true == c).sum())
                                  for c in np.unique(y_true)])
        else:
            idx = rng.integers(0, n, n)
        stats.append(metric(y_true[idx], y_pred[idx]))
    return metric(y_true, y_pred), np.percentile(stats, 2.5), np.percentile(stats, 97.5)


def best_f1_threshold(y_true, proba) -> float:
    grid = np.linspace(0.05, 0.95, 91)
    scores = [f1_score(y_true, proba >= t, zero_division=0) for t in grid]
    return float(grid[int(np.argmax(scores))])


def classification_report_ci(y_true, proba, threshold) -> dict:
    out = {}
    for name, fn, stratified in [
        ("ROC-AUC", roc_auc_score, True),
        ("PR-AUC", average_precision_score, True),
        ("Brier", brier_score_loss, False),
    ]:
        out[name] = bootstrap_ci(y_true, proba, fn, stratified=stratified)
    out["F1"] = bootstrap_ci(y_true, (np.asarray(proba) >= threshold).astype(int),
                             lambda a, b: f1_score(a, b, zero_division=0), stratified=True)
    return out


def regression_report_ci(y_true, pred) -> dict:
    return {
        "MAE (h)": bootstrap_ci(y_true, pred, mean_absolute_error),
        "RMSE (h)": bootstrap_ci(y_true, pred, lambda a, b: float(np.sqrt(mean_squared_error(a, b)))),
        "R2": bootstrap_ci(y_true, pred, r2_score),
    }


def fmt(t) -> str:
    est, lo, hi = t
    return f"{est:.3f} [{lo:.3f}, {hi:.3f}]"


def ci_table(reports: dict) -> pd.DataFrame:
    return pd.DataFrame({m: {k: fmt(v) for k, v in r.items()} for m, r in reports.items()}).T
