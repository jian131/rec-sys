# Defense Notes - HybridRec

These notes summarize the technical position for thesis defense. Use them together with:

- `docs/DEMO_SCRIPT.md` - demo order, commands, and speaking script.
- `docs/DEFENSE_QA.md` - expected committee questions and answers.
- `docs/METRIC_JUSTIFICATION.md` - explanation for RMSE, P@10, NDCG@10, HitRate@10, Coverage, and candidate-generation tradeoffs.

## 1. Stable MVP Path

The defended production/demo path is:

```text
PostgreSQL warehouse
-> models/domain_router_recommender.py
-> FastAPI api/main.py
-> Streamlit app/streamlit_app.py
```

Stable components:

- Unified warehouse: `dim_titles`, `dim_users`, `dim_dates`, `fact_ratings`.
- Additive persistence: `title_descriptions_vi`, `evaluation_runs`, `dim_titles_with_description_vi`.
- Domain SVD artifacts: `models/model_weights/svd_anime.pkl`, `models/model_weights/svd_movie.pkl`.
- Content engine: `models/content_engine.py`.
- Domain router: `models/domain_router_recommender.py`.
- API/UI demo: `api/main.py`, `app/streamlit_app.py`.

The demo is read-only. It should not run ETL, retraining, LLM calls, batch translation, or candidate-generation validation.

New User Demo is also read-only and session-only. It asks a new user to rate several titles, builds a temporary content profile from high-rated titles, and recommends by TF-IDF content similarity plus a small popularity prior. It does not create `dim_users` rows, does not insert `fact_ratings`, and does not use SVD user prediction for that new user.

## 2. Why `dim_titles` Instead Of `dim_movie` / `dim_anime`

The implemented schema uses one physical title dimension, `dim_titles`, with `title_type` to distinguish `MOVIE`, `TV_SHOW`, and `ANIME`. This keeps `title_id` consistent across ratings, metadata, TF-IDF, SVD artifacts, FastAPI, Streamlit, and evaluation.

For the thesis report, `dim_movie` and `dim_anime` can be described as logical domain views over `dim_titles`, not separate physical tables.

## 3. Why MAL + ML-25M

TMDB and Jikan provide metadata, but not enough user-item interaction data for collaborative filtering at thesis scale. MAL/anime ratings and MovieLens ML-25M movie ratings provide public benchmark interactions.

Users are namespaced:

- `mal_user_*` for MAL/anime.
- `ml25m_user_*` for MovieLens/ML-25M.

This avoids ID collisions and supports cohort evaluation.

## 4. Why Domain Router Is Necessary

MAL/anime users and ML-25M/movie users are disjoint. A single global SVD would have to fit two unrelated user-item spaces. Domain router avoids this by selecting the relevant domain model or fallback path.

Stable routing idea:

```text
user_key / seed_title_id
-> infer anime/movie domain
-> use domain SVD when collaborative signal exists
-> use content/popularity fallback for cold-start or similar-title flows
```

## 5. Experiment Path: Candidate Generation

Candidate generation was validated but not promoted.

| Cohort | Stable P@10 | Candidate P@10 | Stable Coverage | Candidate Coverage |
|---|---:|---:|---:|---:|
| Anime / MAL | `0.0673` | `0.1193` | `35.29%` | `12.23%` |
| Movie / ML-25M | `0.0174` | `0.0278` | `58.33%` | `21.23%` |
| Global | `0.0445` | `0.0735` | `34.10%` | `12.22%` |

Decision: keep as experiment-only.

Reason: P@10 improves, but global coverage drops by `-21.88%`. The MVP should balance precision and catalog coverage instead of optimizing one metric.

## 6. Metric Position

Report these metrics together:

- RMSE and MAE for rating prediction.
- P@10 for strict exact-match top-N evaluation.
- NDCG@10 for ranking order.
- HitRate@10 for whether top 10 contains at least one relevant item.
- Coverage for catalog breadth.
- Diversity/Novelty as supporting metrics where available.

P@10 is low because the held-out positives are sparse and exact-match evaluation is conservative. A recommendation can be semantically reasonable but still miss the exact hidden title.

## 7. Current Limitations

- Plain SVD has not met the original `RMSE < 1.0` target.
- P@10 target from the original spec is not met under strict exact-match evaluation.
- MAL and ML-25M users are disjoint, so cross-domain collaborative learning is limited.
- Vietnamese descriptions are persisted for `775/9802` eligible titles, not full coverage.
- Candidate generation improves P@10 but reduces coverage too much to promote.

## 8. Future Work

- Add onboarding preferences to create an explicit anime/movie bridge.
- Improve candidate generation with coverage/diversity constraints.
- Add transformer embeddings for stronger semantic similarity.
- Continue Vietnamese translation coverage.
- Add authentication, monitoring, CI/CD, caching, and model versioning for production.

## 9. Defense One-Liner

HybridRec is an end-to-end movie/anime recommender with a real PostgreSQL warehouse, public benchmark interactions, domain-specific recommender artifacts, persisted evaluation results, a read-only FastAPI backend, and a Streamlit demo. The project reports metric limitations transparently and chooses the stable domain router over a higher-precision but low-coverage candidate-generation experiment.

## 10. Vietnamese UI Polish

The defense UI is localized to Vietnamese. Main cards show readable labels only:

- `ANIME` -> `Anime`
- `MOVIE` -> `Phim`
- `TV_SHOW` -> `Phim bộ / TV Series`
- numeric TMDB genres -> Vietnamese genre names
- raw recommender reasons -> short Vietnamese explanations

Technical fields such as `domain_router`, `cold_start_content_profile`, `user_domain`, `target_domain`, and raw JSON remain available only under `Chi tiết kỹ thuật`.

Duplicate/alias cleanup is display-only. It does not alter DB records and should be presented as a UX improvement, not a solved canonical entity-resolution system.
