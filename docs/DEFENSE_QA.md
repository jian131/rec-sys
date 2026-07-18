# Defense Q&A - HybridRec

## Nhóm 1 - Kiến Trúc

### 1. Vì sao dùng `dim_titles` thay vì tách `dim_movie` và `dim_anime`?

Vì hệ thống cần một namespace `title_id` thống nhất cho fact ratings, TF-IDF, SVD artifacts, API và Streamlit. `title_type` trong `dim_titles` vẫn cho phép tách domain movie/anime khi cần, nhưng tránh tăng độ phức tạp schema.

### 2. Vì sao cần domain router?

MAL/anime users và ML-25M/movie users là hai cộng đồng rời nhau. Domain router giúp chọn đúng mô hình/domain thay vì ép một SVD global học hai không gian user-item không có cầu nối collaborative rõ ràng.

### 3. Vì sao dùng PostgreSQL?

PostgreSQL phù hợp với warehouse nhỏ-vừa của đồ án, hỗ trợ schema quan hệ rõ ràng, query SQL kiểm chứng được, dễ kết nối từ ETL, model scripts và FastAPI.

### 4. Vì sao có cả FastAPI và Streamlit?

FastAPI đóng vai trò backend demo có endpoint rõ ràng và dễ kiểm thử. Streamlit là UI nhanh để hội đồng thao tác search, recommend, similar titles và metrics mà không cần gọi API thủ công.

### 5. Vì sao API/UI là read-only?

Demo bảo vệ cần ổn định và tránh rủi ro làm thay đổi dữ liệu. Các tác vụ ghi DB như ETL, persistence hoặc batch translation đã tách khỏi demo path.

## Nhóm 2 - Dữ Liệu

### 6. Dữ liệu đến từ đâu?

Metadata đến từ TMDB và Jikan. Interaction data đến từ MAL/anime ratings và MovieLens ML-25M movie ratings đã map vào warehouse.

### 7. Vì sao dùng MAL và ML-25M?

TMDB/Jikan chủ yếu cung cấp metadata, không đủ user-item interactions cho collaborative filtering. MAL và ML-25M là nguồn public benchmark phù hợp để huấn luyện/evaluate recommender.

### 8. Có vấn đề gì khi MAL users và ML-25M users disjoint?

Có. Hệ thống không thể học trực tiếp rằng cùng một người vừa thích anime vừa thích movie nếu không có user bridge. Vì vậy project dùng domain router và trình bày cross-domain là hạn chế/future work.

### 9. Hệ thống có thật sự cross-domain không?

Ở mức dữ liệu collaborative, chưa có cross-domain bridge thật sự giữa MAL và ML-25M users. Ở mức ứng dụng, hệ thống hỗ trợ cả hai domain trong một warehouse/API/UI thống nhất và dùng content fallback cho similar/cold-start.

### 10. Vì sao phải namespace user như `mal_user_*` và `ml25m_user_*`?

Để tránh collision giữa user ID từ hai nguồn khác nhau. User `1` của MAL không phải user `1` của MovieLens, nên cần prefix để giữ định danh nguồn.

## Nhóm 3 - Mô Hình

### 11. SVD hoạt động thế nào?

SVD factorize ma trận user-title rating thành vector ẩn của user và item. Dự đoán rating được tính từ bias và độ tương hợp giữa hai vector này.

### 12. TF-IDF + cosine similarity hoạt động thế nào?

Hệ thống ghép title, genres và synopsis thành văn bản mô tả title. TF-IDF biến văn bản thành vector, sau đó cosine similarity đo độ giống nhau giữa các title.

### 13. Hybrid score là gì?

Hybrid score kết hợp collaborative signal từ SVD và content signal từ TF-IDF. Mục tiêu là tận dụng lịch sử rating khi có, đồng thời vẫn có fallback theo nội dung.

### 14. Cold-start xử lý thế nào?

Khi user hoặc collaborative signal yếu, hệ thống dựa nhiều hơn vào content similarity và popularity fallback. Similar-title endpoint là ví dụ rõ nhất của content-based fallback.

Trong New User Demo, user mới rate tạm thời ít nhất 5 title trong session. API không ghi DB, không tạo user mới và không retrain model; nó dùng các title rating cao để tạo content profile tạm thời rồi gợi ý bằng TF-IDF similarity kết hợp popularity prior nhẹ.

### 15. Vì sao movie P@10 thấp hơn anime?

Movie domain khó hơn vì ML-25M có catalog rộng, rating distribution khác, mapping qua TMDB lọc bớt item, và user/movie space không có lịch sử anime để hỗ trợ cross-domain.

## Nhóm 4 - Đánh Giá

### 16. Vì sao RMSE < 1.0 chưa đạt?

