# HybridRec

HybridRec là đồ án hệ thống gợi ý phim và anime theo sở thích người dùng. Project hiện đã hoàn tất stabilization, persistence closeout, FastAPI MVP và Streamlit MVP. README này mô tả trạng thái triển khai thực tế hiện tại, không phải bản đề xuất ban đầu.

## Current Status

- Warehouse PostgreSQL đang dùng unified star schema: `dim_titles`, `dim_users`, `dim_dates`, `fact_ratings`.
- `dim_titles.title_type` phân biệt `MOVIE`, `TV_SHOW`, và `ANIME`; không có schema vật lý tách `dim_movie` và `dim_anime`.
- Interaction data hiện có `2,000,000` ratings: `1,000,000` MAL/anime ratings và `1,000,000` ML-25M/movie ratings.
- Metadata đến từ TMDB/Jikan và được vá missing metadata trước giai đoạn modeling.
- Vietnamese descriptions đã được persist một phần: `title_descriptions_vi=775` trên `9802` title đủ điều kiện.
- Evaluation artifacts đã persist vào `evaluation_runs=6`.
- Stable recommender path là `models/domain_router_recommender.py`.
- FastAPI MVP nằm ở `api/main.py`.
- Streamlit MVP nằm ở `app/streamlit_app.py`.
- Candidate generation vẫn là experiment-only và không được promote vào production router.

## Architecture

```text
TMDB/Jikan metadata
MAL ratings + ML-25M ratings
        |
        v
ETL scripts
        |
        v
PostgreSQL warehouse
  - dim_titles
  - dim_users
  - dim_dates
  - fact_ratings
  - title_descriptions_vi
  - evaluation_runs
  - dim_titles_with_description_vi view
        |
        v
Recommendation layer
  - domain SVD models
  - TF-IDF content engine
  - domain router
        |
        v
FastAPI
        |
        v
Streamlit dashboard
```

The system does not rely on external API calls during the demo. LLM translation and ETL are offline/background workflows and should not be run during defense.

## Data & Warehouse

Current verified data state:

| Object | Count / Status |
|---|---:|
| `dim_titles` | `10004` |
| `fact_ratings` | `2000000` |
| `title_descriptions_vi` | `775` |
| `evaluation_runs` | `6` |
| `dim_titles_with_description_vi` | exists |

Warehouse design:

- `dim_titles`: unified title dimension for movies, TV shows, and anime.
- `dim_users`: user dimension with source-specific namespacing.
- `dim_dates`: date dimension.
- `fact_ratings`: user-title interaction fact table.
- `title_descriptions_vi`: additive persistence table for translated Vietnamese descriptions.
- `evaluation_runs`: persisted evaluation artifacts.

User namespaces:

- `mal_user_*`: MAL/anime users.
- `ml25m_user_*`: MovieLens/ML-25M movie users.

This prevents ID collisions and keeps cohort evaluation explainable.

## Recommender System

Stable MVP path:

```text
user_key or seed title_id
-> infer domain
-> anime/movie domain SVD when collaborative signal is available
-> TF-IDF content similarity and popularity fallback for cold-start/similar-title flows
-> ranked recommendations
```

Main files:

- `models/domain_router_recommender.py`: stable recommender entry point.
- `models/content_engine.py`: TF-IDF over title, genres, and synopsis.
- `models/model_weights/svd_anime.pkl`: anime/MAL SVD artifact.
- `models/model_weights/svd_movie.pkl`: movie/ML-25M SVD artifact.
- `models/evaluation_domain_router_results.json`: domain-router evaluation artifact.
- `models/evaluation_candidate_generation_full.json`: candidate-generation experiment artifact.

T012 remains a research/reporting item because plain SVD does not meet the original `RMSE < 1.0` target, but this is no longer an MVP blocker. The defended demo uses the domain-router recommender and cohort metrics.

## API & Streamlit Demo

FastAPI endpoints:

| Endpoint | Purpose |
|---|---|
| `GET /health` | API health check without DB/model dependency |
| `GET /status` | Warehouse counts, model status, candidate-generation status |
| `GET /pipeline/status` | Latest daily pipeline status and schedule |
| `GET /search?q=...` | Title search |
| `GET /onboarding/candidates` | Session-only cold-start titles for a new user to rate |
| `GET /recommend/user/{user_key}` | Personalized recommendations |
| `GET /recommend/similar/{title_id}` | Similar title recommendations |
| `POST /recommend/onboarding` | Session-only cold-start recommendations from temporary onboarding ratings |
| `GET /metrics` | Persisted evaluation run summaries |

Streamlit tabs:

- Overview
- New User Demo
- Recommend by User
- Similar Titles
- Search
- Metrics

New User Demo is read-only and session-only. It does not create users, insert ratings, train a model, or write database rows. It builds a temporary content profile from titles the user rates in the UI, then recommends similar titles with a light popularity prior.

Use `.venv312` for API/UI because the stable recommender artifacts depend on `scikit-surprise` under Python 3.12.

## Evaluation Summary

Domain-router evaluation:

