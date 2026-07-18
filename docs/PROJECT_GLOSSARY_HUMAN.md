# Project Glossary Human

| Thuật ngữ | Hiểu đơn giản là | Trong project nằm ở đâu | Khi demo nói thế nào |
|---|---|---|---|
| ETL | Quy trình lấy dữ liệu, làm sạch, nạp vào DB | `etl/`, `run_etl.py` nếu dùng pipeline tổng | "ETL biến dữ liệu thô từ API/CSV thành warehouse có cấu trúc." |
| Metadata | Thông tin mô tả title như tên, thể loại, synopsis, poster | `dim_titles`, `etl/extract_tmdb.py`, `etl/extract_jikan.py` | "Metadata giúp content-based hiểu nội dung phim/anime." |
| Rating | Điểm user chấm cho một title | `fact_ratings.rating_score` | "Rating là tín hiệu hành vi để SVD học gu người dùng." |
| Warehouse | Kho dữ liệu đã chuẩn hóa để phân tích/model | PostgreSQL, `db/schema.sql` | "Warehouse là nguồn dữ liệu tin cậy cho model và API." |
| Fact table | Bảng sự kiện trung tâm, thường rất nhiều dòng | `fact_ratings` | "Fact ratings lưu user nào đánh giá title nào." |
| Dimension table | Bảng mô tả thực thể xung quanh fact | `dim_titles`, `dim_users`, `dim_dates` | "Dimension giúp giải thích rating thuộc title, user và ngày nào." |
| SVD | Mô hình học từ ma trận user-item-rating | `models/train_svd.py`, `models/train_domain_svds.py` | "SVD dự đoán user có thể thích item nào dựa trên rating history." |
| Collaborative filtering | Gợi ý dựa trên hành vi của nhiều người dùng | SVD models trong `models/model_weights/` | "Nếu nhiều user có gu giống nhau, model tận dụng tín hiệu đó để gợi ý." |
| Content-based filtering | Gợi ý dựa trên nội dung item | `models/content_engine.py` | "Nếu người dùng thích một anime hành động, hệ thống tìm nội dung tương tự." |
| TF-IDF | Cách biến văn bản thành vector số | `TfidfVectorizer` trong `models/content_engine.py` | "TF-IDF giúp máy tính hiểu từ nào quan trọng trong synopsis/genres." |
| Cosine similarity | Cách đo hai vector giống nhau đến mức nào | `models/content_engine.py` | "Cosine càng cao thì hai title càng giống về nội dung." |
| Hybrid recommender | Kết hợp nhiều cách gợi ý | `models/hybrid_recommender.py`, `models/domain_router_recommender.py` | "Hybrid dùng cả rating history và nội dung, không phụ thuộc một tín hiệu duy nhất." |
| Domain router | Tầng chọn đúng model anime/movie | `models/domain_router_recommender.py` | "Router nhìn prefix user hoặc title_type để gọi model phù hợp." |
| Cold-start | User mới chưa có lịch sử | API onboarding, Streamlit tab `Người dùng mới` | "Cold-start được xử lý bằng vài rating tạm trong session." |
| Onboarding | Bước hỏi nhanh sở thích ban đầu | `/onboarding/candidates`, `/recommend/onboarding` | "User rate tối thiểu 5 item để hệ thống hiểu gu ban đầu." |
| API | Cửa giao tiếp backend bằng HTTP/JSON | `api/main.py` | "Streamlit không gọi model trực tiếp, mà gọi API." |
| FastAPI | Framework Python để viết API | `api/main.py` | "FastAPI phục vụ endpoint recommendation, search và metrics." |
| Streamlit | Framework Python để làm UI demo nhanh | `app/streamlit_app.py` | "Streamlit là dashboard demo cho người dùng và hội đồng." |
| Metric | Chỉ số đánh giá model | `models/evaluation_*.json`, `evaluation_runs` | "Metric cho biết model dự đoán và xếp hạng tốt đến đâu." |
| RMSE | Sai số dự đoán rating, phạt mạnh lỗi lớn | Evaluation reports | "RMSE càng thấp càng tốt, nhưng bị ảnh hưởng bởi dữ liệu thưa và rating scale." |
| MAE | Sai số trung bình dễ hiểu hơn RMSE | Evaluation reports | "MAE cho biết trung bình model lệch bao nhiêu điểm rating." |
| Precision@10 | Tỷ lệ item relevant trong top 10 | `models/evaluation_*`, `reports/ranking_metrics_report.md` | "P@10 trả lời câu hỏi 10 gợi ý có bao nhiêu cái user thật sự thích." |
| NDCG@10 | Chất lượng thứ hạng top 10 | `reports/ranking_metrics_report.md` | "NDCG cao hơn nếu item relevant nằm ở đầu danh sách." |
| HitRate@10 | Tỷ lệ user có ít nhất một hit trong top 10 | `reports/ranking_metrics_report.md` | "HitRate cho biết bao nhiêu user nhận được ít nhất một gợi ý đúng." |
| Coverage | Độ phủ catalog được gợi ý | Evaluation reports | "Coverage cao nghĩa là hệ thống không chỉ lặp lại vài title nổi tiếng." |
| Candidate generation | Bước tạo danh sách ứng viên trước khi xếp hạng | `models/evaluation_candidate_generation_full.json`, reports | "Candidate generation tăng P@10 nhưng chưa promote vì làm coverage giảm mạnh." |
| Entity resolution | Map cùng một phim giữa hai nguồn dữ liệu | `etl/audit_movielens25m_mapping.py` | "MovieLens được map vào warehouse bằng TMDB ID." |
| Alias mapping | Ghép các tên/ID khác nhau của cùng thực thể | Reports và mapping scripts | "Alias mapping giúp tránh coi cùng một movie là hai item khác nhau." |
