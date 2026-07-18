# HybridRec - Tai lieu tu hoc project

Tai lieu nay giai thich project HybridRec theo cach de doc cho nguoi moi hoc code. Muc tieu khong phai hoc het Python, ma la hieu du de trinh bay voi thay ve:

- Dataset dang dung
- Tien xu ly du lieu
- Warehouse PostgreSQL
- Qua trinh train model
- Cach FastAPI va Streamlit demo ket qua

## 1. Project nay lam gi?

HybridRec la he thong goi y phim va anime theo so thich nguoi dung.

No ket hop 3 y tuong:

1. Collaborative Filtering bang SVD: hoc tu lich su rating cua user.
2. Content-Based bang TF-IDF: so sanh noi dung phim/anime dua tren ten, the loai, mo ta.
3. Hybrid Router: tron diem SVD va diem content de dua ra danh sach goi y.

Du lieu hien tai theo README:

| Thanh phan | So luong |
|---|---:|
| `dim_titles` | 10,004 titles |
| `fact_ratings` | 2,000,000 ratings |
| `title_descriptions_vi` | 775 ban dich tieng Viet |
| `evaluation_runs` | 6 lan danh gia |

Project hien co demo bang:

- FastAPI o port `8000`
- Streamlit o port `8501`
- PostgreSQL o port `5432`
- pgAdmin o port `5050`
- n8n o port `5678`
- scheduler tu dong chay pipeline hang ngay

## 2. Ban do thu muc

| Thu muc / file | Vai tro |
|---|---|
| `data/raw/` | Chua file CSV goc nhu `rating.csv`, `anime.csv`, MovieLens |
| `db/schema.sql` | Tao bang PostgreSQL theo star schema |
| `etl/` | Cac script nap, lam sach, map va patch du lieu |
| `models/` | Train SVD, TF-IDF, hybrid recommender, evaluation, LLM translation |
| `api/` | FastAPI backend |
| `app/` | Streamlit frontend |
| `scripts/` | Scheduler, daily pipeline, health check |
| `reports/` | Bao cao/artifact sinh ra khi chay pipeline |
| `docs/` | Tai lieu hoc, audit, hinh ve, bao cao |
| `tests/` | Unit/integration tests |
| `docker-compose.yml` | Chay toan bo he thong bang Docker |
| `start_hybridrec.ps1` | Script khoi dong nhanh tren Windows PowerShell |

## 3. Tu vung code can biet truoc

### Function la gi?

Function la mot "cai may nho" co ten. Dua input vao, no lam viec, roi tra ket qua.

Vi du doi song:

- May xay sinh to: dua trai cay vao, bam nut, nhan sinh to.
- Function: dua du lieu vao, goi function, nhan ket qua.

Trong code:

```python
def normalize_rating(score: float, minimum: float = 1.0, maximum: float = 10.0) -> float:
    return max(0.0, min(1.0, (score - minimum) / (maximum - minimum)))
```

Nghia la: co mot function ten `normalize_rating`, no doi rating tu thang 1-10 ve thang 0-1.

### Loop la gi?

Loop la lam lap lai mot viec cho tung phan tu.

Vi du: phat keo cho tung ban trong lop. Moi ban nhan 1 lan.

Trong project, loop hay dung khi doc tung batch rating, tung title can dich, tung ket qua goi y.

### Dictionary la gi?

Dictionary la "quyen so tra cuu" gom cap key-value.

Vi du:

```python
{"title_id": 1, "primary_title": "Toy Story"}
```

Nghia la:

- key `title_id` co gia tri `1`
- key `primary_title` co gia tri `Toy Story`

### DataFrame la gi?

DataFrame la bang du lieu trong Python, giong nhu Excel.

Vi du mot DataFrame rating:

| user_id | anime_id | rating |
|---:|---:|---:|
| 1 | 20 | 8 |
| 2 | 1535 | 10 |

Trong project, pandas doc CSV thanh DataFrame.

## 4. Luong tong the cua he thong

