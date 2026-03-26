# Đặc Tả Tính Năng: Hệ Thống Gợi Ý Hybrid HybridRec — Tổng Thể

**Nhánh tính năng**: `001-hybridrec-tong-the-spec`
**Ngày tạo**: 2026-03-26
**Trạng thái**: Bản nháp
**Đầu vào**: "Hãy lập bản đặc tả tổng thể cho hệ thống HybridRec. Nội dung tập trung vào: Kết quả khảo sát API, Phân tích yêu cầu, Giải pháp thuật toán, Kết quả dự kiến."

---

## Kịch Bản Người Dùng & Kiểm Thử _(bắt buộc)_

### User Story 1 — Thu Thập & Nạp Dữ Liệu Tự Động (Ưu Tiên: P1)

Một quản trị viên hệ thống kích hoạt pipeline ETL. Pipeline tự động gọi TMDB API để thu thập thông tin phim và Jikan API để thu thập thông tin anime, sau đó biến đổi dữ liệu thô thành lược đồ hình sao và nạp vào kho dữ liệu. Sau khi hoàn tất, kho dữ liệu chứa ít nhất 10.000 sản phẩm phân biệt và 1.000.000 lượt đánh giá. Mỗi sản phẩm mới được bổ sung mô tả tiếng Việt do LLM sinh ra.

**Lý do ưu tiên P1**: Không có dữ liệu thì không có gợi ý. Đây là nền tảng bắt buộc cho mọi tính năng khác.

**Kiểm thử độc lập**: Có thể kiểm thử đầy đủ bằng cách chạy pipeline ETL và kiểm đếm số bản ghi trong các bảng `dim_movie`, `dim_anime`, `fact_ratings`. Khi US1 hoàn thành, kho dữ liệu đã đủ dữ liệu để huấn luyện mô hình.

**Kịch bản chấp nhận**:

1. **Cho trước** pipeline ETL chưa từng chạy và kho dữ liệu trống, **Khi** quản trị viên kích hoạt lần chạy ETL đầu tiên, **Thì** hệ thống gọi TMDB API và Jikan API, biến đổi dữ liệu với Pandas vector hóa, nạp vào các bảng fact/dimension, và ghi log hoàn thành với tổng số bản ghi đã nạp.
2. **Cho trước** kho dữ liệu đã có dữ liệu từ lần chạy trước, **Khi** ETL chạy lần thứ hai trên cùng dữ liệu nguồn, **Thì** không có bản ghi trùng lặp nào được tạo ra và số lượng bản ghi không thay đổi (idempotency).
3. **Cho trước** một API endpoint trả về lỗi trong quá trình thu thập, **Khi** lỗi xảy ra, **Thì** hệ thống ghi log lỗi, tiếp tục thu thập các endpoint còn lại, và kho dữ liệu giữ nguyên trạng thái hợp lệ trước đó.
4. **Cho trước** một item mới được nạp vào `dim_movie` hoặc `dim_anime`, **Khi** bước sinh mô tả LLM chạy, **Thì** trường `description_vi` được điền với văn bản tiếng Việt tự nhiên dài ít nhất 50 ký tự.

---

### User Story 2 — Gợi Ý Sản Phẩm Cho Người Dùng (Ưu Tiên: P2)

Một người dùng cuối truy cập dashboard, nhập ID người dùng hoặc tên sản phẩm, và nhận danh sách gợi ý được cá nhân hóa. Hệ thống kết hợp điểm từ mô hình SVD (lọc cộng tác) và TF-IDF/Cosine (lọc nội dung) để tạo ra danh sách top-10 sản phẩm phù hợp nhất, kèm mô tả tiếng Việt và điểm tin cậy.

**Lý do ưu tiên P2**: Đây là tính năng cốt lõi mang lại giá trị trực tiếp cho người dùng, nhưng phụ thuộc vào US1 (dữ liệu) và US3 (mô hình đã huấn luyện).

