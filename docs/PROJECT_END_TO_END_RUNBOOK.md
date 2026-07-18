# HybridRec - Luong chay tu dau den cuoi

Tai lieu nay liệt kê toàn bộ luồng của project theo thứ tự B1, B2, B3... Mỗi bước ghi rõ:

- Làm gì
- Thực hiện ở file/thư mục nào
- Chạy như nào
- Kết quả mong đợi
- Có cần chạy lại thường xuyên không

Lưu ý: database hiện tại đã có dữ liệu và demo đã chạy được. Các bước ETL/train full chỉ cần chạy lại khi muốn rebuild project từ đầu.

## B0 - Chuẩn bị môi trường

### Làm gì?

Chuẩn bị Python, Docker, `.env`, package và database.

### Ở đâu?

- Root project: `C:\Users\User\OneDrive\Documents\VSCode\rec-sys`
- File môi trường: `.env`
- Package: `requirements.txt`
- Docker stack: `docker-compose.yml`

### Chạy như nào?

```powershell
cd C:\Users\User\OneDrive\Documents\VSCode\rec-sys
.\.venv312\Scripts\Activate.ps1
pip install -r requirements.txt
```

Kiểm tra Docker Desktop đã bật. Nếu chưa bật, mở Docker Desktop trước.

### Kết quả mong đợi

- Terminal có `(.venv312)` ở đầu dòng.
- `pip install -r requirements.txt` không lỗi.
- Docker Desktop báo engine đang chạy.

### Có cần chạy lại không?

Chỉ cần khi mới clone project, đổi máy, hoặc mất virtual environment.

---

## B1 - Khởi động toàn bộ hệ thống demo

### Làm gì?

Chạy PostgreSQL, pgAdmin, n8n, FastAPI, Streamlit và scheduler bằng Docker Compose.

### Ở đâu?

- `start_hybridrec.ps1`
- `docker-compose.yml`

### Chạy như nào?

```powershell
.\start_hybridrec.ps1
```

Hoặc chạy thủ công:

```powershell
docker compose up -d
docker compose ps
```

### Kết quả mong đợi

Các service chính chạy:

| Service | URL |
|---|---|
| Streamlit demo | `http://localhost:8501` |
| FastAPI docs | `http://localhost:8000/docs` |
| FastAPI status | `http://localhost:8000/status` |
| pgAdmin | `http://localhost:5050` |
| n8n | `http://localhost:5678` |

### Có cần chạy lại không?

Có. Mỗi lần tắt máy rồi bật lại, thường phải chạy lại bước này.

Nếu lỗi:

```text
open //./pipe/dockerDesktopLinuxEngine: The system cannot find the file specified
```

nghĩa là Docker Desktop chưa chạy xong. Bật Docker Desktop, chờ 30-60 giây rồi chạy lại.

---

## B2 - Kiểm tra hệ thống đang sống

### Làm gì?

Kiểm tra API, database count, model artifact và frontend.

### Ở đâu?

- API: `api/main.py`
- Service kiểm tra DB: `api/services/db_service.py`
- Service kiểm tra pipeline: `api/services/pipeline_service.py`

### Chạy như nào?

```powershell
Invoke-WebRequest http://localhost:8000/health -UseBasicParsing
Invoke-WebRequest http://localhost:8000/status -UseBasicParsing
Invoke-WebRequest http://localhost:8501/_stcore/health -UseBasicParsing
```

Hoặc mở trình duyệt:

```text
http://localhost:8000/status
http://localhost:8501
```

### Kết quả mong đợi

`/health` trả API status OK.

`/status` phải thấy các số gần như:

| Chỉ số | Giá trị mong đợi |
|---|---:|
| `dim_titles` | 10,004 |
| `fact_ratings` | 2,000,000 |
| `title_descriptions_vi` | 775 |
| `evaluation_runs` | 6 |

### Có cần chạy lại không?

Có, đây là bước check nhanh trước khi demo.

