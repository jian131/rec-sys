# HybridRec Runbook

This runbook lists safe operational steps for the current stabilization state, including the MVP API/UI path.

## 1. Start Full Demo Stack

```powershell
docker compose up -d --build
docker compose ps
```

Expected services:

- `rec_sys_postgres`
- `rec_sys_pgadmin`
- `rec_sys_n8n`
- `rec_sys_api`
- `rec_sys_streamlit`
- `rec_sys_scheduler`

Do not run `docker compose down -v` unless you intentionally want to delete Docker volumes.

Demo URLs:

```text
FastAPI:   http://127.0.0.1:8000
Streamlit: http://127.0.0.1:8501
pgAdmin:   http://127.0.0.1:5050
n8n:       http://127.0.0.1:5678
```

## 2. Check Environment

Do not print secret values. To inspect only key names:

```powershell
Get-Content .env | ForEach-Object { if ($_ -match '^\s*([^#=\s]+)\s*=') { $Matches[1] } }
```

Expected keys:

- `POSTGRES_URL`
- `POSTGRES_DB`
- `POSTGRES_USER`
- `POSTGRES_PASSWORD`
- `TMDB_API_KEY`
- `TMDB_READ_ACCESS_TOKEN`
- `JIKAN_API_BASE_URL`
- `GEMINI_API_KEY`
- `GROQ_API_KEY`
- `OPENROUTER_API_KEY`
- `PIPELINE_TIMEZONE`
- `PIPELINE_DAILY_HOUR`
- `PIPELINE_DAILY_MINUTE`
- `PIPELINE_TRANSLATION_LIMIT`
- `PIPELINE_RUN_ON_STARTUP`

## 3. Check DB Readiness

Read-only SQL examples:

```sql
SELECT COUNT(*) FROM dim_titles;
SELECT COUNT(*) FROM fact_ratings;
SELECT title_type, COUNT(*) FROM dim_titles GROUP BY title_type ORDER BY title_type;
```

## 4. Check Model Artifacts

Required for the stable recommender path:

- `models/model_weights/svd_anime.pkl`
- `models/model_weights/svd_movie.pkl`
- `models/content_engine.py`
- `models/domain_router_recommender.py`

Safe local check:

```powershell
python scripts\safe_check.py
```

## 5. Safe Recommender Smoke Commands

These read DB/model artifacts but do not write DB rows:

```powershell
.venv312\Scripts\python.exe models\domain_router_recommender.py --user-key mal_user_6642 --top-n 10
.venv312\Scripts\python.exe models\domain_router_recommender.py --user-key ml25m_user_1 --top-n 10
.venv312\Scripts\python.exe models\domain_router_recommender.py --seed-title-id 1 --top-n 10
```

## 6. Run Migration

Before migration, take a backup.

```powershell
New-Item -ItemType Directory -Force backups | Out-Null
pg_dump "$env:POSTGRES_URL" -F c -f backups\hybridrec_before_stabilization.dump
```

Review migration:

```powershell
Get-Content db\migrations\20260530_add_llm_and_evaluation_tracking.sql
```

Apply migration only after backup:

```powershell
psql "$env:POSTGRES_URL" -f db\migrations\20260530_add_llm_and_evaluation_tracking.sql
```

Verify:

```sql
SELECT table_name
FROM information_schema.tables
WHERE table_name IN ('title_descriptions_vi', 'evaluation_runs')
ORDER BY table_name;

SELECT table_name
FROM information_schema.views
WHERE table_name = 'dim_titles_with_description_vi';
```

## 7. Persist Translations

Default is dry-run:

```powershell
python models\persist_description_vi_to_db.py
```

Write DB rows only after migration and approval:

```powershell
python models\persist_description_vi_to_db.py --execute
```

Outputs:

- `reports/description_vi_persistence_report.md`
- `models/translation_outputs/description_vi_persistence_summary.json`

## 8. Persist Evaluation Results

Default is dry-run:

```powershell
python models\persist_evaluation_runs.py
```

Write DB rows only after migration and approval:

```powershell
python models\persist_evaluation_runs.py --execute
```

Outputs:

- `reports/evaluation_persistence_report.md`
- `models/evaluation_persistence_summary.json`

## 9. Commands Not To Run Casually

DB-mutating:

```powershell
python run_etl.py
python etl\populate_dates.py
python etl\load_ratings.py
python etl\patch_missing.py
python etl\load_movielens25m_existing_movies.py --execute
```

Heavy/experimental:

```powershell
python models\train_svd.py
python models\tune_svd.py
python models\train_domain_svds.py
python models\batch_translate_descriptions.py --batch-size 50
```

Destructive:

```powershell
docker compose down -v
git reset --hard
```

## 10. Daily Automation

The daily automation path is implemented in code and containerized:

- `scripts/run_daily_pipeline.py`: one-shot daily pipeline runner with lock file, retry, stage logs, JSON status artifact, and dry-run default.
- `scripts/scheduler.py`: APScheduler wrapper that runs the daily pipeline on a cron-like schedule.
- `GET /pipeline/status`: API endpoint exposing the latest `reports/pipeline_status.json`.
- Streamlit Overview tab: displays pipeline schedule, last run, row counts, and per-stage status.

Safe dry-run:

```powershell
.venv312\Scripts\python.exe scripts\run_daily_pipeline.py --translation-limit 0
```

Health-only execute used for validation:

```powershell
.venv312\Scripts\python.exe scripts\run_daily_pipeline.py --execute --skip-metadata --skip-patch --translation-limit 0
```

Production-style execute with bounded LLM work:

```powershell
.venv312\Scripts\python.exe scripts\run_daily_pipeline.py --execute --translation-limit 25 --translation-batch-size 25
```

Scheduler configuration is controlled by `.env`:

```text
PIPELINE_TIMEZONE=Asia/Bangkok
PIPELINE_DAILY_HOUR=2
PIPELINE_DAILY_MINUTE=0
PIPELINE_TRANSLATION_LIMIT=25
PIPELINE_RUN_ON_STARTUP=0
```

`PIPELINE_RUN_ON_STARTUP=0` is intentional for demo safety; the scheduler waits for the configured daily time instead of calling external APIs immediately when Docker starts.

## 11. Troubleshooting

- Missing `POSTGRES_URL`: copy `.env.example` to `.env` and fill local values.
- Missing `title_descriptions_vi` or `evaluation_runs`: apply `db/migrations/20260530_add_llm_and_evaluation_tracking.sql`.
- Missing SVD artifacts: use existing artifacts from `models/model_weights/`; do not retrain unless explicitly needed.
- Low P@10: this is expected for sparse exact-match top-N evaluation. See `docs/DEFENSE_NOTES.md`.
- Slow Docker build: first build downloads Python, build tools, Streamlit, Surprise, SciPy, and model runtime dependencies. Later builds should use cache.

## 12. MVP API And Streamlit Demo

Containerized demo:

```powershell
docker compose up -d --build
docker compose ps
```

Example API URLs:

```text
http://127.0.0.1:8000/health
http://127.0.0.1:8000/status
http://127.0.0.1:8000/pipeline/status
http://127.0.0.1:8000/search?q=naruto
http://127.0.0.1:8000/recommend/user/mal_user_6642?top_n=10
http://127.0.0.1:8000/recommend/user/ml25m_user_1?top_n=10
http://127.0.0.1:8000/recommend/similar/1?top_n=10
http://127.0.0.1:8000/metrics
```

Streamlit URL:

```text
http://localhost:8501
```

Local non-Docker fallback is still available:

```powershell
.venv312\Scripts\python.exe -m uvicorn api.main:app --reload --host 127.0.0.1 --port 8000
.venv312\Scripts\python.exe -m streamlit run app\streamlit_app.py
```

MVP safety notes:

- API/UI are read-only.
- Use the Python 3.12 environment because the stable recommender uses scikit-surprise artifacts.
- Stable recommender path is `models/domain_router_recommender.py`.
- Candidate generation remains experiment-only and is not used as the default recommender.
- `/health` does not depend on DB/model.
- `/recommend/*` lazy-loads the domain router, so first request can be slower than later requests.
