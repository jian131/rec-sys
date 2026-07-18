# SLIDE CONTENT — ĐỒ ÁN TỐT NGHIỆP

## SLIDE 1 — TRANG BÌA
- Tên đề tài (đầy đủ, chính xác): Ứng dụng trí tuệ nhân tạo xây dựng hệ thống gợi ý phim, anime theo sở thích người dùng
- Họ tên sinh viên: Phạm Năng Ân
- Mã sinh viên: 2251161935
- Lớp: 64HTTT4
- Ngành: Hệ thống thông tin
- Giảng viên hướng dẫn: ThS. Vũ Thành Vinh
- Trường: Trường Đại học Thủy Lợi — Khoa Công nghệ thông tin
- Năm: 2026

## SLIDE 2 — MỤC LỤC
4 phần chính:
- 01 - Đặt vấn đề
- 02 - Cơ sở lý thuyết
- 03 - Thiết kế & Thực nghiệm
- 04 - Kết luận

## SLIDE 3 — SECTION DIVIDER: ĐẶT VẤN ĐỀ
- Phần này trình bày bối cảnh quá tải nội dung phim/anime, lý do cần hệ thống gợi ý cá nhân hóa và mục tiêu nghiên cứu của đồ án.
- Thông điệp chính: người dùng cần một hệ thống giúp tìm nội dung phù hợp thay vì tự duyệt qua catalog rất lớn.

## SLIDE 4 — BÀI TOÁN VÀ LÝ DO CHỌN ĐỀ TÀI
- Vấn đề thực tế:
  - Số lượng phim, TV show và anime trên các nền tảng trực tuyến tăng nhanh, gây quá tải thông tin cho người dùng.
  - Người dùng khó tìm được nội dung phù hợp với sở thích cá nhân nếu chỉ dựa vào tìm kiếm từ khóa hoặc bảng xếp hạng phổ biến.
  - Nhiều hệ thống chỉ tập trung vào phim hoặc anime riêng lẻ, chưa có một nền tảng demo tiếng Việt thống nhất cho cả hai miền nội dung.
- Lý do chọn hybrid approach:
  - Collaborative Filtering khai thác lịch sử rating để học sở thích người dùng.
  - Content-Based Filtering dùng title, genres và synopsis để xử lý cold-start, similar-title và các trường hợp thiếu tín hiệu rating.
  - Hybrid Domain Router giúp tách đúng miền anime/movie vì MAL users và ML-25M users là hai cộng đồng rời nhau.

## SLIDE 5 — MỤC TIÊU VÀ PHẠM VI
- Mục tiêu nghiên cứu:
  - Xây dựng pipeline thu thập, làm sạch, chuẩn hóa và lưu trữ dữ liệu phim/anime trong PostgreSQL warehouse.
  - Huấn luyện mô hình gợi ý kết hợp SVD và TF-IDF để sinh danh sách recommendation.
  - Đánh giá hệ thống bằng RMSE, MAE, Precision@10, NDCG@10, HitRate@10 và Coverage.
  - Tích hợp LLM để sinh mô tả tiếng Việt và xây dựng demo qua FastAPI + Streamlit.
- Phạm vi:
  - Dữ liệu metadata từ TMDB API và Jikan/MAL API.
  - Dữ liệu interaction từ MAL ratings và MovieLens-25M ratings.
  - Demo read-only với API, UI, model artifacts và kết quả evaluation đã persist.
- Những gì KHÔNG thuộc phạm vi:
  - Không xây dựng production system có authentication, payment, monitoring đầy đủ.
  - Không gọi ETL, retrain model hoặc external LLM API trong buổi demo bảo vệ.

## SLIDE 6 — SECTION DIVIDER: CƠ SỞ LÝ THUYẾT
- Phần này trình bày các nền tảng thuật toán được dùng trong hệ thống: Collaborative Filtering, SVD, TF-IDF, Cosine Similarity và Hybrid Recommendation.
- Thông điệp chính: hệ thống kết hợp tín hiệu hành vi người dùng và tín hiệu nội dung để gợi ý ổn định hơn.

## SLIDE 7 — COLLABORATIVE FILTERING VÀ SVD
- CF là gì: Collaborative Filtering là phương pháp gợi ý dựa trên lịch sử tương tác/rating của nhiều người dùng để suy ra sở thích của một người dùng cụ thể.
- SVD trong recommender system:
  - Ma trận user-title rating được biểu diễn thành các vector ẩn của user và item.
  - Mô hình học bias của user, bias của item và mức độ tương hợp giữa vector user với vector item.
  - Trong project, SVD được huấn luyện bằng thư viện Surprise trên rating scale 1-10.
