"""Save the results of notebook 02 and the trained models in MLflow. Nothing is trained here."""

import ast
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path = [p for p in sys.path if Path(p or ".").resolve() not in (ROOT, ROOT / "mlflow")]

import joblib
import mlflow
import pandas as pd

TASKS = {"T1": "T1_short_sleep", "T2": "T2_sleep_hours", "T3": "T3_irregular"}
NAMES = {
    "ROC-AUC": "test_roc_auc",
    "PR-AUC": "test_pr_auc",
    "F1": "test_f1",
    "MAE (h)": "test_mae_h",
    "RMSE (h)": "test_rmse_h",
    "R2": "test_r2",
}


def first_number(text):
    """Take 0.623 from '0.623 [0.566, 0.681]' or from '0.595 ± 0.020'."""
    return float(str(text).split()[0])


metadata = json.loads((ROOT / "models" / "metadata.json").read_text(encoding="utf-8"))
cv = pd.read_csv(ROOT / "reports" / "cv_results.csv", index_col=[0, 1])
client = mlflow.MlflowClient()

for task, file in TASKS.items():
    name = f"SleepWise {file.replace('_', ' ')}"
    mlflow.set_experiment(name)
    if len(mlflow.search_runs(experiment_names=[name])):
        print(name, "is already saved")
        continue
    test = pd.read_csv(ROOT / "reports" / f"test_metrics_{file}.csv", index_col=0)
    for _, row in cv.loc[task].iterrows():
        with mlflow.start_run(run_name=row["model"]):
            mlflow.set_tag("source", "notebooks/02_models.ipynb")
            mlflow.log_params({k: metadata[k] for k in ["data", "n_train", "n_test", "seed"]})
            mlflow.log_param("model", row["model"])
            if row["best params"] != "-":
                mlflow.log_params(ast.literal_eval(row["best params"]))
            cv_column = "CV MAE (h)" if task == "T2" else "CV ROC-AUC"
            mlflow.log_metric("cv_mae_h" if task == "T2" else "cv_roc_auc", first_number(row[cv_column]))
            for column, metric in NAMES.items():
                if column in test.columns:
                    mlflow.log_metric(metric, first_number(test.loc[row["model"], column]))
            if row["model"] == "XGBoost":
                model = joblib.load(ROOT / "models" / f"{file}_xgb.joblib")
                info = mlflow.xgboost.log_model(
                    model, name="model", registered_model_name=f"sleepwise-{task}"
                )
                client.set_registered_model_alias(
                    f"sleepwise-{task}", "site", info.registered_model_version
                )
    print(name, "saved")