| Cohort | RMSE | MAE | Best Hybrid P@10 | Coverage |
|---|---:|---:|---:|---:|
| Anime / MAL | `1.1680` | `0.8779` | `0.0673` | `35.29%` |
| Movie / ML-25M | `1.6002` | `1.1999` | `0.0174` | `58.33%` |
| Global / Domain Router | `1.4009` | `1.0389` | `0.0445` | `34.10%` |

Ranking metrics sample:

| Cohort | P@10 | NDCG@10 | HitRate@10 | Coverage |
|---|---:|---:|---:|---:|
| Anime / MAL | `0.0771` | `0.1742` | `0.5224` | `20.06%` |
| Movie / ML-25M | `0.0244` | `0.0447` | `0.1780` | `43.80%` |
| Global / Router | `0.0507` | `0.1094` | `0.3501` | `23.61%` |

Interpretation:

- RMSE/MAE measure rating prediction quality.
- P@10 is strict because it requires exact held-out top-N matches in sparse data.
- NDCG@10 and HitRate@10 are better supporting metrics for ranking quality.
- Coverage is important because a recommender that only returns a narrow set of popular titles is less useful for a catalog demo.

## Candidate Generation Experiment

Candidate generation was validated but not promoted:

| Cohort | Stable P@10 | Candidate P@10 | Stable Coverage | Candidate Coverage |
|---|---:|---:|---:|---:|
| Anime / MAL | `0.0673` | `0.1193` | `35.29%` | `12.23%` |
| Movie / ML-25M | `0.0174` | `0.0278` | `58.33%` | `21.23%` |
| Global | `0.0445` | `0.0735` | `34.10%` | `12.22%` |

Decision: `NOT PROMOTED`.

Reason: P@10 improves, but global coverage drops by `-21.88%`, which is too large for a balanced production MVP. It is kept as future work or optional precision-mode research.

## Run Commands

Start full Docker demo stack:

```powershell
docker compose up -d --build
docker compose ps
```

Run tests:

```powershell
.venv312\Scripts\python.exe -m pytest tests
.venv312\Scripts\python.exe scripts\safe_check.py
```

Docker demo services:

```text
FastAPI:   http://127.0.0.1:8000
Streamlit: http://127.0.0.1:8501
pgAdmin:   http://127.0.0.1:5050
n8n:       http://127.0.0.1:5678
```

Local non-Docker fallback:

```powershell
.venv312\Scripts\python.exe -m uvicorn api.main:app --reload --host 127.0.0.1 --port 8000
.venv312\Scripts\python.exe -m streamlit run app\streamlit_app.py
```

Useful API URLs:

```text
http://127.0.0.1:8000/health
http://127.0.0.1:8000/status
http://127.0.0.1:8000/pipeline/status
http://127.0.0.1:8000/search?q=naruto&limit=5
http://127.0.0.1:8000/onboarding/candidates?domain=mixed&limit=10
http://127.0.0.1:8000/recommend/user/mal_user_6642?top_n=10
http://127.0.0.1:8000/recommend/user/ml25m_user_1?top_n=10
http://127.0.0.1:8000/recommend/similar/1?top_n=10
http://127.0.0.1:8000/metrics
```

Streamlit URL:

```text
http://localhost:8501
```

## Safety Notes

Do not run these during demo/defense:

```powershell
python run_etl.py
python etl\load_movielens25m_existing_movies.py --execute
python models\train_svd.py
python models\train_domain_svds.py
python models\batch_translate_descriptions.py
docker compose down -v
```

Safe demo path:

- API/UI are read-only.
- `/health` does not require DB/model.
- `/recommend/*` lazy-loads model artifacts, so the first request can be slower.
- Do not expose `.env` or API keys.
- Do not modify DB during defense.

## Thesis Defense Notes

Useful defense docs:

- `docs/DEMO_SCRIPT.md`: scripted demo order and talking points.
- `docs/DEFENSE_QA.md`: expected Q&A.
- `docs/METRIC_JUSTIFICATION.md`: metric explanation for thesis/report.
- `docs/DEFENSE_NOTES.md`: short technical defense summary.
- `reports/api_streamlit_mvp_report.md`: API/UI MVP validation.
- `reports/persistence_closeout_report.md`: persistence closeout.
- `reports/domain_router_evaluation_report.md`: domain-router evaluation.
- `reports/candidate_generation_full_report.md`: candidate-generation promotion decision.
- `reports/ranking_metrics_report.md`: ranking metrics guidance.

Recommended defense position:

> The original metric targets were ambitious for sparse, disjoint-domain public datasets. The project reports RMSE/MAE honestly, adds cohort evaluation, and uses ranking metrics such as NDCG@10, HitRate@10, and Coverage to give a more complete assessment of recommendation quality.

## Historical Proposal Notes

The early proposal mentioned some components as planned architecture, including separate `dim_movie`/`dim_anime` tables, DuckDB analytics, Gemini-only translation, and `app/ui.py`. The implemented system differs intentionally:

- Physical warehouse uses unified `dim_titles` instead of separate movie/anime dimensions.
- DuckDB is not part of the current implemented runtime path.
- LLM translation uses a Groq/Gemini/OpenRouter fallback router, not Gemini-only.
- The Streamlit app is `app/streamlit_app.py`.
- Candidate generation is validated as an experiment but is not promoted.

These historical notes are kept only to explain proposal evolution. The current implementation truth is the architecture described above.
