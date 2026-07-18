# Demo Script - HybridRec

## 1. Mục Tiêu Demo

HybridRec là hệ thống gợi ý phim và anime theo sở thích người dùng. Demo này chứng minh hệ thống đã có dữ liệu thực tế, warehouse PostgreSQL, hybrid recommender, FastAPI và Streamlit UI chạy được. Recommender chính dùng domain router để tách luồng anime/MAL và movie/ML-25M, sau đó kết hợp collaborative filtering và content-based similarity. Buổi demo chỉ chạy API/UI read-only, không chạy ETL, không train model và không gọi external LLM API.

## 2. Chuẩn Bị Trước Demo

Chạy từ root project:

```powershell
docker compose up -d
.venv312\Scripts\python.exe scripts\safe_check.py
.venv312\Scripts\python.exe -m uvicorn api.main:app --reload --host 127.0.0.1 --port 8000
.venv312\Scripts\python.exe -m streamlit run app\streamlit_app.py
```

Ghi chú:

- Mở FastAPI ở terminal riêng.
- Mở Streamlit ở terminal riêng.
- Dùng `.venv312` vì stable recommender dùng `scikit-surprise`.

## 3. API Demo Order

Mở lần lượt các URL:

```text
http://127.0.0.1:8000/health
http://127.0.0.1:8000/status
http://127.0.0.1:8000/search?q=naruto&limit=5
http://127.0.0.1:8000/onboarding/candidates?domain=mixed&limit=10
http://127.0.0.1:8000/recommend/user/mal_user_6642?top_n=10
http://127.0.0.1:8000/recommend/user/ml25m_user_1?top_n=10
http://127.0.0.1:8000/recommend/similar/1?top_n=10
http://127.0.0.1:8000/metrics
```

Ý nghĩa từng endpoint:

- `/health`: chứng minh API đang chạy.
- `/status`: chứng minh DB, model artifacts và evaluation tables sẵn sàng.
- `/search`: tìm title trong warehouse.
- `/onboarding/candidates`: lấy title ban đầu cho user mới rate trong demo cold-start.
- `/recommend/onboarding`: POST endpoint tạo recommendation session-only từ các title user mới vừa rate.
- `/recommend/user/mal_user_6642`: gợi ý cho anime user.
- `/recommend/user/ml25m_user_1`: gợi ý cho movie user.
- `/recommend/similar/1`: gợi ý title tương tự theo content engine/domain router.
- `/metrics`: xem các evaluation runs đã persist.

## 4. Streamlit Demo Order

1. `Tổng quan`: đọc row counts, model status, candidate-generation status.
2. `Người dùng mới`: chọn `Kết hợp phim và anime`, tạo 10 onboarding titles, rate ít nhất 5 title, sau đó lấy recommendation cho user mới.
3. `Tìm kiếm`: tìm `frieren` hoặc `naruto`.
4. `Nội dung tương tự`: nhập `title_id=1`, `top_n=10`.
5. `Gợi ý cá nhân`:
   - chạy `mal_user_6642`;
   - chạy `ml25m_user_1`.
6. `Đánh giá mô hình`: mở evaluation results và nói ngắn về RMSE, P@10, NDCG/HitRate/Coverage.

## 5. Câu Nói Mẫu Khi Demo

Giới thiệu data:

> Hệ thống dùng metadata từ TMDB/Jikan, ratings từ MAL cho anime và ML-25M cho phim. Dữ liệu hiện được lưu trong PostgreSQL unified warehouse với `dim_titles`, `dim_users`, `dim_dates` và `fact_ratings`.

Giải thích domain router:

> Vì MAL users và ML-25M users là hai cộng đồng khác nhau, em không ép một SVD global học cả hai miền. Domain router suy luận user hoặc title thuộc anime/movie, sau đó dùng SVD theo miền và content fallback khi cần.

Giải thích recommendations:

> Với user đã có lịch sử rating, hệ thống dùng collaborative signal từ SVD theo domain. Với similar-title hoặc cold-start, hệ thống dùng TF-IDF trên title, genres và synopsis để tìm nội dung tương tự.

Giải thích New User Demo:

> Với user mới chưa có lịch sử, hệ thống không ghi user hay rating vào database. UI yêu cầu user rate vài title ban đầu, rồi API tạo taste profile tạm thời từ các title rate cao và gợi ý bằng content similarity kết hợp popularity prior nhẹ.

Giải thích metrics:

> RMSE/MAE đánh giá rating prediction. Với top-N recommendation, Precision@10 khá nghiêm khắc vì cần trúng đúng held-out item trong dữ liệu sparse, nên em bổ sung NDCG@10, HitRate@10 và Coverage để đánh giá toàn diện hơn.

Giải thích candidate generation:

> Candidate generation giúp tăng P@10, nhưng coverage giảm mạnh. Vì demo production cần cân bằng giữa độ chính xác và độ phủ catalog, em giữ nó ở trạng thái experiment-only và không promote.

Giải thích hạn chế:

> Hạn chế chính là hai nguồn user MAL và ML-25M không có collaborative bridge thật sự. Vì vậy hệ thống có thể gợi ý tốt trong từng domain, còn cross-domain vẫn cần thêm onboarding hoặc embedding semantic trong tương lai.

## 6. Checklist Trước Khi Vào Phòng Bảo Vệ

- Docker Desktop đang chạy.
- `docker compose ps` hiển thị PostgreSQL service healthy/running.
- `.venv312\Scripts\python.exe scripts\safe_check.py` pass.
- FastAPI đang chạy ở `http://127.0.0.1:8000`.
- Streamlit đang chạy ở `http://localhost:8501`.
- Browser đã mở sẵn các tab API quan trọng.
- Browser đã mở sẵn Streamlit dashboard.
- Có screenshot backup cho Overview, New User Demo, Recommend, Similar, Metrics.
- Wi-Fi không bắt buộc vì demo không gọi external API.
- Không chạy ETL/train/LLM/batch translation/candidate validation trong buổi bảo vệ.
- Không mở hoặc trình chiếu `.env`.

## 7. Vietnamese UI Polish - 2026-05-31

- Streamlit demo now uses Vietnamese tabs: `Tổng quan`, `Người dùng mới`, `Gợi ý cá nhân`, `Nội dung tương tự`, `Tìm kiếm`, `Đánh giá mô hình`.
- Main result cards hide technical labels such as `domain_router`, `cold_start_content_profile`, `user_domain`, raw `TV_SHOW`, and raw numeric genre IDs.
- Technical payloads remain available only inside `Chi tiết kỹ thuật` expanders for auditability.
- New User Demo mixed mode is labeled `Kết hợp phim và anime`; it uses `ANIME` + `MOVIE` candidates and excludes `TV_SHOW`.
- Genre IDs are mapped to readable Vietnamese names, for example `16, 10759, 10765` -> `Hoạt hình, Hành động & Phiêu lưu, Khoa học viễn tưởng & Giả tưởng`.
- Search applies display-only duplicate/alias cleanup. It does not merge, delete, or update database rows.
