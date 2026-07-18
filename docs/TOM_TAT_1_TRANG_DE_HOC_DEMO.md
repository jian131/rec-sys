# Tóm Tắt 1 Trang Để Học Demo

## Project

HybridRec là hệ thống gợi ý phim và anime. Hệ thống lấy dữ liệu từ TMDB, Jikan/MAL và MovieLens, lưu vào PostgreSQL warehouse, train model gợi ý, đánh giá model, dịch mô tả sang tiếng Việt bằng LLM, rồi demo qua FastAPI + Streamlit.

## Data

- `dim_titles`: 10,004 titles.
- `fact_ratings`: 2,000,000 ratings.
- Anime/MAL: 1,000,000 ratings.
- Movie/ML-25M: 1,000,000 ratings.
- Vietnamese descriptions persisted: 775/9,802 eligible titles.
- User namespace: `mal_user_*` cho anime, `ml25m_user_*` cho movie.

## Database

Warehouse dùng star schema:

- `dim_titles`: thông tin phim/anime/TV show.
- `dim_users`: user đã namespace.
- `dim_dates`: ngày tháng.
- `fact_ratings`: bảng trung tâm chứa rating.
- `title_descriptions_vi`: mô tả tiếng Việt đã persist.
- `evaluation_runs`: kết quả đánh giá model.

## Model

- SVD: học từ rating history.
- Content-Based: dùng title + genres + synopsis, vector hóa bằng TF-IDF, so sánh bằng cosine similarity.
- Domain Router: chọn đúng model theo miền anime/movie.
- New user: dùng onboarding rating tạm thời, không ghi DB.

## API

FastAPI ở `api/main.py`:

- `/health`
- `/status`
- `/search`
- `/onboarding/candidates`
- `/recommend/onboarding`
- `/recommend/user/{user_key}`
- `/recommend/similar/{title_id}`
- `/metrics`

## UI

Streamlit ở `app/streamlit_app.py`:

- `Tổng quan`
- `Người dùng mới`
- `Gợi ý cá nhân`
- `Nội dung tương tự`
- `Tìm kiếm`
- `Đánh giá mô hình`

## Demo Flow

1. Mở `Tổng quan` để cho thấy DB/model đã sẵn sàng.
2. Mở `Người dùng mới`, rate ít nhất 5 item, bấm tạo gợi ý.
3. Mở `Gợi ý cá nhân`, thử `mal_user_6642` hoặc `ml25m_user_1`.
4. Mở `Nội dung tương tự`, chọn một title và xem danh sách tương tự.
5. Mở `Đánh giá mô hình`, giải thích RMSE, Precision@10, Coverage.

## 5 Câu Nên Thuộc

1. HybridRec là hệ thống gợi ý phim và anime, kết hợp rating history, metadata nội dung và LLM tiếng Việt.
2. Warehouse hiện có 10,004 titles và 2,000,000 ratings từ hai miền MAL/anime và ML-25M/movie.
3. AI chính gồm SVD cho collaborative filtering, TF-IDF/cosine cho content-based, và domain-router để chọn đúng mô hình.
4. New user demo là read-only: rating chỉ nằm trong session, không ghi vào DB thật.
5. Metric chưa cao vì anime và movie users là hai cộng đồng khác nhau, ma trận rating thưa, nên project báo cáo trung thực và dùng domain-router để demo ổn định.

## 5 Q&A Nhanh

**Hỏi: AI nằm ở đâu?**

Ở SVD, TF-IDF/cosine similarity, LLM translation và domain-router điều phối.

**Hỏi: Khác gì search?**

Search khớp từ khóa; HybridRec dự đoán sở thích và gợi ý item người dùng có thể chưa biết.

**Hỏi: Vì sao tách anime và movie model?**

Vì MAL users và MovieLens users không phải cùng một người, nên tách model để tránh học sai quan hệ.

**Hỏi: User mới xử lý thế nào?**

User rate vài item trong session, hệ thống dùng content similarity + popularity để gợi ý, không ghi DB.

**Hỏi: Vì sao metric chưa đạt target cao?**

Dữ liệu thưa, rating lệch, và không có cross-domain user bridge; project có justification và hướng cải thiện rõ.