**Kiểm thử độc lập**: Có thể kiểm thử bằng cách truy vấn gợi ý qua dashboard với dữ liệu mẫu. Kết quả gợi ý phải được trả về trong vòng 3 giây cho mọi truy vấn.

**Kịch bản chấp nhận**:

1. **Cho trước** người dùng có lịch sử đánh giá ít nhất 5 sản phẩm, **Khi** người dùng yêu cầu gợi ý, **Thì** hệ thống trả về danh sách 10 sản phẩm chưa được xem, kết hợp từ cả hai mô hình SVD và TF-IDF, với mô tả tiếng Việt cho từng sản phẩm.
2. **Cho trước** người dùng mới không có lịch sử đánh giá (cold-start), **Khi** người dùng yêu cầu gợi ý, **Thì** hệ thống dùng chỉ mô hình TF-IDF/Cosine dựa trên thể loại ưa thích đã khai báo, trả về ít nhất 5 gợi ý hợp lệ.
3. **Cho trước** người dùng nhập tên một sản phẩm cụ thể, **Khi** yêu cầu gợi ý "sản phẩm tương tự", **Thì** hệ thống trả về 10 sản phẩm có độ tương đồng Cosine cao nhất về nội dung.
4. **Cho trước** truy vấn gợi ý hợp lệ, **Khi** hệ thống xử lý, **Thì** thời gian phản hồi từ lúc gửi đến lúc nhận kết quả không vượt quá 3 giây trong 95% trường hợp.

---

### User Story 3 — Huấn Luyện & Đánh Giá Mô Hình (Ưu Tiên: P3)

Một kỹ sư dữ liệu kích hoạt tác vụ huấn luyện mô hình từ dashboard. Hệ thống chia tập dữ liệu theo tỷ lệ 80/20, huấn luyện mô hình SVD và mô hình TF-IDF, tính toán RMSE, MAE, Precision@K và Coverage trên tập kiểm tra, rồi lưu kết quả vào `evaluation_runs`. Kết quả được hiển thị trên dashboard.

**Lý do ưu tiên P3**: Quan trọng để đảm bảo chất lượng mô hình theo thời gian, nhưng không bắt buộc cho lần gợi ý đầu tiên.

**Kiểm thử độc lập**: Có thể kiểm thử bằng cách kích hoạt huấn luyện và xác minh bảng `evaluation_runs` có bản ghi mới với đủ 4 chỉ số.

**Kịch bản chấp nhận**:

1. **Cho trước** kho dữ liệu đủ ngưỡng (10.000 sản phẩm, 1.000.000 đánh giá) và random seed đã cố định, **Khi** tác vụ huấn luyện chạy, **Thì** 80% dữ liệu dùng để huấn luyện và 20% để kiểm tra, kết quả giống nhau khi chạy lại với seed đó.
2. **Cho trước** mô hình đã huấn luyện xong, **Khi** đánh giá trên tập kiểm tra, **Thì** RMSE, MAE, Precision@5, Precision@10, và Coverage đều được tính và lưu trong `evaluation_runs` cùng timestamp và phiên bản mô hình.
3. **Cho trước** kết quả đánh giá mới, **Khi** kỹ sư xem dashboard, **Thì** biểu đồ so sánh với các lần chạy trước được hiển thị, cho phép phân tích xu hướng chất lượng mô hình.
4. **Cho trước** kho dữ liệu chưa đủ ngưỡng tối thiểu, **Khi** tác vụ huấn luyện được yêu cầu, **Thì** hệ thống từ chối với thông báo lỗi rõ ràng nêu số lượng còn thiếu.

---

### User Story 4 — Giám Sát Trạng Thái Hệ Thống Qua Dashboard (Ưu Tiên: P4)

Một quản trị viên theo dõi sức khỏe toàn bộ hệ thống thông qua dashboard Streamlit (`app/ui.py`). Dashboard hiển thị trạng thái pipeline ETL (lần chạy cuối, số lượng bản ghi, lỗi nếu có), trạng thái mô hình (phiên bản hiện tại, các chỉ số đánh giá), và cho phép kích hoạt lại các tác vụ khi cần thông qua FastAPI backend (`api/main.py`).