- Công thức dự đoán rating: r̂_ui = μ + b_u + b_i + q_iᵀp_u
- Hyperparameters production: n_factors=80, n_epochs=80, lr_all=0.004, reg_all=0.10
- Tại sao 2 SVD riêng biệt:
  - `mal_user_*` và `ml25m_user_*` là hai user-space rời nhau, không đại diện cho cùng một người dùng.
  - Anime/MAL và Movie/ML-25M có phân phối rating và catalog khác nhau, nên train riêng giúp tránh ép một model global học sai quan hệ collaborative.

## SLIDE 8 — CONTENT-BASED FILTERING VÀ TF-IDF
- TF-IDF là gì: TF-IDF biến văn bản thành vector số bằng cách tăng trọng số cho từ đặc trưng và giảm trọng số cho từ xuất hiện quá phổ biến.
- Công thức IDF: idf(t) = log((1 + N) / (1 + df(t))) + 1
- content_text = primary_title + genres_text + synopsis
- Cấu hình: stop_words=english, ngram_range=(1,2), min_df=2, max_features=50000
- Cosine similarity: đo độ giống nhau giữa hai vector nội dung; giá trị càng cao thì hai title càng gần nhau về mặt nội dung.
- Lọc sentinel metadata: loại các dòng có text `Not available due to source API error` khỏi corpus TF-IDF để lỗi API không trở thành đặc trưng nội dung.

## SLIDE 9 — HYBRID DOMAIN ROUTER
- Sơ đồ routing logic:
  ```text
  mal_user_*       → SVD Anime + TF-IDF content score
  ml25m_user_*     → SVD Movie + TF-IDF content score
  seed_title_id    → suy luận domain theo title_type
  cold-start       → TF-IDF only + popularity prior
  domain mismatch  → fallback TF-IDF/popularity
  ```
- Công thức: score = 0.7 × svd_score + 0.3 × content_score
- Lý do alpha=0.7:
  - Alpha sweep cho thấy alpha=0.7 đạt P@10 cao nhất trên cả ba cohort.
  - Anime/MAL: P@10 tăng từ 0.0374 ở Content-Based Only lên 0.0673 ở alpha=0.7.
  - Movie/ML-25M: P@10 tăng từ 0.0089 lên 0.0174.
  - Global/Router: P@10 tăng từ 0.0244 lên 0.0445.
  - Dù Coverage giảm khi alpha tăng, alpha=0.7 được chọn vì cân bằng tốt nhất cho stable router trong demo.

## SLIDE 10 — SECTION DIVIDER: THIẾT KẾ & THỰC NGHIỆM
- Phần này trình bày kiến trúc hệ thống, star schema, pipeline dữ liệu, cấu hình huấn luyện và kết quả đánh giá thực nghiệm.
- Thông điệp chính: đồ án không chỉ có thuật toán, mà có pipeline end-to-end từ dữ liệu đến demo web.

## SLIDE 11 — KIẾN TRÚC HỆ THỐNG
Sơ đồ text end-to-end:
```text
[TMDB API + Jikan/MAL API + MAL ratings + MovieLens-25M]
        → [Python ETL]
        → [PostgreSQL Warehouse]
        → [SVD Anime / SVD Movie / TF-IDF Content Engine]
        → [Hybrid Domain Router]
        → [FastAPI]
        → [Streamlit Dashboard]
```
- 6 Docker services: postgres, pgadmin, n8n, api, streamlit, scheduler
- FastAPI chạy ở port 8000, Streamlit ở port 8501, pgAdmin ở port 5050, n8n ở port 5678.
- APScheduler: daily pipeline 02:00 Asia/Bangkok.
- Demo path ổn định:
  ```text
  PostgreSQL warehouse → models/domain_router_recommender.py → api/main.py → app/streamlit_app.py
  ```
- Demo không phụ thuộc external API runtime; ETL, LLM translation và training là workflow offline/background.

## SLIDE 12 — CƠ SỞ DỮ LIỆU STAR SCHEMA
Sơ đồ text:
```text
                 dim_titles
                     ↑
dim_users ← fact_ratings → dim_dates
```
- Mô tả fact_ratings:
  - Bảng trung tâm lưu tương tác user-title.
  - Các cột chính: rating_id, user_id, title_id, date_id, rating_score, rated_at.
  - Foreign key trỏ tới dim_users, dim_titles và dim_dates.
- Các bảng dimension:
  - `dim_titles`: metadata thống nhất cho MOVIE, TV_SHOW và ANIME.
  - `dim_users`: user đã namespace theo nguồn, ví dụ `mal_user_*`, `ml25m_user_*`.
  - `dim_dates`: ngày tháng phục vụ phân tích theo thời gian.
- Bảng/view bổ trợ:
  - `title_descriptions_vi`: mô tả tiếng Việt đã persist.
  - `evaluation_runs`: kết quả đánh giá model đã persist.
  - `dim_titles_with_description_vi`: view dùng cho API/UI.