```text
TMDB API / Jikan API / MAL CSV / MovieLens CSV
        |
        v
ETL scripts trong etl/
        |
        v
PostgreSQL warehouse
        |
        +--> SVD Anime model
        +--> SVD Movie model
        +--> TF-IDF Content Engine
        |
        v
Hybrid Domain Router
        |
        v
FastAPI backend
        |
        v
Streamlit UI
```

Hay hieu don gian:

1. Lay du lieu goc.
2. Lam sach va dua vao database.
3. Train model.
4. API dung model de goi y.
5. UI goi API va hien thi cho nguoi dung.

## 5. Database / Warehouse

File chinh: `db/schema.sql`

Project dung star schema, tuc la co bang fact o giua va cac bang dimension xung quanh.

### 5.1 Bang `dim_titles`

Doan schema:

```sql
CREATE TABLE IF NOT EXISTS dim_titles (
    title_id SERIAL PRIMARY KEY,
    source_id TEXT NOT NULL,
    title_type TEXT NOT NULL,
    primary_title TEXT NOT NULL,
    genres JSONB,
    synopsis TEXT,
    release_date DATE,
    popularity_score NUMERIC,
    poster_url TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (source_id, title_type)
);
```

Y nghia:

| Cot | Nghia |
|---|---|
| `title_id` | ID noi bo trong database |
| `source_id` | ID goc tu TMDB/Jikan |
| `title_type` | Loai noi dung: `MOVIE`, `TV`, `ANIME` |
| `primary_title` | Ten phim/anime |
| `genres` | Danh sach the loai |
| `synopsis` | Mo ta noi dung |
| `release_date` | Ngay phat hanh |
| `popularity_score` | Diem pho bien |
| `poster_url` | Anh poster |

Dong quan trong:

```sql
UNIQUE (source_id, title_type)
```

Nghia la cung mot source ID va cung loai title thi khong duoc lap lai. Vi du TMDB movie ID 862 chi nen co mot dong MOVIE.

### 5.2 Bang `dim_users`

