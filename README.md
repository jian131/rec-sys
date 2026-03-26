# HybridRec

**Ứng dụng trí tuệ nhân tạo xây dựng hệ thống gợi ý phim và anime theo sở thích người dùng**

Đồ án tốt nghiệp — Đại học Thủy Lợi, Khoa Công nghệ thông tin
Sinh viên: **Phạm Năng Ân** (2251161935) · GVHD: ThS. Vũ Thành Vinh

---

## Kiến trúc hệ thống (v2.0.0)

```
┌─────────────────────────────────────────────────────────────┐
│                        HybridRec                            │
│                                                             │
│  Nguồn dữ liệu          ETL Pipeline         Warehouse     │
│  ┌──────────┐           ┌──────────────┐     ┌──────────┐  │
│  │ TMDB API │──────────▶│extract_tmdb  │────▶│          │  │
│  └──────────┘           └──────────────┘     │ Star     │  │
│  ┌──────────┐           ┌──────────────┐     │ Schema   │  │
│  │Jikan API │──────────▶│extract_jikan │────▶│          │  │
│  └──────────┘           └──────────────┘     │PostgreSQL│  │
│                         ┌──────────────┐     │+ DuckDB  │  │
│                         │transform_load│────▶│          │  │
│  ┌──────────┐           └──────────────┘     └────┬─────┘  │
│  │Gemini API│──────────▶ description_vi            │        │
│  └──────────┘                                      │        │
│                                             ┌──────▼─────┐  │
│  Lập lịch: n8n              Models          │  FastAPI   │  │
│  ┌──────────┐           ┌──────────────┐   └──────┬─────┘  │
│  │   n8n    │──trigger─▶│ SVD (Collab) │          │        │
│  └──────────┘           │TF-IDF+Cosine │   ┌──────▼─────┐  │
│                         │ (Content-CB) │   │ Streamlit  │  │
│                         └──────────────┘   │ Dashboard  │  │
│                                             └────────────┘  │
│  Triển khai: Docker Compose                                  │
└─────────────────────────────────────────────────────────────┘
```

### Stack kỹ thuật

| Thành phần              | Công nghệ                          |
| ----------------------- | ---------------------------------- |
| Ngôn ngữ                | Python ≥ 3.11                      |
| ETL / Transform         | Pandas ≥ 2.0 (vectorized)          |
| OLTP Storage            | PostgreSQL ≥ 15                    |
| OLAP / Analytics        | DuckDB ≥ 0.10                      |
| Collaborative Filtering | Surprise · SVD                     |
| Content-Based Filtering | scikit-learn · TF-IDF + Cosine     |
| LLM (mô tả tiếng Việt)  | Gemini API (`google-generativeai`) |
| Scheduler               | n8n                                |
| REST API                | FastAPI ≥ 0.110                    |
| Dashboard               | Streamlit ≥ 1.30                   |
| Container               | Docker Compose ≥ 2.20              |
| Testing                 | pytest                             |
| Nguồn dữ liệu           | TMDB API v3 · Jikan API v4         |

### Lược đồ hình sao (Star Schema)

```
                    dim_date
                       │
dim_user ──── fact_ratings ──── dim_movie ──── dim_genre
                       │
                   dim_anime ──── dim_genre
```

**Fact**: `fact_ratings`
**Dimensions**: `dim_movie`, `dim_anime`, `dim_user`, `dim_date`, `dim_genre`
**Support**: `llm_metadata`, `etl_checkpoints`, `etl_staging_*`

---

## Cấu trúc thư mục

```
rec-sys/
├── exploration/          # Khảo sát API (Tuần 1-2)
│   └── api_test.py
├── etl/                  # ETL pipeline (Tuần 3-4)
│   ├── extract_tmdb.py
│   ├── extract_jikan.py
│   └── transform_load.py
├── models/               # Huấn luyện mô hình (Tuần 6-8)
│   ├── train_svd.py
│   └── build_tfidf.py
├── api/                  # FastAPI backend (Tuần 10-11)
│   └── main.py
├── app/                  # Streamlit dashboard (Tuần 10-11)
│   └── ui.py
├── specs/                # Đặc tả tính năng
│   ├── 001-hybridrec-tong-the-spec/
│   └── 002-api-survey-spec/
├── docker-compose.yml
├── .env                  # Không commit — xem .env.example
└── requirements.txt
```

---

## Cài đặt nhanh

```bash
# 1. Clone
git clone git@github.com:j1an3/rec-sys.git
cd rec-sys

# 2. Tạo môi trường ảo
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # Linux/macOS

# 3. Cài thư viện
pip install -r requirements.txt

# 4. Cấu hình biến môi trường
copy .env.example .env          # rồi điền token vào .env
```

### Chạy khảo sát API (Tuần 1-2)

```bash
python exploration/api_test.py
```

---

## Tiến độ thực hiện

| Tuần  | Thời gian          | Nội dung                                                             | Trạng thái      |
| ----- | ------------------ | -------------------------------------------------------------------- | --------------- |
| 1–2   | 23/03 – 05/04/2026 | Phân tích yêu cầu, khảo sát API (TMDB + Jikan), thiết kế Star Schema | ✅ Hoàn thành   |
| 3–4   | 06/04 – 19/04/2026 | Xây dựng ETL pipeline, nạp dữ liệu vào warehouse                     | ⬜ Chưa bắt đầu |
| 5     | 20/04 – 26/04/2026 | Cấu hình n8n scheduler, xử lý lỗi và retry tự động                   | ⬜ Chưa bắt đầu |
| 6–8   | 27/04 – 17/05/2026 | Xây dựng & huấn luyện mô hình gợi ý kết hợp                          | ⬜ Chưa bắt đầu |
| 9     | 18/05 – 24/05/2026 | Tích hợp Gemini API sinh mô tả tiếng Việt                            | ⬜ Chưa bắt đầu |
| 10–11 | 25/05 – 07/06/2026 | Phát triển FastAPI + Streamlit dashboard                             | ⬜ Chưa bắt đầu |
| 12–13 | 08/06 – 21/06/2026 | Đánh giá & so sánh 3 phương pháp gợi ý, hoàn thiện hệ thống          | ⬜ Chưa bắt đầu |
| 14    | 22/06 – 28/06/2026 | Viết báo cáo, chuẩn bị slide bảo vệ                                  | ⬜ Chưa bắt đầu |

---

## Tài liệu tham khảo

- Harper & Konstan (2015). _The MovieLens Datasets_. ACM TIIS.
- Koren, Bell & Volinsky (2009). _Matrix Factorization Techniques for Recommender Systems_. IEEE Computer.
- He et al. (2017). _Neural Collaborative Filtering_. WWW 2017.
- [TMDB API Documentation](https://developer.themoviedb.org/docs)
- [Jikan API Documentation](https://docs.api.jikan.moe/)
