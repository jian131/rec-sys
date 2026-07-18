# Demo Talk Track For GVHD

## Mở đầu

Em xin trình bày demo HybridRec, hệ thống gợi ý phim và anime theo sở thích người dùng. Mục tiêu của project là xây dựng một pipeline tương đối đầy đủ từ dữ liệu thô, warehouse, mô hình AI, đánh giá mô hình, LLM dịch mô tả tiếng Việt, đến API và giao diện demo.

Điểm chính của hệ thống là không chỉ tìm kiếm theo tên phim. Hệ thống có thể gợi ý dựa trên lịch sử rating, nội dung phim/anime, và xử lý cả người dùng mới chưa có lịch sử.

## 1. Giới thiệu dữ liệu

Project dùng nhiều nguồn dữ liệu:

- TMDB để lấy metadata phim và TV show.
- Jikan/MyAnimeList để lấy metadata anime.
- MAL ratings để lấy hành vi rating anime.
- MovieLens ML-25M để lấy hành vi rating movie.

Hiện warehouse có 10,004 titles và 2,000,000 ratings. Trong đó có 1,000,000 ratings từ MAL/anime và 1,000,000 ratings từ ML-25M/movie.

Cần nói rõ: movie và anime được đưa vào cùng một bảng `dim_titles`, phân biệt bằng `title_type`. Cách này giúp API và UI xử lý unified catalog dễ hơn.

## 2. Warehouse

Mở tab `Tổng quan`.

Ở đây em cho thấy trạng thái dữ liệu và mô hình. Database dùng PostgreSQL theo star schema:

- `fact_ratings` là bảng trung tâm lưu rating.
- `dim_titles` lưu thông tin title.
- `dim_users` lưu user đã namespace.
- `dim_dates` lưu thời gian.

Sau đó project có thêm các bảng phục vụ AI layer:

- `title_descriptions_vi` lưu mô tả tiếng Việt đã dịch.
- `evaluation_runs` lưu kết quả đánh giá mô hình.

Điểm cần nhấn mạnh: user được namespace theo nguồn. Ví dụ `mal_user_*` là user anime, `ml25m_user_*` là user movie. Việc này tránh trộn nhầm hai cộng đồng người dùng khác nhau.

## 3. Recommender

Hệ thống có ba lớp gợi ý.

Thứ nhất là SVD, tức collaborative filtering. Model học từ lịch sử rating để dự đoán user có thể thích title nào.

Thứ hai là content-based. Hệ thống lấy title, genres và synopsis, dùng TF-IDF để biến thành vector, rồi dùng cosine similarity để tìm nội dung tương tự.

Thứ ba là domain-router. Vì anime user và movie user đến từ hai nguồn khác nhau, hệ thống không ép một model global duy nhất. Domain-router sẽ nhìn user hoặc title để chọn đúng model anime hoặc movie. Nếu là user mới thì hệ thống fallback sang content-based.

## 4. Demo Người Dùng Mới

Chuyển sang tab `Người dùng mới`.

Ở tab này, em demo tình huống cold-start. Người dùng mới chưa có lịch sử trong DB nên không thể dùng SVD trực tiếp.

Rate 5 item.

Sau khi rate đủ tối thiểu 5 item, bấm tạo gợi ý.

Luồng xử lý là:

1. UI lấy onboarding candidates từ API.
2. Người dùng rate trong session.
3. API nhận rating tạm thời.
4. Hệ thống dùng content similarity và popularity prior để tạo danh sách gợi ý.
5. Không ghi `dim_users` và không ghi `fact_ratings`.

Câu nên nói: phần này được thiết kế read-only để demo an toàn, không làm bẩn dữ liệu warehouse.

## 5. Demo Người Dùng Cũ

Chuyển sang `Gợi ý cá nhân`.

Em có thể nhập `mal_user_6642` để demo anime user hoặc `ml25m_user_1` để demo movie user.

Khi bấm gợi ý:

- API gọi domain-router.
- Domain-router xác định user thuộc anime hay movie.
- Hệ thống dùng đúng SVD model theo domain.
- Kết quả trả về danh sách top-N title chưa xem hoặc phù hợp nhất.

Nếu thầy hỏi tại sao không dùng một model chung, trả lời: vì MAL và MovieLens không có cùng user thật, nên một model chung dễ học sai. Tách domain là quyết định thực tế và an toàn hơn.

## 6. Demo Nội Dung Tương Tự

Chuyển sang `Nội dung tương tự`.

Ở đây em chọn một title hoặc nhập `title_id`. Hệ thống dùng TF-IDF + cosine similarity để tìm các title có nội dung giống nhau.

Luồng này không phụ thuộc vào user. Nó phù hợp khi người dùng nói: "Tôi thích phim/anime này, hãy tìm cái giống nó".

## 7. Demo Tìm Kiếm

Chuyển sang `Tìm kiếm`.

Tab này dùng endpoint `/search`. Đây là chức năng hỗ trợ để tìm title nhanh, không phải lõi AI chính.

Điểm phân biệt: search tìm theo keyword, còn recommender gợi ý theo sở thích và nội dung.

## 8. Demo Đánh Giá Mô Hình

Mở `Đánh giá mô hình`.

Ở đây em giải thích các metric:

- RMSE và MAE đo sai số dự đoán rating.
- Precision@10 đo trong 10 gợi ý có bao nhiêu item relevant.
- NDCG@10 đo chất lượng thứ hạng.
- HitRate@10 đo tỷ lệ user có ít nhất một hit trong top 10.
- Coverage đo độ phủ catalog.

Số liệu cần nhớ:

- Global/router RMSE 1.4009, MAE 1.0389.
- Global/router ranking sample P@10 0.0507.
- Global/router NDCG@10 0.1094.
- Global/router HitRate@10 0.3501.
- Global/router Coverage 23.61%.

Nếu bị hỏi vì sao metric chưa cao, trả lời rằng dữ liệu thực tế thưa, rating bị lệch, và anime/movie không có user bridge. Project đã tách cohort và báo cáo trung thực thay vì chỉ chọn số đẹp.

## 9. LLM Layer

Project có LLM fallback router ở `models/generate_descriptions.py`.

Luồng provider là Groq, Gemini, rồi OpenRouter. Batch translation nằm ở `models/batch_translate_descriptions.py`, có checkpoint/resume và log provider/model/timestamp/retry.

Hiện đã persist 775 mô tả tiếng Việt vào `title_descriptions_vi`. Phần này chứng minh kiến trúc LLM đã chạy được, dù chưa dịch hết toàn bộ 9,802 eligible titles do quota và thời gian.

## 10. Hạn chế và kế hoạch tiếp theo

Hạn chế hiện tại:

- Metric chưa đạt hết target ban đầu.
- Cross-domain collaborative bridge chưa có vì không có cùng user giữa MAL và MovieLens.
- LLM translation chưa phủ hết catalog.
- App hiện là MVP demo, chưa phải production full.

Kế hoạch tiếp theo:

- Hoàn tất dịch toàn bộ synopsis tiếng Việt.
- Thêm semantic embedding để nâng chất lượng content-based.
- Cải thiện reranking để cân bằng Precision@10 và Coverage.
- Nếu có dữ liệu user thật, xây cross-domain bridge mạnh hơn.

## Kết câu

Tóm lại, project đã có một hệ thống end-to-end: ETL, warehouse, model, evaluation, LLM, API và UI. Kết quả metric còn có hạn chế nhưng đã được đo minh bạch, có giải thích dữ liệu và có hướng cải thiện rõ ràng.