```sql
CREATE TABLE IF NOT EXISTS dim_users (
    user_id SERIAL PRIMARY KEY,
    username TEXT UNIQUE NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

User trong project khong dung truc tiep so ID goc. No duoc namespace:

- MAL: `mal_user_1`, `mal_user_2`, ...
- MovieLens: `ml25m_user_1`, `ml25m_user_2`, ...

Ly do: user ID `1` o MAL va user ID `1` o MovieLens khong phai cung mot nguoi.

### 5.3 Bang `dim_dates`

```sql
CREATE TABLE IF NOT EXISTS dim_dates (
    date_id SERIAL PRIMARY KEY,
    full_date DATE UNIQUE NOT NULL,
    year INT,
    month INT,
    quarter INT,
    day_of_week INT
);
```

Bang nay luu ngay thang de rating gan vao ngay nao.

### 5.4 Bang `fact_ratings`

```sql
CREATE TABLE IF NOT EXISTS fact_ratings (
    rating_id SERIAL PRIMARY KEY,
    user_id INT REFERENCES dim_users(user_id),
    title_id INT REFERENCES dim_titles(title_id),
    date_id INT REFERENCES dim_dates(date_id),
    rating_score NUMERIC,
    rated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

Day la bang quan trong nhat cho model. Moi dong la mot lan user cham diem cho mot title.

Vi du:

| user_id | title_id | rating_score |
|---:|---:|---:|
| 12 | 1 | 8 |

Nghia la user noi bo `12` da cham title noi bo `1` la `8/10`.

## 6. ETL - nap du lieu vao warehouse

ETL la 3 buoc:

- Extract: lay du lieu.
- Transform: chuan hoa du lieu.
- Load: dua vao database.

### 6.1 Nap rating anime tu MAL

File chinh: `etl/load_ratings.py`

File nay doc:

```python
DEFAULT_RATING_CSV = ROOT / "data" / "raw" / "rating.csv"
DEFAULT_ANIME_CSV = ROOT / "data" / "raw" / "anime.csv"
```

Nghia la rating anime nam trong `data/raw/rating.csv`, metadata anime nam trong `data/raw/anime.csv`.

#### Bo rating loi `-1`

Doan code:

```python
valid = chunk.loc[chunk["rating"] != -1, ["user_id", "anime_id", "rating"]].copy()
```

Giai thich:

- `chunk` la mot phan nho cua file CSV.
- `chunk["rating"] != -1` nghia la chi lay rating khac `-1`.
- Trong dataset MAL, `-1` thuong co nghia la user da xem nhung chua cham diem.

Neu khong bo `-1`, model se hieu nham `-1` la diem cuc te, trong khi that ra do la "chua co diem".

#### Namespace user MAL

Doan code:

```python
usernames = [(f"mal_user_{int(user_id)}",) for user_id in unique_ids]
```

Giai thich:

- Neu `user_id = 99`, code tao thanh `mal_user_99`.
- Chu `mal_user_` cho biet user nay den tu MAL.

Vi du:

| user_id goc | username trong DB |
|---:|---|
| 1 | `mal_user_1` |
| 99 | `mal_user_99` |

#### Map anime ID sang title ID

Doan query:

```sql
SELECT source_id::bigint AS anime_id, title_id
FROM dim_titles
WHERE title_type = 'ANIME'
```

Nghia la:

- Lay anime trong `dim_titles`.
- Doi `source_id` thanh `anime_id`.
- Dung no de map rating CSV vao `title_id` noi bo.

### 6.2 Nap rating MovieLens

File chinh: `etl/load_movielens25m_existing_movies.py`

File nay doc MovieLens 25M:

- `ratings.csv`
- `links.csv`
- `movies.csv`

Nhung no chi load rating cua movie da co san trong warehouse. Khong tu tao movie moi.

#### Mapping MovieLens sang warehouse

Luong mapping:

```text
ratings.movieId
    |
    v
links.csv: movieId -> tmdbId
    |
    v
dim_titles.source_id = tmdbId
    |
    v
dim_titles.title_id
```

Doan SQL lay movie trong warehouse:

```sql
SELECT title_id, source_id, primary_title
FROM dim_titles
WHERE title_type = 'MOVIE'
```

Nghia la chi lay cac row co `title_type = 'MOVIE'`.

#### Doi rating MovieLens tu 0.5-5 sang 1-10

Doan code:

```python
ratings["rating_score"] = ratings["rating"].astype(float) * 2.0
```

Tai sao can nhan 2?

- MAL rating: thang 1-10.
- MovieLens rating: thang 0.5-5.0.
- Neu tron truc tiep thi khong cong bang.

Vi du:

| MovieLens goc | Sau khi nhan 2 | Nghia |
|---:|---:|---|
| 3.0 | 6.0 | Trung binh kha |
| 4.5 | 9.0 | Rat thich |
| 5.0 | 10.0 | Toi da |

#### Namespace user MovieLens

Doan code:

```python
usernames = [f"ml25m_user_{int(user_id)}" for user_id in unique_ids]
```

Vi du:

| user_id goc | username trong DB |
|---:|---|
| 1 | `ml25m_user_1` |
| 99 | `ml25m_user_99` |

Neu khong namespace, `mal_user_1` va `ml25m_user_1` co the bi nham thanh cung mot nguoi.

#### Convert timestamp sang ngay

Doan code:

```python
ratings["rated_at"] = pd.to_datetime(ratings["timestamp"], unit="s", utc=True)
ratings["rating_date"] = ratings["rated_at"].dt.date
```

Giai thich:

- MovieLens luu thoi gian rating bang Unix timestamp.
- Code doi no thanh ngay gio de map voi `dim_dates`.

### 6.3 Patch metadata thieu

File: `etl/patch_missing.py`

Dung de bo sung `genres` va `synopsis` bi thieu bang TMDB/Jikan API.

Y tuong:

- Tim title nao thieu metadata.
- Goi API lay lai.
- Neu API loi nhieu lan thi ghi fallback de khong bi ket mai.

Fallback synopsis:

```text
Not available due to source API error
```

Day la cau danh dau "khong lay duoc mo ta do loi API".

## 7. Train SVD theo domain

File chinh: `models/train_domain_svds.py`

Project train 2 model rieng:

| Domain | User prefix | Title type | File output |
|---|---|---|---|
| Anime | `mal_user_` | `ANIME` | `svd_anime.pkl` |
| Movie | `ml25m_user_` | `MOVIE` | `svd_movie.pkl` |

Doan config:

```python
DOMAINS = {
    "anime": DomainConfig(
        name="anime",
        user_prefix="mal_user_",
        title_type="ANIME",
        output_name="svd_anime.pkl",
    ),
    "movie": DomainConfig(
        name="movie",
        user_prefix="ml25m_user_",
        title_type="MOVIE",
        output_name="svd_movie.pkl",
    ),
}
```

### 7.1 Tai rating theo domain

Doan SQL:

```sql
SELECT du.username AS user_id, fr.title_id::text AS title_id, fr.rating_score::float AS rating
FROM fact_ratings fr
JOIN dim_users du ON fr.user_id = du.user_id
JOIN dim_titles dt ON fr.title_id = dt.title_id
WHERE du.username LIKE :user_pattern
  AND dt.title_type = :title_type
  AND fr.rating_score IS NOT NULL
```

Giai thich:

- Join `fact_ratings` voi `dim_users` de biet username.
- Join `fact_ratings` voi `dim_titles` de biet title type.
- Neu train anime thi lay `mal_user_%` va `ANIME`.
- Neu train movie thi lay `ml25m_user_%` va `MOVIE`.

Tai sao phai tach?

Vi anime va movie co hanh vi rating khac nhau. Neu tron tat ca vao mot model, model co the hoc bi lech.

### 7.2 Reader rating scale

Doan code:

```python
reader = Reader(rating_scale=(1, 10))
```

Nghia la noi voi thu vien Surprise: rating trong project nam tren thang 1 den 10.

Neu de mac dinh 1-5, model se hieu sai thang diem.

### 7.3 Chia train/test

Doan code:

```python
trainset, testset = train_test_split(data, test_size=args.test_size, random_state=args.random_state)
```

Giai thich:

- `trainset`: du lieu cho model hoc.
- `testset`: du lieu giu lai de kiem tra.
- `test_size = 0.2` nghia la 20% du lieu de test.
- `random_state = 42` de moi lan chia deu giong nhau, de ket qua co the lap lai.

Vi du neu co 1,000,000 ratings:

- 800,000 ratings de train.
- 200,000 ratings de test.

### 7.4 Cau hinh SVD

Doan code:

```python
model = SVD(
    n_factors=args.n_factors,
    n_epochs=args.n_epochs,
    lr_all=args.lr_all,
    reg_all=args.reg_all,
    random_state=args.random_state,
    verbose=False,
)
```

Mac dinh CLI:

| Tham so | Gia tri | Giai thich don gian |
|---|---:|---|
| `n_factors` | 80 | Model mo ta user/title bang 80 dac diem an |
| `n_epochs` | 80 | Hoc lap lai 80 vong |
| `lr_all` | 0.004 | Moi lan sai thi sua nhe bao nhieu |
| `reg_all` | 0.10 | Phanh de model khong hoc qua da |

Vi du de hieu `n_factors`:

Thay vi noi mot user chi thich "hanh dong" hay "tinh cam", model co 80 truc an nhu:

- thich hanh dong
- thich hai
- thich anime hoc duong
- thich phim cu
- thich phim noi tieng
- ...

Nhung cac truc nay la so ma model tu hoc, khong phai ten ro rang nhu con nguoi dat.

### 7.5 Fit model

Doan code:

```python
model.fit(trainset)
predictions = model.test(testset)
rmse = accuracy.rmse(predictions, verbose=False)
mae = accuracy.mae(predictions, verbose=False)
```

Giai thich:

- `.fit(trainset)`: cho model hoc tu rating that.
- `.test(testset)`: bat model doan rating tren du lieu chua tung hoc.
- `RMSE`: do sai so lon bi phat nang.
- `MAE`: sai trung binh tuyet doi.

Vi du:

| Rating that | Model doan | Sai |
|---:|---:|---:|
| 8 | 7 | 1 |
| 10 | 8 | 2 |

RMSE se phat sai so 2 nang hon MAE.

### 7.6 Luu model

Doan code:

```python
dump.dump(str(model_path), algo=model)
```

Nghia la luu model da train ra file `.pkl`, de API dung lai ma khong can train moi lan.

## 8. Content-Based bang TF-IDF

File chinh: `models/content_engine.py`

Muc tieu: tim cac title co noi dung giong nhau.

### 8.1 Bo metadata fallback

Doan SQL:

```sql
WHERE synopsis IS NOT NULL
  AND btrim(synopsis) <> ''
  AND synopsis <> :fallback_text
  AND genres IS NOT NULL
  AND jsonb_array_length(genres) > 0
  AND NOT (genres @> CAST(:fallback_genres AS jsonb))
```

Giai thich:

- Bo synopsis rong.
- Bo synopsis la cau loi API.
- Bo genres rong.
- Bo genres co fallback loi.

Neu khong bo, TF-IDF se hoc ca cau loi `"Not available due to source API error"`, lam cac phim loi bi xem la giong nhau gia tao.

### 8.2 Ghep `content_text`

Doan code:

```python
titles["content_text"] = (
    titles["primary_title"].fillna("")
    + " "
    + titles["genres_text"].fillna("")
    + " "
    + titles["synopsis"].fillna("")
)
```

Nghia la moi title duoc bien thanh mot doan chu gom:

```text
ten phim + the loai + mo ta
```

Vi du:

```text
Toy Story Animation Comedy Family A cowboy doll is profoundly threatened...
```

Sau do TF-IDF dung doan chu nay de so sanh voi title khac.

### 8.3 Cau hinh TF-IDF

Doan code:

```python
vectorizer = TfidfVectorizer(
    stop_words="english",
    ngram_range=(1, 2),
    min_df=2,
    max_features=50_000,
)
```

Giai thich:

| Tham so | Nghia |
|---|---|
| `stop_words="english"` | Bo cac tu tieng Anh qua pho bien nhu "the", "a", "and" |
| `ngram_range=(1, 2)` | Xem ca 1 tu va cum 2 tu |
| `min_df=2` | Tu nao xuat hien duoi 2 title thi bo |
| `max_features=50_000` | Giu toi da 50,000 dac trung tu/cum tu |

TF-IDF co the hieu don gian la:

- Tu nao xuat hien nhieu trong mot phim thi quan trong.
- Nhung tu xuat hien o qua nhieu phim thi bi giam trong so.

### 8.4 Tinh similarity

Doan code:

```python
scores = cosine_similarity(self.matrix[row_index], self.matrix).ravel()
```

Giai thich:

- Moi title sau TF-IDF thanh mot day so.
- `cosine_similarity` so sanh 2 day so xem giong nhau bao nhieu.
- Diem gan 1: rat giong.
- Diem gan 0: it giong.

Vi du:

- Hai anime cung co tu "school", "friendship", "comedy" co the gan nhau.
- Mot phim kinh di va mot anime hoc duong co the xa nhau.

## 9. Hybrid Domain Router

File chinh: `models/domain_router_recommender.py`

Day la trai tim recommendation production.

### 9.1 Xac dinh user thuoc domain nao

Doan code:

```python
def username_to_domain(username: str | None) -> str | None:
    if not username:
        return None
    if username.startswith("mal_user_"):
        return "anime"
    if username.startswith("ml25m_user_"):
        return "movie"
    return None
```

Giai thich:

| Username | Domain |
|---|---|
| `mal_user_6642` | anime |
| `ml25m_user_100` | movie |
| rong/khac | khong biet |

### 9.2 Xac dinh title thuoc domain nao

Doan code:

```python
if value == "ANIME":
    return "anime"
if value == "MOVIE":
    return "movie"
```

Nghia la:

- Title `ANIME` thi dung anime domain.
- Title `MOVIE` thi dung movie domain.

### 9.3 Cong thuc hybrid

Doan code quan trong:

```python
score = alpha * svd_score + (1 - alpha) * content_score
```

Giai thich:

- `svd_score`: diem do SVD du doan theo hanh vi rating.
- `content_score`: diem giong nhau ve noi dung.
- `alpha`: muc uu tien SVD.

Vi du neu:

- `alpha = 0.7`
- `svd_score = 0.8`
- `content_score = 0.5`

Thi:

```text
score = 0.7 * 0.8 + 0.3 * 0.5
      = 0.56 + 0.15
      = 0.71
```

Nghia la ket qua cuoi cung nghieng ve SVD hon content.

### 9.4 Luong request goi y ca nhan

```text
Nhan user_key
    |
    v
Kiem tra prefix mal_user_ hay ml25m_user_
    |
    v
Chon domain anime/movie
    |
    v
Lay model SVD dung domain
    |
    v
Lay candidate title
    |
    v
Tinh diem
    |
    v
Tra ve top N title
```

### 9.5 Luong request title tuong tu

```text
Nhan title_id
    |
    v
Tim title trong content engine
    |
    v
Tinh cosine similarity voi cac title khac
    |
    v
Tra ve top N title gan nhat
```

## 10. LLM Translation

File chinh:

- `models/generate_descriptions.py`
- `models/batch_translate_descriptions.py`
- `models/persist_description_vi_to_db.py`

### 10.1 Router dich synopsis

Provider order trong `generate_descriptions.py`:

```python
providers = [
    ("Groq", _translate_with_groq),
    ("Gemini", _translate_with_gemini),
    ("OpenRouter", _translate_with_openrouter),
]
```

Nghia la:

1. Thu Groq truoc.
2. Groq loi thi thu Gemini.
3. Gemini loi thi thu OpenRouter.

### 10.2 Prompt dich

Doan prompt:

```python
TRANSLATION_PROMPT = (
    "Translate the following English movie/anime synopsis into natural Vietnamese. "
    "Keep character names and title-specific proper nouns unchanged. "
    "Return only the Vietnamese translation, without explanations.\n\n"
    "{text}"
)
```

Y nghia:

- Dich synopsis sang tieng Viet tu nhien.
- Giu nguyen ten nhan vat, ten rieng.
- Chi tra ban dich, khong giai thich them.

### 10.3 Batch translation

File `models/batch_translate_descriptions.py` dung de dich nhieu title theo batch.

Y tuong:

- Doc cac title chua dich.
- Bo qua synopsis fallback loi API.
- Goi router dich.
- Ghi ket qua vao JSONL.
- Ghi checkpoint de dung giua chung van chay tiep duoc.

### 10.4 Persist vao DB

File `models/persist_description_vi_to_db.py` dua ban dich tu artifact vao bang database `title_descriptions_vi`.

Day la ly do UI/API co the hien thi mo ta tieng Viet.

## 11. API Backend

File chinh: `api/main.py`

FastAPI co cac endpoint:

| Endpoint | Nghia |
|---|---|
| `GET /health` | Kiem tra API song hay khong |
| `GET /status` | Kiem tra DB, artifact model, so dong du lieu |
| `GET /pipeline/status` | Xem trang thai daily pipeline |
| `GET /search` | Tim title theo keyword |
| `GET /onboarding/candidates` | Lay title cho user moi danh gia |
| `GET /recommend/user/{user_key}` | Goi y ca nhan theo user |
| `GET /recommend/similar/{title_id}` | Goi y noi dung tuong tu |
| `POST /recommend/onboarding` | Goi y cho user moi dua tren rating tam |
| `GET /metrics` | Lay metric danh gia model |

Vi du luong API:

```text
Streamlit goi /recommend/user/ml25m_user_1
    |
    v
FastAPI nhan request
    |
    v
api/services/recommender_service.py goi model
    |
    v
domain_router_recommender tra danh sach title
    |
    v
FastAPI tra JSON ve Streamlit
```

## 12. Streamlit UI

File chinh: `app/streamlit_app.py`

UI co 6 tab:

| Tab | Chuc nang |
|---|---|
| Tong quan | Metrics, kien truc, pipeline status |
| Nguoi dung moi | Cold-start onboarding: danh gia nhanh title roi goi y |
| Goi y ca nhan | Nhap `user_key` de lay recommendation |
| Noi dung tuong tu | Nhap `title_id` de xem title tuong tu |
| Tim kiem | Search phim/anime |
| Danh gia mo hinh | Xem evaluation runs va metric |

UI khong train model. UI chi goi API.

## 13. Docker va khoi dong he thong

File chinh: `docker-compose.yml`

Services:

| Service | Port | Vai tro |
|---|---:|---|
| `postgres` | 5432 | Database |
| `pgadmin` | 5050 | Quan ly PostgreSQL bang web |
| `n8n` | 5678 | Automation workflow |
| `api` | 8000 | FastAPI backend |
| `streamlit` | 8501 | Frontend demo |
| `scheduler` | none | Chay daily pipeline |

Lenh khoi dong nhanh:

```powershell
.\start_hybridrec.ps1
```

Luu y quan trong: Docker Desktop phai dang chay truoc. Neu gap loi:

```text
open //./pipe/dockerDesktopLinuxEngine: The system cannot find the file specified
```

thi nghia la Docker Desktop chua bat hoac Docker Engine chua san sang.

## 14. Scheduler va daily pipeline

Files:

- `scripts/scheduler.py`
- `scripts/run_daily_pipeline.py`

Scheduler dung APScheduler:

```python
trigger = CronTrigger(hour=hour, minute=minute, timezone=timezone_name)
```

Mac dinh:

- Timezone: `Asia/Bangkok`
- Gio: `02:00`

Daily pipeline co cac stage:

| Stage | Viec lam |
|---|---|
| `metadata_refresh` | Chay `run_etl.py --daily` |
| `patch_missing_metadata` | Patch metadata thieu |
| `translate_new_synopses` | Dich synopsis moi |
| `persist_translations` | Luu ban dich vao DB |
| `safe_check` | Kiem tra an toan he thong |

Pipeline co file lock:

```python
LOCK_PATH = REPORTS_DIR / ".pipeline.lock"
```

Nghia la tranh viec 2 pipeline chay cung luc.

## 15. Evaluation

Files:

- `models/evaluate.py`
- `models/evaluate_cohorts.py`
- `models/evaluate_domain_router.py`

Metric chinh:

| Metric | Nghia don gian |
|---|---|
| RMSE | Sai so du doan rating, phat nang loi lon |
| MAE | Sai so trung binh de hieu hon |
| Precision@5 | Trong 5 goi y dau, bao nhieu cai dung |
| Precision@10 | Trong 10 goi y dau, bao nhieu cai dung |
| NDCG@10 | Dung hay khong va dung o vi tri cao hay thap |
| HitRate@10 | User co it nhat 1 goi y dung trong top 10 khong |
| Coverage | He thong co goi y duoc nhieu title khac nhau khong |

Theo README:

| Cohort | RMSE | MAE | P@10 | Coverage |
|---|---:|---:|---:|---:|
| Anime/MAL | 1.1680 | 0.8779 | 0.0673 | 35.29% |
| Movie/ML-25M | 1.6002 | 1.2004 | 0.0174 | 58.33% |
| Global router | 1.4009 | 1.0392 | 0.0445 | 34.10% |

Diem can nho khi bao ve:

- RMSE movie cao hon anime vi MovieLens duoc map vao movie co san trong warehouse, khong phai toan bo MovieLens catalog.
- Global metric co the giam sau khi them MovieLens vi bai toan kho hon, domain rong hon.
- Coverage tang/co y nghia vi he thong co the goi y nhieu title hon.

## 16. Nhung file nen doc theo thu tu

Neu ban muon hoc de bao ve, doc theo thu tu nay:

1. `README.md`
2. `db/schema.sql`
3. `etl/load_ratings.py`
4. `etl/load_movielens25m_existing_movies.py`
5. `models/train_domain_svds.py`
6. `models/content_engine.py`
7. `models/domain_router_recommender.py`
8. `api/main.py`
9. `app/streamlit_app.py`
10. `scripts/run_daily_pipeline.py`

Dung doc het tat ca file mot luc. Hay doc theo luong du lieu:

```text
CSV -> ETL -> Database -> Model -> API -> UI
```

## 17. Cau tra loi mau voi thay huong dan

### Cau 1: Dataset cua em gom nhung gi?

Project su dung metadata tu TMDB/Jikan va rating tu MAL + MovieLens-25M. MAL cung cap rating anime theo thang 1-10, MovieLens cung cap rating movie theo thang 0.5-5.0 va duoc nhan 2 de dong bo ve thang 1-10. User duoc namespace thanh `mal_user_*` va `ml25m_user_*` de tranh trung ID giua hai nguon.

### Cau 2: Em tien xu ly nhu the nao?

Em bo rating MAL co gia tri `-1` vi do la chua cham diem. Voi MovieLens, em map `movieId` sang `tmdbId` qua `links.csv`, sau do map vao `dim_titles.source_id` de lay `title_id`. Chi cac rating map duoc vao movie da co trong warehouse moi duoc load. Metadata loi API duoc gan sentinel text va bi loai khoi TF-IDF.

### Cau 3: Model cua em train ra sao?

Em train rieng 2 SVD: anime cho `mal_user_* + ANIME`, movie cho `ml25m_user_* + MOVIE`. Ca hai dung rating scale 1-10. Ngoai SVD, em xay content engine bang TF-IDF tren `primary_title + genres + synopsis`. Khi goi y, Hybrid Router chon domain theo prefix user va tron diem theo cong thuc `score = alpha * svd_score + (1 - alpha) * content_score`.

### Cau 4: Vi sao can Hybrid?

SVD manh khi user da co lich su rating, nhung yeu voi cold-start hoac item it rating. Content-based dung metadata nen co the goi y title tuong tu dua tren noi dung. Hybrid ket hop ca hai de on dinh hon.

### Cau 5: Diem yeu hien tai la gi?

MovieLens chi load duoc rating cua movie map duoc vao warehouse, nen tap movie khong dai dien toan bo MovieLens. RMSE movie va global con cao. API/frontend da demo duoc, nhung chat luong model van co the cai thien bang reranking, better candidate generation, them metadata va evaluation theo cohort.

## 18. Bai tap tu hoc nho

1. Mo `etl/load_ratings.py`, tim dong bo `rating == -1`.
2. Mo `etl/load_movielens25m_existing_movies.py`, tim dong nhan `rating * 2.0`.
3. Mo `models/train_domain_svds.py`, tim `Reader(rating_scale=(1, 10))`.
4. Mo `models/content_engine.py`, tim `TfidfVectorizer`.
5. Mo `models/domain_router_recommender.py`, tim cong thuc hybrid score.
6. Mo `api/main.py`, tim endpoint `/recommend/user/{user_key}`.
7. Chay demo va thu nhap:

```text
mal_user_6642
ml25m_user_1
```

## 19. Tom tat 1 phut de hoc thuoc

HybridRec la he thong goi y phim va anime ket hop collaborative filtering va content-based filtering. Du lieu rating den tu MAL va MovieLens-25M, duoc chuan hoa ve thang diem 1-10 va namespace user theo nguon. Warehouse dung star schema gom `dim_titles`, `dim_users`, `dim_dates`, `fact_ratings`. Model SVD duoc train rieng cho anime va movie, con TF-IDF dung ten, the loai va synopsis de tinh do tuong tu noi dung. Khi goi y, Domain Router chon dung model theo user prefix va tron diem SVD voi diem content theo alpha. FastAPI cung cap endpoint recommendation, Streamlit hien thi demo 6 tab, va Docker Compose chay toan bo he thong.