- Lý do dim_titles thống nhất thay vì tách bảng:
  - Giữ một `title_id` duy nhất xuyên suốt warehouse, rating, TF-IDF, SVD, API và Streamlit.
  - `title_type` vẫn cho phép tách domain khi train/evaluate.
- Ghi chú chụp screenshot: pgAdmin → Databases → anime_db → Schemas → public → Tables → fact_ratings → View/Edit Data → First 100 Rows.

## SLIDE 13 — DATASET VÀ TIỀN XỬ LÝ
Bảng 4 nguồn dữ liệu:

| Nguồn | Loại | Số lượng |
|---|---|---:|
| TMDB API | Metadata movie/TV | trong 10.004 titles |
| Jikan/MAL API | Metadata anime | trong 10.004 titles |
| MAL ratings | Rating anime | 1.000.000 |
| MovieLens-25M | Rating movie | 1.000.000 |

- Quy mô warehouse hiện tại:
  - `dim_titles`: 10.004 titles.
  - `fact_ratings`: 2.000.000 ratings.
  - Anime/MAL: 1.000.000 ratings, 28.613 users, 2.503 rated titles.
  - Movie/ML-25M: 1.000.000 ratings, 26.855 users, 2.369 rated titles.
  - `title_descriptions_vi`: 775 / 9.802 title đủ điều kiện.
  - `evaluation_runs`: 6 lần đánh giá đã persist.
- 3 bước tiền xử lý quan trọng:
  - Scale ×2 MovieLens (0.5-5.0 → 1-10): MovieLens dùng thang 0.5-5.0, còn MAL dùng 1-10, nên rating MovieLens được nhân 2 để đồng bộ thang điểm.
  - Namespace user (mal_user_* vs ml25m_user_*): tránh collision vì user 1 của MAL không phải user 1 của MovieLens.
  - Lọc sentinel metadata: loại `Not available due to source API error` khỏi TF-IDF corpus để lỗi API không làm sai similarity.
- Mapping MovieLens:
  ```text
  ratings.movieId → links.tmdbId → dim_titles.source_id → title_id
  ```
- Chỉ các MovieLens ratings map được sang title đã có trong warehouse mới được load.

## SLIDE 14 — CẤU HÌNH THỰC NGHIỆM
- Chia train/test:
  - Dữ liệu rating chia 80/20 với random_state=42.
  - Tổng 2.000.000 ratings → 1.600.000 train và 400.000 test.
  - Anime/MAL: 800.000 train, 200.000 test.
  - Movie/ML-25M: 800.000 train, 200.000 test.
- Grid search best config: n_factors=150, n_epochs=30, reg_all=0.05 → RMSE 1.1749 trên MAL/anime tuning.
- Production config: n_factors=80, n_epochs=80, lr_all=0.004, reg_all=0.10.
- Lý do chọn production ≠ best grid:
  - Best grid được tìm trên giai đoạn MAL/anime trước khi stable domain-router hoàn chỉnh.
  - Production config dùng cho hai domain SVD riêng, ưu tiên ổn định, regularization mạnh hơn và kết quả lặp lại trong pipeline evaluation.
  - Cấu hình production đã được persist thành `svd_anime.pkl` và `svd_movie.pkl`.
- Alpha sweep kết quả: alpha=0.7 thắng mọi cohort theo Precision@10.
- Relevance threshold: rating ≥ 8.0 được xem là relevant trong top-N evaluation.

## SLIDE 15 — KẾT QUẢ ĐÁNH GIÁ
Bảng RMSE/MAE:

| Cohort | RMSE | MAE |
|---|---:|---:|
| Anime/MAL | 1.1680 | 0.8779 |
| Movie/ML-25M | 1.6002 | 1.1999 |
| Global/Router | 1.4009 | 1.0389 |

Bảng Ranking Metrics (alpha=0.7):

| Cohort | P@10 | NDCG@10 | HitRate@10 | Coverage |
|---|---:|---:|---:|---:|
| Anime/MAL | 0.0673 | 0.1513 | 0.4730 | 35.29% |
| Movie/ML-25M | 0.0174 | 0.0447 | 0.1780 | 58.33% |
| Global/Router | 0.0445 | 0.1094 | 0.3501 | 34.10% |

Diễn giải ngắn:
- Anime/MAL tốt hơn Movie/ML-25M vì dữ liệu anime có tín hiệu rating phù hợp hơn với domain model, còn movie phải qua mapping MovieLens → TMDB và catalog rộng hơn.
- P@10 thấp vì đây là exact-match metric rất nghiêm khắc trên dữ liệu sparse; item hợp lý về nội dung vẫn bị tính sai nếu không trùng held-out positive.
- HitRate@10 bổ sung góc nhìn thực dụng hơn: 47.30% anime users và 35.01% global users có ít nhất một item relevant trong top 10.
- Coverage cho thấy hệ thống không chỉ lặp lại một nhóm item nhỏ; Movie/ML-25M có Coverage cao hơn nhưng ranking khó hơn.