**Lý do ưu tiên P4**: Tính năng vận hành quan trọng nhưng hệ thống vẫn hoạt động khi chưa có dashboard.

**Kiểm thử độc lập**: Có thể kiểm thử bằng cách mở dashboard và xác minh tất cả widget hiển thị dữ liệu đúng từ bảng `evaluation_runs` và log ETL.

**Kịch bản chấp nhận**:

1. **Cho trước** một lần chạy ETL vừa hoàn tất, **Khi** quản trị viên mở dashboard, **Thì** trạng thái ETL hiển thị thời gian chạy cuối, số lượng bản ghi đã nạp theo từng nguồn (TMDB/Jikan), và trạng thái thành công/thất bại.
2. **Cho trước** bảng `evaluation_runs` có nhiều bản ghi, **Khi** quản trị viên xem phần đánh giá mô hình, **Thì** các chỉ số RMSE, MAE, Precision@K, Coverage của phiên bản mới nhất được hiển thị nổi bật cùng biểu đồ lịch sử.
3. **Cho trước** quản trị viên muốn tái huấn luyện mô hình, **Khi** nhấn nút "Huấn luyện lại", **Thì** tác vụ được kích hoạt và trạng thái cập nhật theo thời gian thực trên dashboard.

---

### Các Trường Hợp Biên

- Điều gì xảy ra khi TMDB API hoặc Jikan API trả về lỗi HTTP 429 (rate limit)?
- Hệ thống xử lý thế nào nếu LLM sinh ra mô tả dưới 50 ký tự sau 3 lần thử lại?
- Điều gì xảy ra khi một sản phẩm không có thể loại nào — có được nạp vào warehouse không?
- Hệ thống xử lý thế nào khi ma trận đánh giá quá thưa (sparsity > 99%) cho SVD?
- Điều gì xảy ra khi người dùng yêu cầu gợi ý nhưng tất cả sản phẩm đều đã xem?
- Hệ thống xử lý thế nào nếu kho dữ liệu bị tắt trong lúc ETL đang chạy?

---

## Yêu Cầu _(bắt buộc)_

### Yêu Cầu Chức Năng

#### ETL & Thu Thập Dữ Liệu

- **FR-001**: Hệ thống PHẢI thu thập tự động dữ liệu phim từ TMDB API sử dụng các endpoint sau:
  - `GET /discover/movie` — khám phá phim theo bộ lọc (thể loại, năm, điểm)
  - `GET /movie/{movie_id}` — chi tiết phim (tiêu đề, mô tả, thể loại, ngày phát hành, điểm TMDb)
  - `GET /movie/{movie_id}/credits` — diễn viên và đạo diễn
  - `GET /genre/movie/list` — danh sách thể loại phim
- **FR-002**: Hệ thống PHẢI thu thập tự động dữ liệu anime từ Jikan API (MyAnimeList) sử dụng:
  - `GET /v4/anime` — danh sách anime với phân trang
  - `GET /v4/anime/{id}` — chi tiết anime (tiêu đề, synopsis, thể loại, studio, điểm MAL)
  - `GET /v4/anime/{id}/reviews` — đánh giá người dùng
  - `GET /v4/genres/anime` — danh sách thể loại anime
- **FR-003**: Pipeline ETL PHẢI xử lý phân trang tự động để đạt đủ ngưỡng tối thiểu 10.000 sản phẩm và 1.000.000 đánh giá; ngưỡng này PHẢI được kiểm tra trước khi huấn luyện.
- **FR-004**: Hệ thống PHẢI triển khai giới hạn tốc độ gọi API (rate limiting) để tuân thủ chính sách của TMDB (40 yêu cầu/10 giây) và Jikan (3 yêu cầu/giây).
- **FR-005**: Pipeline ETL PHẢI có tính idempotent — chạy lại trên cùng dữ liệu nguồn KHÔNG ĐƯỢC tạo bản ghi trùng lặp (dùng upsert dựa trên khóa tự nhiên).
- **FR-006**: Trong trường hợp ETL thất bại, hệ thống PHẢI để kho dữ liệu ở trạng thái hợp lệ trước đó thông qua chiến lược rollback hoặc bảng staging trung gian.