---

## B3 - Nguồn dữ liệu gốc

### Làm gì?

Hiểu project lấy dataset từ đâu.

### Ở đâu?

| Nguồn | File/script |
|---|---|
| TMDB API | `etl/extract_tmdb.py` |
| Jikan/MAL API | `etl/extract_jikan.py` |
| MAL CSV | `data/raw/rating.csv`, `data/raw/anime.csv` |
| MovieLens-25M CSV | `data/raw/ml-25m/ratings.csv`, `links.csv`, `movies.csv` |

### Chạy như nào để xem nhanh file CSV?

```powershell
Get-Content data\raw\rating.csv -TotalCount 6
Get-Content data\raw\anime.csv -TotalCount 6
Get-ChildItem data\raw\ml-25m
```

### Kết quả mong đợi

- `rating.csv`: có cột user/anime/rating.
- `anime.csv`: có metadata anime.
- `ml-25m`: có `ratings.csv`, `links.csv`, `movies.csv`.

### Có cần chạy lại không?

Không, chỉ khi muốn kiểm tra dữ liệu gốc.

---

## B4 - Tạo schema PostgreSQL

### Làm gì?

Tạo các bảng warehouse:

- `dim_titles`
- `dim_users`
- `dim_dates`
- `fact_ratings`

### Ở đâu?

- Schema: `db/schema.sql`
- Entry point ETL: `run_etl.py`

### Chạy như nào?

Nếu chạy qua ETL:

```powershell
python run_etl.py --quick
```

Hoặc full:

```powershell
python run_etl.py
```

Trong `run_etl.py`, hàm `init_schema(engine)` đọc `db/schema.sql` và chạy SQL.

### Kết quả mong đợi

PostgreSQL có đủ 4 bảng star schema.

### Có cần chạy lại không?

Không thường xuyên. Chỉ cần khi tạo DB mới.

---

## B5 - Extract metadata từ TMDB và Jikan

### Làm gì?

Lấy metadata phim, TV, anime từ API.

### Ở đâu?

- TMDB: `etl/extract_tmdb.py`
- Jikan: `etl/extract_jikan.py`
- Transform/load: `etl/transform_load.py`
- Entry point: `run_etl.py`

### Chạy như nào?

Test nhanh:

```powershell
python run_etl.py --quick
```

Daily bounded refresh:

```powershell
python run_etl.py --daily
```

Full metadata rebuild:

```powershell
python run_etl.py
```

### Bên trong chạy gì?

`run_etl.py` gọi:

- `fetch_popular_movies`
- `fetch_top_rated_movies`
- `fetch_upcoming_movies`
- `fetch_popular_tv`
- `fetch_top_rated_tv`
- `fetch_top_anime`
- `fetch_anime_by_status`
- `fetch_seasons_anime`

Sau đó gọi:

```python
transform_and_load(engine, raw_data, title_type)
```

### Kết quả mong đợi

`dim_titles` có phim/anime/TV metadata.

### Có cần chạy lại không?

Không nếu demo. Chỉ cần khi muốn refresh metadata.

---

## B6 - Transform metadata về schema chung

### Làm gì?

Đưa dữ liệu TMDB/Jikan khác format về cùng format `dim_titles`.

### Ở đâu?

`etl/transform_load.py`

### Function chính

| Function | Dùng cho |
|---|---|
| `normalize_tmdb_movie` | Movie từ TMDB |
| `normalize_tmdb_tv` | TV từ TMDB |
| `normalize_jikan_anime` | Anime từ Jikan |
| `transform_and_load` | Upsert vào `dim_titles` |

### Chạy như nào?

Không chạy trực tiếp file này. Nó được gọi thông qua:

```powershell
python run_etl.py --quick
python run_etl.py --daily
python run_etl.py
```

### Kết quả mong đợi

Mọi nguồn đều thành các cột chung:

```text
source_id, title_type, primary_title, genres, synopsis,
release_date, popularity_score, poster_url
```

