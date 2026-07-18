# Generated Phản Biện Assets

Tất cả ảnh được tạo bằng script `scripts/generate_phanbien_images.py`.
Script chỉ đọc source/artifact thật trong project; không tạo dashboard/pgAdmin giả.

## Diagram / Infographic Images

- `docs\phan_bien_assets\generated_images\diagrams\slide01_end_to_end_pipeline.png`
- `docs\phan_bien_assets\generated_images\diagrams\slide02_data_normalization.png`
- `docs\phan_bien_assets\generated_images\diagrams\slide03_star_schema.png`
- `docs\phan_bien_assets\generated_images\diagrams\slide04_svd_domain_models.png`
- `docs\phan_bien_assets\generated_images\diagrams\slide05_tfidf_cosine_flow.png`
- `docs\phan_bien_assets\generated_images\diagrams\slide06_hybrid_router.png`
- `docs\phan_bien_assets\generated_images\diagrams\slide07_streamlit_tabs_flow.png`
- `docs\phan_bien_assets\generated_images\diagrams\slide08_safe_db_demo_flow.png`
- `docs\phan_bien_assets\generated_images\diagrams\slide09_onboarding_realtime.png`
- `docs\phan_bien_assets\generated_images\diagrams\slide10_metrics_summary.png`

## Code Screenshot Images

- `docs\phan_bien_assets\generated_images\code_screenshots\code_slide02_mal_rating_normalization.png`
- `docs\phan_bien_assets\generated_images\code_screenshots\code_slide02_movielens_normalization.png`
- `docs\phan_bien_assets\generated_images\code_screenshots\code_slide03_schema_fact_ratings.png`
- `docs\phan_bien_assets\generated_images\code_screenshots\code_slide04_train_domain_svds.png`
- `docs\phan_bien_assets\generated_images\code_screenshots\code_slide04_domain_query.png`
- `docs\phan_bien_assets\generated_images\code_screenshots\code_slide05_content_text.png`
- `docs\phan_bien_assets\generated_images\code_screenshots\code_slide05_tfidf_cosine.png`
- `docs\phan_bien_assets\generated_images\code_screenshots\code_slide06_hybrid_score.png`
- `docs\phan_bien_assets\generated_images\code_screenshots\code_slide06_domain_router.png`
- `docs\phan_bien_assets\generated_images\code_screenshots\code_slide07_api_endpoints.png`
- `docs\phan_bien_assets\generated_images\code_screenshots\code_slide07_streamlit_tabs.png`
- `docs\phan_bien_assets\generated_images\code_screenshots\code_slide10_metrics_source.png`

## Code Screenshot Source Audit

### `docs\phan_bien_assets\generated_images\code_screenshots\code_slide02_mal_rating_normalization.png`

- Source: `etl\load_ratings.py`
- Caption: Chuẩn hóa MAL ratings: bỏ rating -1, namespace user thành mal_user_*, map anime sang title_id.
- Segment: Map anime source_id -> title_id | lines `79-93` | keywords `source_id::bigint, anime_id` | OK
- Segment: Namespace MAL user | lines `94-110` | keywords `mal_user_` | OK
- Segment: Bỏ rating -1 | lines `196-208` | keywords `rating, -1` | OK

### `docs\phan_bien_assets\generated_images\code_screenshots\code_slide02_movielens_normalization.png`

- Source: `etl\load_movielens25m_existing_movies.py`
- Caption: Chuẩn hóa MovieLens-25M: map movieId qua tmdbId, nhân đôi rating về thang 1-10, namespace user.
- Segment: Mapping movieId -> tmdbId -> title_id | lines `103-116` | keywords `=mapping = links.merge` | OK
- Segment: Namespace MovieLens user | lines `122-132` | keywords `=usernames = [f"ml25m_user_` | OK
- Segment: Nhân đôi rating về thang 1-10 | lines `282-290` | keywords `=rating_score"] = ratings["rating"` | OK

### `docs\phan_bien_assets\generated_images\code_screenshots\code_slide03_schema_fact_ratings.png`

- Source: `db\schema.sql`
- Caption: Star schema PostgreSQL: fact_ratings là bảng trung tâm biểu diễn user-item-rating.
- Segment: Star schema: dimensions + fact_ratings | lines `1-47` | keywords `fact_ratings` | OK

### `docs\phan_bien_assets\generated_images\code_screenshots\code_slide04_train_domain_svds.png`