#### Tiền Xử Lý & Kho Dữ Liệu

- **FR-007**: Toàn bộ code biến đổi dữ liệu PHẢI dùng Pandas vector hóa; vòng lặp theo từng hàng bị cấm.
- **FR-008**: Hệ thống PHẢI lọc ra các sản phẩm không có thể loại trước khi nạp vào kho dữ liệu.
- **FR-009**: Cặp đánh giá người dùng–sản phẩm trùng lặp PHẢI được giải quyết bằng cách giữ bản ghi đánh giá mới nhất.
- **FR-010**: Dữ liệu văn bản mô tả (tiếng Anh thô từ API) PHẢI được gửi đến LLM sinh mô tả tiếng Việt trước khi lưu vào `description_vi`; LLM provider và model version PHẢI được ghi vào `llm_metadata`.

#### Mô Hình Gợi Ý

- **FR-011**: Hệ thống PHẢI triển khai mô hình SVD (Lọc Cộng Tác) hoạt động độc lập trên ma trận đánh giá người dùng–sản phẩm.
- **FR-012**: Hệ thống PHẢI triển khai mô hình TF-IDF/Cosine Similarity (Lọc Nội Dung) hoạt động độc lập trên vector metadata sản phẩm (thể loại, mô tả, từ khóa).
- **FR-013**: Hệ thống PHẢI có tầng kết hợp hybrid với trọng số có thể cấu hình (α × SVD_score + (1-α) × CB_score), mặc định α = 0.6.
- **FR-014**: Với người dùng cold-start (chưa có đánh giá), hệ thống PHẢI tự động chuyển sang chỉ dùng mô hình TF-IDF/Cosine.
- **FR-015**: Mỗi kết quả gợi ý PHẢI được kèm điểm tin cậy (confidence score) và mô tả tiếng Việt (`description_vi`).

#### Đánh Giá Mô Hình

- **FR-016**: Hệ thống PHẢI tính toán RMSE, MAE, Precision@5, Precision@10, và Coverage trên tập kiểm tra 20% sau mỗi lần huấn luyện.
- **FR-017**: Kết quả đánh giá PHẢI được lưu trong bảng `evaluation_runs` với: timestamp, phiên bản mô hình, giá trị α, siêu tham số SVD (n_factors, n_epochs), và tất cả chỉ số đánh giá.
- **FR-018**: Random seed PHẢI được cố định và lưu cùng chỉ số tập kiểm tra để đảm bảo khả năng tái tạo.

#### Dashboard Streamlit + FastAPI Backend

- **FR-019**: Dashboard PHẢI được xây dựng bằng **Streamlit** (`app/ui.py`) — giao diện người dùng duy nhất để tương tác với hệ thống.
- **FR-020**: Dashboard PHẢI hiển thị: trạng thái ETL gần nhất, số lượng sản phẩm và đánh giá trong kho, chỉ số đánh giá mô hình hiện tại, và giao diện truy vấn gợi ý.
- **FR-021**: Dashboard PHẢI cho phép kích hoạt tác vụ ETL và huấn luyện mô hình theo yêu cầu; n8n xử lý lập lịch tự động.
- **FR-022**: Streamlit giao tiếp với tầng mô hình thông qua **FastAPI** (`api/main.py`) với hợp đồng REST API đã định nghĩa (JSON schema). Mọi service PHẢI được khai báo trong `docker-compose.yml`.

---

### Yêu Cầu Bắt Buộc Từ Hiến Pháp _(tự động từ HybridRec Constitution v2.0.0)_

> Các yêu cầu này KHÔNG THỂ THƯƠNG LƯỢNG. Mọi spec đều kế thừa chúng.