### Có cần chạy lại không?

Không chạy riêng.

---

## B7 - Populate dim_dates

### Làm gì?

Tạo bảng ngày tháng để rating map vào `date_id`.

### Ở đâu?

`etl/populate_dates.py`

### Chạy như nào?

```powershell
python etl/populate_dates.py
```

### Kết quả mong đợi

`dim_dates` có các ngày từ 2015-2026.

### Có cần chạy lại không?

Không, nếu DB hiện tại đã có `dim_dates`.

---

## B8 - Load MAL anime ratings

### Làm gì?

Đọc `data/raw/rating.csv`, bỏ rating lỗi `-1`, tạo user `mal_user_*`, map anime vào `title_id`, ghi vào `fact_ratings`.

### Ở đâu?

`etl/load_ratings.py`

### Chạy như nào?

Mặc định load 1,000,000 ratings:

```powershell
python etl/load_ratings.py
```

Chạy với target khác:

```powershell
python etl/load_ratings.py --target 1000000 --chunksize 100000
```

### Bên trong làm gì?

1. Đọc CSV theo chunk.
2. Bỏ `rating = -1`.
3. Query anime trong warehouse:

```sql
SELECT source_id::bigint AS anime_id, title_id
FROM dim_titles
WHERE title_type = 'ANIME'
```

4. Tạo username:

```text
mal_user_1
mal_user_2
...
```

5. Copy rating vào `fact_ratings`.

### Kết quả mong đợi

`fact_ratings` tăng thêm rating anime, `dim_users` có user MAL.

### Có cần chạy lại không?

Không nếu DB hiện tại đã có data. Chạy lại có thể tạo thêm dữ liệu nếu không kiểm soát trạng thái.

---

## B9 - Audit mapping MovieLens

### Làm gì?

Kiểm tra MovieLens map được bao nhiêu movie/rating vào warehouse trước khi load thật.

### Ở đâu?

`etl/audit_movielens25m_mapping.py`

### Chạy như nào?

```powershell
python etl/audit_movielens25m_mapping.py
```

### Bên trong làm gì?

1. Đọc `data/raw/ml-25m/links.csv`.
2. Đọc `data/raw/ml-25m/movies.csv`.
3. Query movie trong warehouse:

```sql
SELECT title_id, source_id, primary_title
FROM dim_titles
WHERE title_type = 'MOVIE'
```

4. So khớp:

```text
MovieLens links.tmdbId = dim_titles.source_id
```

5. Đếm ratings có thể map sang `title_id`.

### Output

| File | Nghĩa |
|---|---|
| `reports/ml25m_mapping_report.json` | Báo cáo số lượng |
| `reports/ml25m_mapping_matched.csv` | Movie map được |
| `reports/ml25m_mapping_unmatched_warehouse_movies.csv` | Movie warehouse không match |

### Có cần chạy lại không?

Chỉ cần khi thay file MovieLens hoặc thay `dim_titles`.

---

## B10 - Load MovieLens ratings

### Làm gì?

Đọc MovieLens ratings, map `movieId -> tmdbId -> title_id`, nhân đôi rating về thang 1-10, tạo user `ml25m_user_*`, ghi vào `fact_ratings`.

### Ở đâu?

`etl/load_movielens25m_existing_movies.py`

### Chạy như nào?

Dry-run, không ghi DB:

```powershell
python etl/load_movielens25m_existing_movies.py --limit 10000
```

Ghi thật vào DB:

```powershell
python etl/load_movielens25m_existing_movies.py --execute --limit 1000000
```

### Bên trong làm gì?

Mapping:

```text
ratings.movieId
    -> links.tmdbId
    -> dim_titles.source_id
    -> dim_titles.title_id
```

Rating:

```python
rating_score = rating * 2.0
```

User:

```text
ml25m_user_1
ml25m_user_2
...
```

Duplicate:

Script có kiểm tra cặp `(user_id, title_id)` đã tồn tại để tránh insert trùng.

### Kết quả mong đợi

`fact_ratings` đạt khoảng 2,000,000 records toàn cục.

### Có cần chạy lại không?

Không nếu DB đã có MovieLens data. Nếu chạy, ưu tiên dry-run trước.

---

## B11 - Patch metadata thiếu

### Làm gì?

Bổ sung `genres` và `synopsis` còn thiếu. Nếu API lỗi cứng thì dùng fallback để không kẹt queue.

### Ở đâu?

`etl/patch_missing.py`

### Chạy như nào?

Batch nhỏ:

```powershell
python etl/patch_missing.py --limit 50
```

Chỉ patch anime:

```powershell
python etl/patch_missing.py --limit 50 --title-type ANIME
```

### Bên trong làm gì?

- Tìm title thiếu metadata.
- Gọi API TMDB/Jikan.
- Sleep giữa request.
- Retry khi lỗi.
- Nếu quá số lần retry thì dùng fallback:

```text
Not available due to source API error
```

### Kết quả mong đợi

Không còn title bị thiếu metadata nghiêm trọng.

### Có cần chạy lại không?

Chỉ khi `/status` báo thiếu metadata hoặc pipeline daily cần patch thêm.

---

## B12 - Train SVD baseline global

### Làm gì?

Train SVD trên toàn bộ `fact_ratings`.

### Ở đâu?

`models/train_svd.py`

### Chạy như nào?

```powershell
python models/train_svd.py --compare-baseline
```

### Output

- Model global: `models/svd_model.pkl`
- In RMSE/MAE
- So sánh với BaselineOnly nếu có `--compare-baseline`

### Kết quả mong đợi

Có RMSE/MAE để báo cáo baseline.

### Có cần chạy lại không?

Không khi demo. Chỉ chạy lại khi data thay đổi hoặc cần báo cáo lại metric.

---

## B13 - Train 2 SVD theo domain

### Làm gì?

Train riêng:

- Anime SVD cho `mal_user_* + ANIME`
- Movie SVD cho `ml25m_user_* + MOVIE`

### Ở đâu?

`models/train_domain_svds.py`

### Chạy như nào?

Train cả hai domain:

```powershell
python models/train_domain_svds.py --domain all --compare-baseline
```

Train riêng anime:

```powershell
python models/train_domain_svds.py --domain anime
```

Train riêng movie:

```powershell
python models/train_domain_svds.py --domain movie
```

### Bên trong làm gì?

Query domain:

```text
mal_user_% + ANIME -> svd_anime.pkl
ml25m_user_% + MOVIE -> svd_movie.pkl
```

Cấu hình mặc định:

| Tham số | Giá trị |
|---|---:|
| `rating_scale` | 1-10 |
| `n_factors` | 80 |
| `n_epochs` | 80 |
| `lr_all` | 0.004 |
| `reg_all` | 0.10 |
| `test_size` | 0.2 |
| `random_state` | 42 |

### Output

| File | Nghĩa |
|---|---|
| `models/model_weights/svd_anime.pkl` | SVD anime |
| `models/model_weights/svd_movie.pkl` | SVD movie |
| `models/model_weights/domain_svd_metadata.json` | Metadata train |

### Có cần chạy lại không?

Không nếu model weights đã tồn tại. Chạy lại khi data thay đổi.

---

## B14 - Build/test Content-Based TF-IDF

### Làm gì?

Vector hóa `primary_title + genres + synopsis`, tính cosine similarity để tìm title tương tự.

### Ở đâu?

`models/content_engine.py`

### Chạy như nào?

Test title ID 1:

```powershell
python models/content_engine.py --title-id 1 --top-n 10
```

### Bên trong làm gì?

1. Load title có metadata hợp lệ.
2. Bỏ synopsis fallback lỗi API.
3. Ghép content text:

```text
primary_title + genres + synopsis
```