- Source: `models\train_domain_svds.py`
- Caption: Huấn luyện SVD theo domain với rating scale 1-10 và train/test split 80/20.
- Segment: Train/test split + SVD fit | lines `111-137` | keywords `Reader, rating_scale` | OK
- Segment: Default hyperparameters | lines `212-225` | keywords `--n-factors` | OK

### `docs\phan_bien_assets\generated_images\code_screenshots\code_slide04_domain_query.png`

- Source: `models\train_domain_svds.py`
- Caption: Train riêng anime và movie để tránh trộn hai user-space rời rạc.
- Segment: Domain config | lines `36-60` | keywords `mal_user_` | OK
- Segment: Domain ratings SQL | lines `71-91` | keywords `du.username LIKE` | OK

### `docs\phan_bien_assets\generated_images\code_screenshots\code_slide05_content_text.png`

- Source: `models\content_engine.py`
- Caption: Xây dựng content_text từ tên, thể loại và mô tả; loại metadata lỗi API.
- Segment: Sentinel + genres text | lines `23-51` | keywords `FALLBACK_TEXT` | OK
- Segment: Build content_text | lines `73-91` | keywords `content_text` | OK

### `docs\phan_bien_assets\generated_images\code_screenshots\code_slide05_tfidf_cosine.png`

- Source: `models\content_engine.py`
- Caption: TF-IDF vector hóa metadata, cosine similarity tìm top-N title tương tự.
- Segment: TF-IDF vectorizer | lines `98-116` | keywords `TfidfVectorizer` | OK
- Segment: Cosine similarity | lines `117-133` | keywords `cosine_similarity` | OK

### `docs\phan_bien_assets\generated_images\code_screenshots\code_slide06_hybrid_score.png`

- Source: `models\domain_router_recommender.py`
- Caption: Hybrid scoring kết hợp SVD score và content score theo trọng số alpha.
- Segment: Hybrid score formula | lines `500-522` | keywords `score = alpha * svd_score` | OK

### `docs\phan_bien_assets\generated_images\code_screenshots\code_slide06_domain_router.png`

- Source: `models\domain_router_recommender.py`
- Caption: Domain Router chọn đúng model theo user prefix hoặc title_type.
- Segment: Title type routing | lines `46-59` | keywords `title_type_to_domain` | OK
- Segment: Username routing | lines `54-68` | keywords `username.startswith` | OK

### `docs\phan_bien_assets\generated_images\code_screenshots\code_slide07_api_endpoints.png`

- Source: `api\main.py`
- Caption: FastAPI cung cấp endpoint cho 6 tab Streamlit.
- Segment: Status endpoints | lines `44-76` | keywords `@app.get("/status` | OK
- Segment: Recommendation endpoints | lines `104-140` | keywords `@app.get("/recommend/user` | OK
- Segment: Metrics endpoint | lines `149-162` | keywords `@app.get("/metrics` | OK

### `docs\phan_bien_assets\generated_images\code_screenshots\code_slide07_streamlit_tabs.png`

- Source: `app\streamlit_app.py`
- Caption: Streamlit có 6 tab demo đúng theo luồng frontend.
- Segment: Streamlit tabs | lines `288-309` | keywords `st.tabs` | OK

### `docs\phan_bien_assets\generated_images\code_screenshots\code_slide10_metrics_source.png`

- Source: `models\evaluation_domain_router_results.json`
- Caption: Nguồn metric stable domain-router summary dùng cho slide kết quả.
- Segment: stable domain-router metrics table | lines `N/A-N/A` | keywords `rmse, mae, precision_at_10, coverage` | OK

## Manual Screenshots Still Needed

- Streamlit tab `Tổng quan` thật.
- Streamlit tab `Người dùng mới` trước/sau khi rating thật.
- Streamlit tab `Đánh giá mô hình` thật nếu cần đưa UI thật vào slide.
- pgAdmin bảng `fact_ratings` thật.
- pgAdmin Query Tool với demo `BEGIN -> INSERT -> ROLLBACK` thật.

## Corrections Applied Before Generation

- Không dùng text bị lỗi encoding trong attachment; script dùng tiếng Việt UTF-8 trực tiếp.
- Không tạo pgAdmin hoặc Streamlit giả; các ảnh đó được liệt kê là cần chụp thủ công.
- Metric slide 10 chỉ dùng stable domain-router summary từ `models/evaluation_domain_router_results.json`; không trộn NDCG@10/HitRate@10 từ experiment khác.
- Các đoạn code không liền nhau được render thành nhiều panel đọc từ file thật.