## SLIDE 16 — DEMO HỆ THỐNG
Mô tả 3 tab quan trọng nhất cần chụp:
1. Tab Gợi ý cá nhân (mal_user_6642) — kết quả gợi ý SVD:
   - Nhập `mal_user_6642`, top_n=10.
   - Giải thích: user có lịch sử rating nên hệ thống dùng domain router và SVD Anime kết hợp content score.
2. Tab Người dùng mới — cold-start onboarding TF-IDF:
   - Chọn `Kết hợp phim và anime`, tạo danh sách title, rate ít nhất 5 title.
   - Giải thích: rating chỉ nằm trong session, không ghi DB, hệ thống dùng content profile tạm thời + popularity prior.
3. Tab Đánh giá mô hình — bảng metric đã persist:
   - Chụp bảng RMSE, MAE, P@10, NDCG@10, HitRate@10, Coverage.
   - Giải thích: metric được đọc từ evaluation artifacts/evaluation_runs, không tính lại trong demo.
- Ghi chú: chụp khi Docker đang chạy tại http://127.0.0.1:8501.
- Các tab còn lại nên chuẩn bị sẵn:
  - Tổng quan: row counts, model status, pipeline status.
  - Nội dung tương tự: nhập `title_id=1`, top_n=10.
  - Tìm kiếm: thử `naruto` hoặc `frieren`.

## SLIDE 17 — SECTION DIVIDER: KẾT LUẬN
- Phần này tổng kết kết quả đạt được, hạn chế còn tồn tại và hướng phát triển sau đồ án.
- Thông điệp chính: project đã hoàn thành một hệ thống end-to-end chạy được, đồng thời báo cáo trung thực các hạn chế metric.

## SLIDE 18 — KẾT LUẬN VÀ HƯỚNG PHÁT TRIỂN
Kết quả đạt được:
- Xây dựng được PostgreSQL warehouse theo star schema với `dim_titles`, `dim_users`, `dim_dates`, `fact_ratings`.
- Nạp được 10.004 titles và 2.000.000 ratings thực tế từ MAL/anime và MovieLens-25M/movie.
- Huấn luyện được hai domain SVD riêng, TF-IDF content engine và Hybrid Domain Router stable.
- Xây dựng được FastAPI backend, Streamlit frontend, Docker Compose stack và scheduler daily pipeline.
- Persist được 775 mô tả tiếng Việt và 6 evaluation runs để phục vụ demo/báo cáo.

Hạn chế:
- RMSE chưa đạt < 1.0:
  - Anime/MAL RMSE = 1.1680, Movie/ML-25M RMSE = 1.6002, Global/Router RMSE = 1.4009.
  - Nguyên nhân: dữ liệu rating thưa, thang điểm 1-10 biến thiên lớn, hai user-space rời nhau và movie mapping phức tạp.
- 775/9802 mô tả tiếng Việt:
  - LLM translation mới persist một phần do quota API và thời gian xử lý batch.
- Candidate generation chưa promote:
  - Anime P@10 tăng từ 0.0673 lên 0.1193 nhưng Coverage giảm từ 35.29% xuống 12.23%.
  - Movie P@10 tăng từ 0.0174 lên 0.0278 nhưng Coverage giảm từ 58.33% xuống 21.23%.
  - Global Coverage giảm từ 34.10% xuống 12.22%, nên chưa phù hợp production MVP.

Hướng phát triển:
- LightFM hoặc semantic embeddings:
  - Kết hợp tín hiệu collaborative và đặc trưng nội dung tốt hơn, đặc biệt cho sparse/cold-start.
- Mở rộng bản dịch tiếng Việt:
  - Tiếp tục batch translation, checkpoint/resume và persist để tăng coverage mô tả.
- Candidate generation với diversity reranking:
  - Tối ưu Precision@10 nhưng thêm ràng buộc diversity/coverage để không thu hẹp catalog quá mạnh.
- Cross-domain recommendation:
  - Khi có dữ liệu người dùng chung giữa anime và movie, có thể học cầu nối sở thích thật sự giữa hai miền.

## SLIDE 19 — CẢM ƠN
"Xin cảm ơn các thầy cô trong hội đồng đã lắng nghe"

- Phần trả lời câu hỏi nên chuẩn bị các ý chính:
  - Vì sao dùng `dim_titles` thống nhất thay vì tách `dim_movie`/`dim_anime`.
  - Vì sao cần domain router.
  - Vì sao RMSE/P@10 chưa đạt target ban đầu nhưng vẫn có justification.
  - Vì sao candidate generation chưa promote dù P@10 cao hơn.
  - Vì sao demo read-only và không gọi external API trong buổi bảo vệ.