4. Dùng `TfidfVectorizer`.
5. Tính `cosine_similarity`.

### Kết quả mong đợi

Terminal in ra 10 title tương tự với `title_id=1`.

### Có cần chạy lại không?

Chỉ khi muốn smoke test hoặc kiểm tra content engine.

---

## B15 - Test Hybrid Domain Router

### Làm gì?

Test goi ý bằng router production.

### Ở đâu?

`models/domain_router_recommender.py`

### Chạy như nào?

Gợi ý hybrid theo user và seed title:

```powershell
python models/domain_router_recommender.py --mode hybrid --user-key mal_user_6642 --seed-title-id 1 --top-n 10 --alpha 0.7
```

Gợi ý cá nhân theo user:

```powershell
python models/domain_router_recommender.py --mode user --user-key ml25m_user_1 --top-n 10
```

Gợi ý nội dung tương tự:

```powershell
python models/domain_router_recommender.py --mode similar --seed-title-id 1 --top-n 10
```

### Bên trong làm gì?

1. Nhìn prefix user:

```text
mal_user_ -> anime
ml25m_user_ -> movie
```

2. Chọn SVD đúng domain.
3. Lấy content candidates.
4. Tính:

```text
score = alpha * svd_score + (1 - alpha) * content_score
```

### Kết quả mong đợi

Terminal in danh sách recommend.

### Có cần chạy lại không?

Nên chạy khi kiểm tra model/router.

---

## B16 - Evaluation

### Làm gì?

Đánh giá model bằng RMSE, MAE, Precision@K, Coverage.

### Ở đâu?

| File | Vai trò |
|---|---|
| `models/evaluate.py` | Evaluation global cũ |
| `models/evaluate_cohorts.py` | Evaluation theo cohort |
| `models/evaluate_domain_router.py` | Evaluation router production |

### Chạy như nào?

Global:

```powershell
python models/evaluate.py
```

Cohort:

```powershell
python models/evaluate_cohorts.py
```

Domain router:

```powershell
python models/evaluate_domain_router.py
```

Smoke test nhẹ:

```powershell
python models/evaluate_domain_router.py --sample-users 100 --sample-ratings 10000
```

### Output

| File | Nghĩa |
|---|---|
| `models/evaluation_results.json` | Evaluation global |
| `models/evaluation_cohort_results.json` | Evaluation theo cohort |
| `models/evaluation_domain_router_results.json` | Evaluation router |
| `reports/cohort_evaluation_report.md` | Báo cáo cohort |
| `reports/domain_router_evaluation_report.md` | Báo cáo router |

### Có cần chạy lại không?

Không khi demo. Chạy lại khi train model mới hoặc thay data.

---

## B17 - Persist evaluation runs vào DB

### Làm gì?

Đưa file evaluation JSON vào bảng `evaluation_runs` để API/UI đọc.

### Ở đâu?

`models/persist_evaluation_runs.py`

### Chạy như nào?

Dry-run:

```powershell
python models/persist_evaluation_runs.py
```

Ghi thật:

```powershell
python models/persist_evaluation_runs.py --execute
```

### Kết quả mong đợi

`evaluation_runs` có các lần đánh giá model.

### Có cần chạy lại không?

Chỉ khi có evaluation artifact mới.

---

## B18 - Test LLM translation router

### Làm gì?

Dịch thử synopsis tiếng Anh sang tiếng Việt bằng Groq/Gemini/OpenRouter fallback.

### Ở đâu?

`models/generate_descriptions.py`

### Chạy như nào?

```powershell
python models/generate_descriptions.py --limit 5
```

### Bên trong làm gì?

Thử theo thứ tự:

1. Groq
2. Gemini
3. OpenRouter

### Kết quả mong đợi

Terminal in provider nào xử lý và bản dịch tiếng Việt.

### Có cần chạy lại không?

Không khi demo, chỉ để test API key/router.

---

## B19 - Batch translate synopsis

### Làm gì?

