# SleepWise

Explainable prediction of short sleep, sleep duration and irregular sleep schedule
from meal timing, caffeine, alcohol, physical activity and basic profile.
Machine Learning final project, KBTU, December 2026.

Data: NHANES August 2021 – August 2023 (CDC, public). Adults aged 18–60.

## Run

```bash
pip install -r requirements.txt
python scripts/download_data.py          # downloads 6 .xpt files into data/raw/
jupyter notebook notebooks/              # run notebooks in order: 01, 02, ...
```

## Web app

```bash
python -m uvicorn api.main:app
```

Open http://127.0.0.1:8000 in the browser. The built site is in `frontend/dist`, so Node.js is not needed to run it.
API description: http://127.0.0.1:8000/docs

To change the site, install Node.js, keep the API running and use a second terminal:

```bash
cd frontend
npm install
npm run dev        # development version on http://localhost:5173
npm run build      # updates frontend/dist
```

Tests: `python -m pytest tests`

Caffeine and alcohol are converted from everyday units: a cup of coffee is 95 mg of caffeine, a cup of tea is 47 mg, one drink is 14 g of alcohol.

## Docker

Install and start Docker Desktop, then run:

```bash
docker compose up --build
```

| Address | What it is |
|---|---|
| http://localhost:8000 | site |
| http://localhost:8000/docs | API in Swagger: `/health`, `/predict`, `/whatif` |
| http://localhost:5000 | MLflow: experiments and Model Registry |

The first start takes several minutes. `Ctrl+C` stops everything, `docker compose down` removes the containers. The data stays in Docker volumes.

- `app`: site and API
- `mlflow`: tracking server with a SQLite database
- `log-models`: runs once and saves the parameters, metrics and models from notebook 02 in MLflow, it does not train again
- `batch`: every 5 minutes reads new people from SQLite (table `input_data`), predicts and writes to the table `predictions`. New data is simulated with people from the test set, 50 at a time

See the last batch predictions:

```bash
docker compose exec batch python -c "import sqlite3; print(*sqlite3.connect('/data/sleepwise.db').execute('SELECT * FROM predictions ORDER BY id DESC LIMIT 5'), sep='\n')"
```

## Structure

| Path | What it is |
|---|---|
| `src/sleepwise/data.py` | data pipeline: targets, features, cohort filters, leakage check |
| `notebooks/01_data_pipeline_eda.ipynb` | runs the pipeline, participant flow, EDA figures |
| `notebooks/02_models.ipynb` | model ladder for T1–T3, 5-fold CV, test metrics with 95% CI, age-subgroup experiment |
| `notebooks/03_explain_whatif.ipynb` | SHAP (global, fold stability, one person) and what-if analysis |
| `notebooks/04_evaluation.ipynb` | classification metrics, risk levels, T2 errors, errors by sex, age and BMI |
| `src/sleepwise/evaluation.py` | risk levels and errors by group |
| `notebooks/05_survey_external_validation.ipynb` | pilot external test on 101 KBTU students (anonymous survey) |
| `src/sleepwise/survey.py` | maps survey answers to the model's features and targets |
| `data/survey/` | anonymous survey answers (no timestamps, no names) and mapped features |
| `src/sleepwise/modeling.py` | model definitions, bootstrap confidence intervals |
| `src/sleepwise/predict.py` | prediction for one person: features, risk levels, SHAP factors, tips |
| `api/main.py` | FastAPI service: `/predict`, `/whatif`, `/health` |
| `frontend/` | React site |
| `mlflow/` | MLflow image and the script that saves the models |
| `batch/` | scheduled batch predictions |
| `Dockerfile`, `docker-compose.yml` | the whole system in Docker |
| `tests/` | API and batch tests |
| `models/` | trained XGBoost models + `metadata.json` (features, ranges, thresholds, test metrics) and `risk_levels.json` (score limits for low, medium and high) |
| `scripts/download_data.py` | downloads NHANES files from the CDC website |
| `data/processed/` | final dataset (one row per adult) and participant flow |
| `reports/figures/` | figures for the report and slides |

## Targets

| Task | Definition |
|---|---|
| T1 | short sleep: weekday sleep (SLD012) < 7 h |
| T2 | weekday sleep duration in hours |
| T3 | irregular schedule: \|mid-sleep weekend − mid-sleep weekday\| ≥ 2 h |

## Feature definitions

- first / last meal = first / last eating occasion with ≥ 50 kcal (Teixeira et al., 2024)
- the day starts at 05:00, so 00:30 = 24.5 h (Yan et al., 2024)
- implausible energy intake excluded (women < 500 or > 3500 kcal, men < 800 or > 4000 kcal)
- no feature is built from bed or wake time (leakage check in `data.py`)