- **CFR-I-1**: CẢ HAI mô hình SVD (CF) và TF-IDF/Cosine (CB) PHẢI có thể dùng độc lập và ở chế độ hybrid. ✅ FR-011, FR-012, FR-013.
- **CFR-II-1**: Tất cả bảng warehouse mới PHẢI tuân theo lược đồ hình sao (fact hoặc dimension). ✅ Xem Key Entities.
- **CFR-II-2**: Toàn bộ code biến đổi trong `/etl/` PHẢI dùng vector hóa Pandas. ✅ FR-007.
- **CFR-III-1**: Các thao tác ETL PHẢI lấy dữ liệu duy nhất từ TMDB API và Jikan API. ✅ FR-001, FR-002.
- **CFR-III-2**: ETL PHẢI có tính idempotent; chạy lại KHÔNG ĐƯỢC tạo bản ghi trùng. ✅ FR-005.
- **CFR-IV-1**: Mọi mô tả sản phẩm hiển thị cho người dùng PHẢI dùng trường `description_vi` do **Gemini API** sinh ra (tiếng Việt). ✅ FR-010, FR-015.
- **CFR-V-1**: Toàn bộ tầng web PHẢI dùng Python: **FastAPI** (`api/main.py`) + **Streamlit** (`app/ui.py`). Mọi service trong `docker-compose.yml`. ✅ FR-019, FR-022.
- **CFR-VI-1**: Bất kỳ tính năng huấn luyện/triển khai mô hình PHẢI ghi lại RMSE, MAE, Precision@K, và Coverage trong `evaluation_runs`. ✅ FR-016, FR-017.

---

### Thực Thể Chính _(có liên quan đến dữ liệu)_

#### Bảng Sự Kiện (Fact Tables)

- **fact_ratings**: Lưu lượt đánh giá của người dùng — FK đến dim_user, dim_movie/dim_anime, dim_date; giá trị đánh giá (0–10); loại nguồn (TMDB/MAL). Đây là bảng trung tâm của lược đồ hình sao.
- **fact_interactions**: Lưu hành vi tương tác (xem, yêu thích, bỏ qua) — FK đến dim_user, dim_movie/dim_anime, dim_date; loại tương tác; thời gian xem (nếu có).

#### Bảng Chiều (Dimension Tables)

- **dim_movie**: Thông tin phim — surrogate key, TMDb ID (khóa tự nhiên), tiêu đề, năm phát hành, thời lượng, điểm TMDb, `description_vi` (do LLM sinh), ngôn ngữ gốc. _Loại: Dimension._
- **dim_anime**: Thông tin anime — surrogate key, MAL ID (khóa tự nhiên), tiêu đề, số tập, trạng thái phát sóng, điểm MAL, studio, `description_vi` (do LLM sinh). _Loại: Dimension._
- **dim_user**: Thông tin người dùng — surrogate key, user ID nguồn, thể loại ưa thích (mảng), thời gian đăng ký. _Loại: Dimension._
- **dim_date**: Chiều thời gian — ngày, tháng, quý, năm, ngày trong tuần. Cho phép phân tích xu hướng theo thời gian. _Loại: Dimension._
- **dim_genre**: Danh mục thể loại — surrogate key, tên thể loại, loại nguồn (movie/anime). _Loại: Dimension._

#### Bảng Hỗ Trợ

- **llm_metadata**: Ghi lại nhà cung cấp LLM, tên model, prompt version, ngày sử dụng — dùng để kiểm tra lại và tái tạo mô tả. _Không thuộc lược đồ hình sao — bảng hỗ trợ vận hành._
- **evaluation_runs**: Lịch sử đánh giá mô hình — timestamp, phiên bản mô hình, giá trị α, n*factors, n_epochs, random_seed, RMSE, MAE, Precision@5, Precision@10, Coverage. \_Bảng hỗ trợ vận hành.*

---

## Tiêu Chí Thành Công _(bắt buộc)_

### Kết Quả Đo Lường Được