Dịch nhiều synopsis theo batch, có checkpoint/resume.

### Ở đâu?

`models/batch_translate_descriptions.py`

### Chạy như nào?

Test 10 title:

```powershell
python models/batch_translate_descriptions.py --limit 10 --batch-size 10
```

Batch lớn:

```powershell
python models/batch_translate_descriptions.py --limit 500 --batch-size 50
```

### Output

| File | Nghĩa |
|---|---|
| `models/translation_outputs/descriptions_vi.jsonl` | Bản dịch |
| `models/translation_outputs/descriptions_vi_checkpoint.json` | Checkpoint |

### Có cần chạy lại không?

Chỉ khi muốn dịch thêm synopsis mới.

---

## B20 - Persist translation vào DB

### Làm gì?

Đưa bản dịch tiếng Việt từ JSONL vào database.

### Ở đâu?

`models/persist_description_vi_to_db.py`

### Chạy như nào?

Dry-run:

```powershell
python models/persist_description_vi_to_db.py
```

Ghi thật:

```powershell
python models/persist_description_vi_to_db.py --execute
```

### Output

| File | Nghĩa |
|---|---|
| `reports/description_vi_persistence_report.md` | Báo cáo persist |
| `models/translation_outputs/description_vi_persistence_summary.json` | Summary |

### Có cần chạy lại không?

Chỉ khi có bản dịch mới.

---

## B21 - Daily pipeline tự động

### Làm gì?

Chạy pipeline bảo trì hằng ngày:

1. Refresh metadata
2. Patch missing metadata
3. Translate new synopsis
4. Persist translations
5. Safe check

### Ở đâu?

- Runner: `scripts/run_daily_pipeline.py`
- Scheduler: `scripts/scheduler.py`

### Chạy như nào?

Dry-run plan:

```powershell
python scripts/run_daily_pipeline.py
```

Chạy thật:

```powershell
python scripts/run_daily_pipeline.py --execute
```

Chạy thật nhưng bỏ metadata:

```powershell
python scripts/run_daily_pipeline.py --execute --skip-metadata
```

### Scheduler tự động

Trong Docker Compose, service `scheduler` chạy:

```text
python scripts/scheduler.py
```

Mặc định schedule:

```text
02:00 Asia/Bangkok
```

### Output

| File | Nghĩa |
|---|---|
| `reports/pipeline_status.json` | Trạng thái pipeline |
| `reports/pipeline_runs/*.log` | Log từng stage |

### Có cần chạy lại không?

Không khi demo. Scheduler chạy tự động nếu container scheduler đang chạy.

---

## B22 - FastAPI backend

### Làm gì?

Cung cấp API cho Streamlit gọi recommendation, search, metrics, pipeline status.

### Ở đâu?

- Entry point: `api/main.py`
- DB service: `api/services/db_service.py`
- Recommender service: `api/services/recommender_service.py`
- Metrics service: `api/services/metrics_service.py`
- Pipeline service: `api/services/pipeline_service.py`
- Schemas: `api/schemas.py`

### Chạy như nào?

Nếu dùng Docker:

```powershell
docker compose up -d api
```

Nếu chạy local:

```powershell
python -m uvicorn api.main:app --host 0.0.0.0 --port 8000
```

### Endpoint chính

| Endpoint | Làm gì |
|---|---|
| `/health` | API sống hay không |
| `/status` | DB/model/pipeline status |
| `/pipeline/status` | Daily pipeline status |
| `/search` | Tìm title |
| `/onboarding/candidates` | Title cho user mới |
| `/recommend/user/{user_key}` | Gợi ý cá nhân |
| `/recommend/similar/{title_id}` | Title tương tự |
| `/recommend/onboarding` | Gợi ý cold-start |
| `/metrics` | Evaluation metrics |

### Có cần chạy lại không?

Có khi demo. Nhưng nếu chạy `.\start_hybridrec.ps1`, API đã được bật tự động.

---

## B23 - Streamlit frontend