Target này tham vọng với rating scale 1-10, dữ liệu sparse và hai domain rời nhau. Anime SVD đạt khoảng `RMSE=1.1680`, còn movie SVD khó hơn với khoảng `RMSE=1.6002`.

### 17. Vì sao P@10 thấp?

P@10 yêu cầu top 10 recommendation phải trùng đúng held-out positive items. Trong dữ liệu sparse, một recommendation hợp lý về mặt ngữ nghĩa vẫn bị tính sai nếu không trùng exact item bị ẩn.

### 18. Vì sao dùng thêm NDCG@10 và HitRate@10?

NDCG@10 đánh giá thứ tự xếp hạng, HitRate@10 đo việc có ít nhất một item phù hợp trong top 10. Hai metric này ít brittle hơn P@10 trong sparse top-N evaluation.

### 19. Coverage có ý nghĩa gì?

Coverage cho biết hệ thống có gợi ý được nhiều title khác nhau trong catalog hay chỉ lặp lại một nhóm item phổ biến. Với demo catalog, coverage giúp chứng minh độ phủ và tính cân bằng của recommender.

### 20. Vì sao candidate generation không promote dù P@10 cao hơn?

Vì coverage giảm quá mạnh. Global P@10 tăng từ `0.0445` lên `0.0735`, nhưng coverage giảm từ `34.10%` xuống `12.22%`. Đây là tradeoff không phù hợp cho production MVP cân bằng.

## Nhóm 5 - Hạn Chế Và Phát Triển

### 21. Hạn chế lớn nhất là gì?

Hạn chế lớn nhất là thiếu user bridge thật giữa anime và movie. MAL users và ML-25M users không phải cùng người, nên hệ thống chưa học được sở thích cross-domain ở mức collaborative.

### 22. Nếu có thêm thời gian sẽ cải thiện gì?

Ưu tiên là tạo onboarding preferences để nối domain, cải thiện candidate generation giữ coverage tốt hơn, thêm reranking có diversity penalty, và mở rộng Vietnamese descriptions.

### 23. Có thể dùng transformer embeddings không?

Có. Transformer embeddings có thể cải thiện semantic similarity so với TF-IDF, nhất là khi synopsis dài và đa dạng. Tuy nhiên cần kiểm soát package, model download, runtime và reproducibility.

### 24. Có thể dùng LightFM/ALS không?

Có thể, đặc biệt khi muốn kết hợp implicit feedback hoặc scale lớn hơn. Trong project hiện tại, LightFM/ALS chưa được đưa vào stable path vì thiếu thời gian kiểm chứng đầy đủ.

### 25. Có thể triển khai production không?

Có thể triển khai MVP read-only với PostgreSQL, FastAPI và Streamlit. Để production thật, cần thêm authentication, monitoring, CI/CD, cache, rate limiting, logging chuẩn, và quy trình retraining/versioning.

### 26. Vì sao không chạy LLM trong demo?

LLM translation là enrichment offline và phụ thuộc quota/network. Demo bảo vệ cần ổn định, nên chỉ dùng các description đã persist trong DB và không gọi external API.

### 27. Vì sao vẫn giữ T012 chưa DONE?

T012 gắn với target nghiên cứu `RMSE < 1.0` cho SVD baseline. Target chưa đạt, nhưng hệ thống MVP không bị block vì domain-router và ranking evaluation đã đủ để demo recommender.

### 28. Điểm mạnh nhất của project là gì?

Project có pipeline end-to-end: warehouse, ETL artifacts, model artifacts, evaluation persistence, API, Streamlit và defense documentation. Quan trọng hơn, các hạn chế metric được báo cáo trung thực thay vì che giấu.

## UI/UX Polish - 2026-05-31

### 29. Vì sao UI không hiển thị các chuỗi kỹ thuật như `domain_router` hay `TV_SHOW`?

Vì đây là demo cho hội đồng, UI chính cần giải thích kết quả bằng ngôn ngữ người dùng. Các chuỗi kỹ thuật vẫn được giữ trong API response để audit và chỉ đặt trong expander `Chi tiết kỹ thuật`.

### 30. Vì sao chỉ xử lý trùng tên/alias ở tầng hiển thị?

Vì canonical entity resolution cần một bảng mapping rõ ràng và kiểm thử riêng. Trong đợt polish này, project chỉ gom các dòng trùng tên rõ ràng khi render UI, không merge, xóa, sửa hay chuẩn hóa dữ liệu gốc trong database.

### 31. Vì sao New User mixed loại `TV_SHOW`?

Mục tiêu demo mixed là cho người dùng mới đánh giá cả phim và anime. Vì vậy candidate mixed chỉ lấy `ANIME` và `MOVIE`; `TV_SHOW` vẫn có thể tìm trong tab Tìm kiếm nhưng không chen vào luồng onboarding chính.