- **SC-001**: Kho dữ liệu đạt tối thiểu **10.000 sản phẩm phân biệt** (phim + anime) và **1.000.000 lượt đánh giá** sau lần chạy ETL hoàn chỉnh đầu tiên.
- **SC-002**: Toàn bộ sản phẩm trong kho dữ liệu có trường `description_vi` được điền với văn bản tiếng Việt tự nhiên dài ít nhất 50 ký tự — **tỷ lệ điền đủ ≥ 99%**.
- **SC-003**: Pipeline ETL hoàn thành toàn bộ chu kỳ thu thập + biến đổi + nạp trong **dưới 4 giờ** cho lần chạy đầy đủ đầu tiên.
- **SC-004**: Truy vấn gợi ý từ dashboard trả về kết quả trong **dưới 3 giây** cho **95% trường hợp** trong điều kiện tải thông thường.
- **SC-005**: Mô hình sau khi huấn luyện đạt **RMSE ≤ 1.0** và **MAE ≤ 0.8** trên tập kiểm tra (thang điểm 0–10).
- **SC-006**: **Precision@10 ≥ 0.15** — ít nhất 1,5 trong 10 sản phẩm gợi ý là sản phẩm người dùng thực sự thích.
- **SC-007**: **Coverage ≥ 20%** — ít nhất 20% danh mục sản phẩm xuất hiện trong các kết quả gợi ý trên toàn bộ người dùng.
- **SC-008**: Pipeline ETL có thể chạy lại trên toàn bộ dữ liệu đã có mà số bản ghi trong kho **không thay đổi** (xác nhận idempotency).
- **SC-009**: Kết quả đánh giá mô hình **hoàn toàn tái tạo được** — chạy lại huấn luyện với cùng seed và dữ liệu cho kết quả chỉ số sai lệch không quá 0.001.

---

## Giải Pháp Thuật Toán (Tóm Tắt)

### Lọc Cộng Tác — SVD

Ma trận đánh giá R (người dùng × sản phẩm) được phân tích thành R ≈ Uᵀ·Σ·V thông qua SVD (Singular Value Decomposition). Mô hình học embedding ẩn cho cả người dùng lẫn sản phẩm để dự đoán điểm đánh giá chưa có. Phù hợp với người dùng có lịch sử đánh giá phong phú; hiệu quả giảm khi matrix quá thưa.

### Lọc Nội Dung — TF-IDF + Cosine

Mỗi sản phẩm được biểu diễn bằng vector TF-IDF xây dựng từ: thể loại, từ khóa mô tả, diễn viên/đạo diễn (phim) hoặc studio/thể loại (anime). Độ tương đồng giữa hai sản phẩm = Cosine(vector_i, vector_j). Gợi ý dựa trên sản phẩm người dùng đã tương tác, hoặc gợi ý sản phẩm tương tự theo nội dung.

### Kết Hợp Hybrid

Điểm cuối = α × score_SVD(u, i) + (1 − α) × score_CB(u, i)

Trong đó α ∈ [0, 1] được cấu hình (mặc định 0.6, ưu tiên cộng tác). Với người dùng cold-start: α = 0 (chỉ dùng CB). Kết quả được sắp xếp giảm dần theo điểm cuối.

---

## Giả Định

- Người dùng cuối nói tiếng Việt và ưu tiên đọc mô tả bằng tiếng Việt.
- Dữ liệu đánh giá từ TMDB và MyAnimeList (qua Jikan) đủ đại diện cho sở thích người dùng thực.
- Kết nối Internet ổn định với TMDB API và Jikan API trong suốt quá trình ETL.
- LLM có thể truy cập qua API và chi phí sinh mô tả nằm trong ngân sách vận hành chấp nhận được.
- Hệ thống chạy trên môi trường server Linux; giao diện người dùng cuối chỉ qua dashboard web .NET.
- Phạm vi v1 chỉ bao gồm Phim và Anime — không hỗ trợ TV show, podcast, sách, hoặc nhạc.
- Tài khoản người dùng và xác thực nằm ngoài phạm vi đặc tả này; ID người dùng được truyền vào trực tiếp.
- Dữ liệu đánh giá từ nguồn API được coi là đã được xác thực về tính hợp lệ (không cần kiểm chứng thêm ở tầng warehouse).