### Làm gì?

Giao diện demo cho người dùng và hội đồng xem.

### Ở đâu?

`app/streamlit_app.py`

### Chạy như nào?

Nếu dùng Docker:

```powershell
docker compose up -d streamlit
```

Nếu chạy local:

```powershell
$env:API_BASE_URL="http://127.0.0.1:8000"
python -m streamlit run app/streamlit_app.py --server.port 8501
```

### UI có 6 tab

| Tab | Làm gì |
|---|---|
| Tổng quan | Metrics, kiến trúc, pipeline status |
| Người dùng mới | Cold-start onboarding |
| Gợi ý cá nhân | Nhập user key để recommend |
| Nội dung tương tự | Nhập title ID |
| Tìm kiếm | Search title |
| Đánh giá mô hình | Xem evaluation |

### Có cần chạy lại không?

Có khi demo. Nhưng `.\start_hybridrec.ps1` đã bật tự động.

---

## B24 - Smoke test trước khi demo

### Làm gì?

Kiểm tra nhanh toàn bộ hệ thống trước khi trình bày.

### Chạy như nào?

```powershell
python scripts/safe_check.py
Invoke-WebRequest http://localhost:8000/status -UseBasicParsing
Invoke-WebRequest http://localhost:8501/_stcore/health -UseBasicParsing
```

Test model:

```powershell
python models/content_engine.py --title-id 1 --top-n 5
python models/domain_router_recommender.py --mode hybrid --user-key mal_user_6642 --seed-title-id 1 --top-n 5
```

### Kết quả mong đợi

- API OK.
- Streamlit OK.
- DB có đủ row count.
- Model trả recommendation.

---

## B25 - Luồng demo nên trình bày với hội đồng

### Thứ tự demo khuyến nghị

1. Mở Streamlit: `http://localhost:8501`
2. Tab Tổng quan: chỉ số DB, pipeline, kiến trúc.
3. Tab Tìm kiếm: search thử một phim/anime.
4. Tab Nội dung tương tự: nhập `title_id=1`.
5. Tab Gợi ý cá nhân:
   - thử `mal_user_6642`
   - thử `ml25m_user_1`
6. Tab Người dùng mới: rating vài title rồi lấy recommendation.
7. Tab Đánh giá mô hình: show RMSE/P@10/Coverage.
8. Mở FastAPI docs nếu cần: `http://localhost:8000/docs`

### Câu nói ngắn gọn

```text
Hệ thống của em lấy metadata từ TMDB/Jikan, rating từ MAL và MovieLens-25M.
Dữ liệu được chuẩn hóa vào PostgreSQL star schema. Em train riêng SVD cho anime
và movie, kết hợp với TF-IDF content-based bằng hybrid router. FastAPI cung cấp
endpoint recommendation và Streamlit là giao diện demo.
```

---

## B26 - Khi nào KHÔNG nên chạy full pipeline?

Không nên chạy các lệnh này trước buổi demo nếu không cần:

```powershell
python run_etl.py
python etl/load_ratings.py
python etl/load_movielens25m_existing_movies.py --execute
python models/train_domain_svds.py --domain all --compare-baseline
python models/evaluate_domain_router.py
```

Vì chúng có thể:

- Gọi API lâu.
- Ghi thêm dữ liệu.
- Train/evaluate lâu.
- Làm thay đổi trạng thái báo cáo.

Trước demo chỉ nên chạy:

```powershell
.\start_hybridrec.ps1
python scripts/safe_check.py
```

---

## B27 - Tóm tắt toàn bộ luồng trong một dòng

```text
Raw CSV/API
-> ETL normalize/load
-> PostgreSQL star schema
-> train SVD anime/movie
-> build TF-IDF content engine
-> Hybrid Domain Router
-> evaluation artifacts
-> LLM Vietnamese descriptions
-> FastAPI endpoints
-> Streamlit demo
-> scheduler bảo trì hằng ngày
```
