# Đặc Tả Tính Năng: Khảo Sát API & Thiết Kế Lược Đồ Hình Sao — Giai Đoạn 1

**Nhánh tính năng**: `002-api-survey-spec`
**Ngày tạo**: 2026-03-26
**Trạng thái**: Bản nháp
**Đầu vào**: "Đặc tả khảo sát dữ liệu (API Survey Specification) cho Giai đoạn 1 của dự án HybridRec — phân tích TMDB API & Jikan API, thiết kế Star Schema, cơ chế thu thập."

---

## Kịch Bản Người Dùng & Kiểm Thử _(bắt buộc)_

### User Story 1 — Kỹ Sư Dữ Liệu Khảo Sát Endpoint API (Ưu Tiên: P1)

Kỹ sư dữ liệu cần xác định chính xác tập endpoint tối thiểu từ TMDB API và Jikan API
đủ để cung cấp dữ liệu cho toàn bộ lược đồ hình sao. Sau khi khảo sát, mọi cột bắt
buộc trong `dim_movie`, `dim_anime`, `dim_genre`, `dim_user`, `dim_date`, và
`fact_ratings` đều có trường nguồn rõ ràng từ ít nhất một endpoint đã xác định.

**Lý do ưu tiên P1**: Nếu ánh xạ nguồn dữ liệu sai hoặc thiếu, toàn bộ ETL pipeline
và Star Schema sẽ không hoàn chỉnh. Đây là kết quả phân tích bắt buộc phải đúng trước
khi viết bất kỳ dòng code nào.

**Kiểm thử độc lập**: Tạo một bản ma trận ánh xạ (mapping matrix) liệt kê từng cột
trong mỗi bảng dimension/fact và trường API nguồn tương ứng. Nếu không có ô trống
trong ma trận, US1 đã hoàn thành.

**Kịch bản chấp nhận**:

1. **Cho trước** danh sách tất cả cột bắt buộc trong 6 bảng lược đồ hình sao,
   **Khi** kỹ sư đối chiếu với response schema của TMDB và Jikan,
   **Thì** mỗi cột được gán ít nhất một trường API nguồn cụ thể (tên field và
   endpoint chứa nó).
2. **Cho trước** danh sách endpoint đã xác định,
   **Khi** kỹ sư kiểm tra Rate Limit của từng API,
   **Thì** mỗi endpoint được ghi nhận giới hạn tốc độ, phương thức xác thực,
   và định dạng phân trang.
3. **Cho trước** response mẫu từ mỗi endpoint chính,
   **Khi** kỹ sư xác minh tính khả dụng,
   **Thì** tất cả endpoint đều trả về dữ liệu thực tế đủ để lấp đầy lược đồ.

---

### User Story 2 — Kỹ Sư Thiết Kế Lược Đồ Hình Sao (Ưu Tiên: P2)

Kỹ sư dữ liệu thiết kế đầy đủ cấu trúc bảng cho Data Warehouse theo mô hình Star
Schema. Thiết kế xác định rõ: khóa đại diện (surrogate key), khóa tự nhiên (natural
key từ API), các cột bắt buộc, kiểu dữ liệu logic, và quan hệ FK giữa các bảng.
Thiết kế không chứa chi tiết kỹ thuật triển khai (không có kiểu dữ liệu SQL cụ thể).

**Lý do ưu tiên P2**: Phụ thuộc vào US1 (cần biết trường nào có sẵn từ API). Thiết kế
lược đồ là nền tảng để viết migration và ETL loader.

**Kiểm thử độc lập**: Đánh giá thiết kế bằng cách kiểm tra: (a) bảng fact có FK đến
tất cả bảng dimension liên quan, (b) không có dimension bị snowflake, (c) mọi bảng
dimension có surrogate key phân biệt với natural key.

**Kịch bản chấp nhận**:

1. **Cho trước** ánh xạ API→cột từ US1,
   **Khi** kỹ sư thiết kế bảng `fact_ratings`,
   **Thì** bảng chứa FK đến `dim_user`, `dim_movie`/`dim_anime`, `dim_date`, và
   trường giá trị đánh giá; không có cột mô tả nào trong fact table.
2. **Cho trước** danh sách thể loại từ cả hai API,
   **Khi** thiết kế `dim_genre`,
   **Thì** bảng hợp nhất thể loại từ TMDB và Jikan với trường định danh nguồn
   (`source_type`), không tạo bảng riêng cho từng API.
3. **Cho trước** thiết kế hoàn chỉnh,
   **Khi** đánh giá tuân thủ Hiến pháp (CFR-II-1),
   **Thì** tất cả bảng được phân loại đúng là fact hoặc dimension, không có
   snowflake dimension.

---

### User Story 3 — Kỹ Sư Định Hình Chiến Lược Thu Thập Lỗi (Ưu Tiên: P3)

Kỹ sư dữ liệu định nghĩa chiến lược xử lý lỗi và retry cho Python pipeline để đảm
bảo pipeline có thể hoàn thành thu thập 10.000 sản phẩm và 1.000.000 đánh giá ngay
cả khi gặp lỗi mạng, timeout, hoặc rate limit từ TMDB/Jikan API. Chiến lược được đặc
tả ở mức hành vi — không phải code.

**Lý do ưu tiên P3**: Chiến lược lỗi không ảnh hưởng đến thiết kế lược đồ nhưng cần
được xác định trước khi triển khai ETL để tránh thiết kế lại.

**Kiểm thử độc lập**: Tạo bảng quyết định liệt kê từng loại lỗi API và hành vi hệ
thống tương ứng; nếu bảng không có hàng "Không xác định", chiến lược đã đầy đủ.

**Kịch bản chấp nhận**:

1. **Cho trước** chiến lược retry đã định nghĩa,
   **Khi** API trả về HTTP 429 (Too Many Requests),
   **Thì** pipeline dừng gọi, chờ thời gian backoff đã quy định, rồi thử lại
   tối đa số lần đã định; sau khi vượt số lần retry pipeline ghi log và chuyển
   sang item tiếp theo (không dừng toàn bộ).
2. **Cho trước** chiến lược checkpoint đã định nghĩa,
   **Khi** pipeline bị ngắt giữa chừng (mất điện, OOM),
   **Thì** lần chạy tiếp theo tiếp tục từ trang/item cuối cùng đã ghi thành
   công, không thu thập lại từ đầu.
3. **Cho trước** chiến lược rollback đã định nghĩa,
   **Khi** một batch nạp vào warehouse thất bại,
   **Thì** toàn bộ batch đó bị hủy và warehouse giữ trạng thái hợp lệ trước đó;
   dữ liệu thô vẫn ở staging table để retry.

---

### Các Trường Hợp Biên

- Điều gì xảy ra khi một endpoint Jikan trả về `null` cho trường `synopsis`
  (anime chưa có mô tả)?
- TMDB `/movie/{id}/credits` không có đạo diễn — trường `dim_movie.director`
  được xử lý thế nào?
- Jikan áp dụng rate limit khác nhau cho tài khoản xác thực và ẩn danh — ảnh
  hưởng thế nào đến chiến lược thu thập?
- Một thể loại từ TMDB có cùng tên nhưng ID khác với thể loại Jikan — `dim_genre`
  hợp nhất hay tách riêng?
- `fact_ratings` từ Jikan chứa đánh giá của người dùng MAL — user ID không trùng
  với bất kỳ nguồn nào khác; `dim_user` xử lý thế nào?
- TMDB trả về hơn 500.000 phim — không phải tất cả có đủ dữ liệu; tiêu chí lọc
  sản phẩm hợp lệ để nạp vào warehouse là gì?

---

## Yêu Cầu _(bắt buộc)_

### Yêu Cầu Chức Năng

#### Phân Tích TMDB API

- **FR-001**: Đặc tả PHẢI xác định rõ tập endpoint TMDB tối thiểu cần gọi, bao gồm:
  url path, phương thức xác thực (Bearer Token), định dạng phân trang
  (`page`/`total_pages`), và ví dụ tham số lọc.
- **FR-002**: Đặc tả PHẢI ghi nhận toàn bộ giới hạn tốc độ TMDB áp dụng:
  40 yêu cầu / 10 giây theo chính sách hiện tại, cùng cơ chế phát hiện
  (header `Retry-After`).
- **FR-003**: Đặc tả PHẢI liệt kê các trường dữ liệu quan trọng từ response TMDB
  cần ánh xạ vào lược đồ hình sao, bao gồm: trường định danh, trường mô tả,
  trường phân loại, và trường đánh giá.

#### Phân Tích Jikan API

- **FR-004**: Đặc tả PHẢI xác định rõ tập endpoint Jikan v4 tối thiểu cần gọi,
  bao gồm: url path, trạng thái xác thực (không cần API key với tài khoản ẩn
  danh), định dạng phân trang (`page`/`last_visible_page`), và giới hạn kết quả
  mỗi trang (tối đa 25).
- **FR-005**: Đặc tả PHẢI ghi nhận giới hạn tốc độ Jikan: 3 yêu cầu / giây và
  60 yêu cầu / phút với tài khoản ẩn danh; ghi nhận rõ cơ chế phát hiện
  (HTTP 429 + `Retry-After`).
- **FR-006**: Đặc tả PHẢI liệt kê các trường dữ liệu quan trọng từ response Jikan
  cho cả anime metadata và user reviews, bao gồm: MAL ID, thể loại, synopsis,
  điểm số, và dữ liệu đánh giá.

#### Thiết Kế Lược Đồ Hình Sao

- **FR-007**: Thiết kế PHẢI xác định đầy đủ cấu trúc `dim_movie` với: surrogate key,
  TMDB ID (natural key), tiêu đề, năm phát hành, thời lượng phút, điểm TMDb
  trung bình, `description_vi` (cột sinh bởi Gemini API), ngôn ngữ gốc.
- **FR-008**: Thiết kế PHẢI xác định đầy đủ cấu trúc `dim_anime` với: surrogate key,
  MAL ID (natural key), tiêu đề tiếng Anh, tiêu đề tiếng Nhật, số tập,
  trạng thái phát sóng, điểm MAL trung bình, studio, `description_vi`.
- **FR-009**: Thiết kế PHẢI xác định `dim_genre` hợp nhất thể loại từ cả TMDB và
  Jikan với: surrogate key, tên thể loại chuẩn hóa, ID nguồn gốc (TMDB genre
  ID hoặc MAL genre ID), `source_type` ('movie'/'anime'/'shared').
- **FR-010**: Thiết kế PHẢI xác định `dim_user` với: surrogate key, user ID nguồn,
  `source_platform` ('tmdb'/'mal'), thể loại ưa thích (mảng), ngày tạo bản ghi.
- **FR-011**: Thiết kế PHẢI xác định `dim_date` chuẩn: surrogate key (format
  YYYYMMDD), ngày, tháng, quý, năm, ngày trong tuần (số và tên).
- **FR-012**: Thiết kế PHẢI xác định `fact_ratings` với: surrogate key, FK đến
  `dim_user`, FK đến `dim_movie` HOẶC `dim_anime` (nullable cho loại còn lại),
  FK đến `dim_date`, giá trị đánh giá (0–10), `source_platform`, timestamp
  đánh giá gốc, timestamp nạp vào warehouse.
- **FR-013**: Thiết kế PHẢI xác định rằng không có cột mô tả (synopsis, title,
  genre name) nào được đặt trong `fact_ratings` — tất cả thuộc về dimension.
- **FR-014**: Thiết kế PHẢI xác định bảng hỗ trợ `llm_metadata` (ngoài lược đồ
  hình sao) với: surrogate key, tên nhà cung cấp LLM ('gemini'), tên model,
  prompt template version, ngày sử dụng, item ID liên quan.

#### Cơ Chế Thu Thập & Xử Lý Lỗi

- **FR-015**: Chiến lược retry PHẢI xác định: số lần thử tối đa (3 lần), thời gian
  chờ giữa các lần thử theo công thức exponential backoff (2^n giây, tối đa
  60 giây), và điều kiện khi nào ngừng thử (sau 3 lần thất bại liên tiếp).
- **FR-016**: Chiến lược thu thập PHẢI xác định cơ chế checkpoint: sau mỗi trang
  phân trang, pipeline ghi lại số trang cuối đã thu thập thành công vào trạng
  thái tạm; khi khởi động lại, pipeline đọc trạng thái này để tiếp tục.
- **FR-017**: Chiến lược nạp dữ liệu PHẢI xác định cơ chế staging table: dữ liệu
  thô được nạp trước vào bảng staging rồi mới chuyển vào bảng warehouse chính
  bằng một transaction; nếu transaction thất bại, staging table giữ nguyên để
  retry mà không cần gọi lại API.
- **FR-018**: Chiến lược xử lý API lỗi PHẢI phân loại rõ hành vi theo từng mã lỗi:
  - HTTP 429: backoff và retry theo `Retry-After` header.
  - HTTP 404: ghi log, bỏ qua item, tiếp tục.
  - HTTP 500–503: retry tối đa 3 lần; nếu vẫn lỗi thì ghi log và bỏ qua item.
  - Timeout mạng: retry tối đa 3 lần với backoff; sau đó ghi log và bỏ qua item.
  - Lỗi parse JSON: ghi log chi tiết response thô, bỏ qua item.
- **FR-019**: Pipeline PHẢI kiểm tra ngưỡng tối thiểu trước khi cho phép huấn luyện:
  tổng sản phẩm trong (`dim_movie` ∪ `dim_anime`) ≥ 10.000 VÀ tổng hàng trong
  `fact_ratings` ≥ 1.000.000; nếu chưa đủ thì huấn luyện bị từ chối với thông
  báo số lượng còn thiếu.

---

### Yêu Cầu Bắt Buộc Từ Hiến Pháp _(tự động từ HybridRec Constitution v2.0.0)_

> Các yêu cầu này KHÔNG THỂ THƯƠNG LƯỢNG. Mọi spec đều kế thừa chúng.

- **CFR-I-1**: N/A — Tính năng này không triển khai mô hình gợi ý; chỉ thiết kế nền
  tảng dữ liệu để các mô hình đó có thể hoạt động.
- **CFR-II-1**: Tất cả bảng warehouse PHẢI được phân loại fact hoặc dimension.
  ✅ FR-007 đến FR-014 phân loại rõ từng bảng.
- **CFR-II-2**: Toàn bộ code biến đổi trong `/etl/` PHẢI dùng vector hóa Pandas.
  ✅ Đặc tả này là phân tích thiết kế; ràng buộc áp dụng khi triển khai.
- **CFR-III-1**: Nguồn dữ liệu duy nhất là TMDB API và Jikan API.
  ✅ FR-001 đến FR-006 chỉ xác định endpoint từ 2 nguồn này.
- **CFR-III-2**: ETL PHẢI có tính idempotent.
  ✅ FR-017 (staging table + transaction) đảm bảo idempotency.
- **CFR-IV-1**: Mô tả tiếng Việt PHẢI do Gemini API sinh ra.
  ✅ FR-007, FR-008 xác định cột `description_vi`; FR-014 xác định `llm_metadata`.
- **CFR-V-1**: Toàn bộ tầng web dùng Python (FastAPI + Streamlit).
  ✅ N/A — Tính năng này không liên quan đến web layer.
- **CFR-VI-1**: N/A — Tính năng này không triển khai huấn luyện mô hình.

---

### Thực Thể Chính _(có liên quan đến dữ liệu)_

#### Bảng Chiều (Dimension Tables) — Lược Đồ Hình Sao

- **dim_movie** _(Dimension)_: Thông tin phim từ TMDB. Surrogate key tách biệt với
  TMDB ID. Chứa cột `description_vi` được Gemini API sinh sau khi nạp overview
  tiếng Anh. Quan hệ N:M với `dim_genre` qua bảng liên kết.

- **dim_anime** _(Dimension)_: Thông tin anime từ Jikan/MyAnimeList. Surrogate key
  tách biệt với MAL ID. Cấu trúc tương tự `dim_movie` nhưng có các trường đặc
  thù: số tập, studio, tiêu đề tiếng Nhật.

- **dim_genre** _(Dimension)_: Danh mục thể loại hợp nhất từ TMDB và Jikan.
  `source_type` xác định thể loại thuộc phim, anime, hoặc shared (khi tên trùng
  nhau sau chuẩn hóa). Cho phép phân tích cross-domain.

- **dim_user** _(Dimension)_: Thông tin người dùng tổng hợp từ cả 2 nguồn. Vì
  MAL không cung cấp API đánh giá theo user một cách đầy đủ, user ID trong bảng
  này chủ yếu là synthetic ID được tạo từ dữ liệu review của Jikan.

- **dim_date** _(Dimension)_: Chiều thời gian chuẩn dùng chung. Được điền trước
  (pre-populated) cho khoảng 1990–2030.

#### Bảng Sự Kiện (Fact Table) — Lược Đồ Hình Sao

- **fact_ratings** _(Fact)_: Trung tâm của lược đồ hình sao. Mỗi hàng là một lượt
  đánh giá của một người dùng cho một sản phẩm tại một thời điểm. Hai cột FK
  `movie_sk` và `anime_sk` không thể đồng thời khác null; cần ràng buộc kiểm tra
  logic: đúng một trong hai phải có giá trị.

#### Bảng Hỗ Trợ Vận Hành (ngoài lược đồ hình sao)

- **llm_metadata** _(Bảng hỗ trợ)_: Ghi lại thông tin LLM cho khả năng kiểm tra
  và tái tạo. Không tham gia vào bất kỳ quan hệ FK nào trong lược đồ hình sao.

- **etl_checkpoints** _(Bảng hỗ trợ)_: Lưu trạng thái tiến trình thu thập (tên
  nguồn, số trang cuối, timestamp). Dùng để resume pipeline sau khi bị ngắt.

- **etl_staging_movies**, **etl_staging_anime**, **etl_staging_ratings**
  _(Bảng staging)_: Lưu dữ liệu thô trước khi biến đổi và nạp vào warehouse
  chính. Đảm bảo idempotency và là điểm retry khi transaction thất bại.

---

## Tiêu Chí Thành Công _(bắt buộc)_

### Kết Quả Đo Lường Được

- **SC-001**: Tài liệu đặc tả xác định **ít nhất 8 endpoint** (≥ 4 từ TMDB, ≥ 4 từ
  Jikan) với đầy đủ thông tin: url path, xác thực, phân trang, rate limit.
- **SC-002**: Ma trận ánh xạ API→Lược đồ đạt **100% cột bắt buộc** được gán nguồn —
  không có ô trống trong các cột `surrogate_key`, `natural_key`, và các cột dữ
  liệu chính của mỗi bảng.
- **SC-003**: Thiết kế lược đồ hình sao **vượt qua kiểm tra chuẩn hóa**: (a) không
  có cột mô tả trong fact table, (b) không có snowflake dimension, (c) tất cả
  bảng dimension có surrogate key phân biệt với natural key.
- **SC-004**: Chiến lược lỗi bao phủ **100% mã lỗi HTTP có thể xảy ra** (429, 404,
  500–503) và tất cả trạng thái mạng (timeout, connection refused) với hành vi
  xác định rõ cho từng trường hợp.
- **SC-005**: Chiến lược checkpoint đảm bảo pipeline có thể **resume trong vòng
  1 phút** sau khi khởi động lại mà không cần gọi lại bất kỳ API nào cho dữ
  liệu đã thu thập.
- **SC-006**: Thiết kế được xác nhận có khả năng chứa đủ **10.000 sản phẩm phân
  biệt** và **1.000.000 lượt đánh giá** trong cấu trúc hiện tại mà không cần
  thay đổi lược đồ.

---

## Phân Tích Chi Tiết API

### TMDB API — Endpoint Chính

**Xác thực**: Bearer Token (header `Authorization: Bearer <api_read_access_token>`)
**Base URL**: `https://api.themoviedb.org/3`

#### Nhóm Thu Thập Phim

| Endpoint                        | Mục đích                  | Trường quan trọng                                                                                   | Phân trang                                                 |
| ------------------------------- | ------------------------- | --------------------------------------------------------------------------------------------------- | ---------------------------------------------------------- |
| `GET /discover/movie`           | Khám phá phim theo bộ lọc | `id`, `title`, `release_date`, `vote_average`, `genre_ids`                                          | `page` / `total_pages` (tối đa 500 trang = 10.000 kết quả) |
| `GET /movie/{movie_id}`         | Chi tiết một phim         | `id`, `title`, `overview`, `runtime`, `original_language`, `genres[]`, `vote_average`, `vote_count` | Không phân trang                                           |
| `GET /movie/{movie_id}/credits` | Diễn viên & đạo diễn      | `crew[].job=='Director'`, `cast[0..4].name`                                                         | Không phân trang                                           |
| `GET /genre/movie/list`         | Danh sách thể loại phim   | `genres[].id`, `genres[].name`                                                                      | Không phân trang                                           |

**Giới hạn tốc độ TMDB**:

- **40 yêu cầu / 10 giây** (4 req/s trung bình)
- Phát hiện quá tải: HTTP 429 + header `Retry-After: <giây>`
- Không có giới hạn hàng ngày chính thức nhưng cần tuân thủ ToS

**Lưu ý quan trọng**:

- `/discover/movie` giới hạn tối đa **500 trang × 20 kết quả = 10.000 phim** cho
  một lần truy vấn. Để lấy nhiều hơn cần chia nhỏ theo year range hoặc genre.
- Trường `overview` là tiếng Anh — cần Gemini API để sinh `description_vi`.

---

### Jikan API (MyAnimeList) — Endpoint Chính

**Xác thực**: Không cần (tài khoản ẩn danh)
**Base URL**: `https://api.jikan.moe/v4`

#### Nhóm Thu Thập Anime

| Endpoint                  | Mục đích                 | Trường quan trọng                                                                                                                  | Phân trang                                                        |
| ------------------------- | ------------------------ | ---------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------- |
| `GET /anime`              | Danh sách anime với lọc  | `mal_id`, `title`, `title_japanese`, `score`, `genres[]`, `studios[]`, `episodes`, `status`                                        | `page` / `pagination.last_visible_page` (tối đa 25 kết quả/trang) |
| `GET /anime/{id}`         | Chi tiết một anime       | `mal_id`, `title`, `title_japanese`, `synopsis`, `episodes`, `score`, `scored_by`, `genres[]`, `studios[]`, `status`, `aired.from` | Không phân trang                                                  |
| `GET /anime/{id}/reviews` | Đánh giá người dùng      | `user.username`, `scores.overall`, `date`                                                                                          | `page` / `pagination.last_visible_page`                           |
| `GET /genres/anime`       | Danh sách thể loại anime | `mal_id`, `name`, `count`                                                                                                          | Không phân trang                                                  |

**Giới hạn tốc độ Jikan**:

- **3 yêu cầu / giây** (cơ bản)
- **60 yêu cầu / phút** (giới hạn cứng)
- Phát hiện quá tải: HTTP 429 + `Retry-After: 1` (thường)
- Thời gian cache server: 24 giờ cho hầu hết endpoint

**Lưu ý quan trọng**:

- `GET /anime/{id}/reviews` không cung cấp user ID riêng biệt — chỉ có
  `user.username` (text). Cần sinh synthetic user ID từ hash của username.
- Số tập (`episodes`) có thể là `null` cho anime đang phát sóng.
- `synopsis` có thể là `null` cho anime ít phổ biến — cần fallback strategy
  khi gọi Gemini API.

---

### Chiến Lược Thu Thập Dữ Liệu

#### Ma Trận Quyết Định Xử Lý Lỗi

| Loại Lỗi           | Điều Kiện                  | Hành Vi Pipeline                                                          | Ghi Log                       |
| ------------------ | -------------------------- | ------------------------------------------------------------------------- | ----------------------------- |
| HTTP 429           | Rate limit exceeded        | Đọc `Retry-After` header (default 10s nếu thiếu), chờ, retry tối đa 3 lần | ⚠️ WARNING + metadata request |
| HTTP 404           | Item không tồn tại         | Bỏ qua item, tiếp tục item kế                                             | ℹ️ INFO + item ID             |
| HTTP 500–503       | Server error               | Exponential backoff (2s → 4s → 8s), retry 3 lần; nếu fail → bỏ qua item   | ❌ ERROR + response body      |
| Timeout (>30s)     | Mạng chậm / không phản hồi | Tương tự HTTP 500                                                         | ❌ ERROR + request URL        |
| JSON parse error   | Response không hợp lệ      | Lưu raw response vào log, bỏ qua item                                     | ❌ ERROR + raw snippet        |
| Connection refused | API down                   | Dừng pipeline, ghi log, chờ 60s rồi thử lại; sau 5 lần dừng hẳn           | 🚨 CRITICAL                   |

#### Chiến Lược Checkpoint

Sau mỗi **trang API** thu thập thành công:

1. Pipeline ghi vào bảng `etl_checkpoints`: `{source: 'tmdb'|'jikan', entity: 'movie'|'anime'|'rating', last_page: N, timestamp: now}`.
2. Khi pipeline khởi động, đọc `etl_checkpoints` trước; nếu có checkpoint → bắt đầu từ `last_page + 1`.
3. Sau khi hoàn thành một source hoàn toàn → xóa checkpoint tương ứng.

#### Chiến Lược Staging → Warehouse

```
[API Response]
     ↓ (raw insert, không validate)
[etl_staging_*]
     ↓ (Pandas vectorized transform)
[Validate & deduplicate]
     ↓ (BEGIN TRANSACTION)
[dim_* / fact_ratings]
     ↓ (COMMIT hoặc ROLLBACK)
[Xóa staging nếu COMMIT thành công]
```

Bảo đảm idempotency: upsert dựa trên natural key (TMDB ID hoặc MAL ID) —
nếu cùng natural key đã tồn tại trong warehouse, chỉ cập nhật trường thay đổi,
không tạo bản ghi mới.

---

## Giả Định

- TMDB API key hợp lệ đã được cấp phát và lưu trong biến môi trường; không
  hardcode trong code.
- Jikan API ở trạng thái ẩn danh là đủ cho qui mô dự án (không cần đăng ký
  MAL API key riêng).
- Giới hạn `/discover/movie` của TMDB (10.000 kết quả/lần truy vấn) được giải
  quyết bằng cách chia nhỏ theo `primary_release_year` (ví dụ: 2000–2005,
  2006–2010, v.v.) để đạt đủ 10.000 phim mục tiêu.
- Dữ liệu đánh giá từ Jikan `reviews` endpoint đủ phong phú để xây dựng
  1.000.000 lượt đánh giá khi nhân với số lượng anime đủ lớn.
- `dim_date` được pre-populated bằng script độc lập, không phụ thuộc vào ETL.
- Thiết kế này không bao gồm dimension `dim_cast` hay `dim_director` để tránh
  phức tạp hóa không cần thiết cho v1.
- MAL username được coi là đủ duy nhất để tạo synthetic user ID trong phạm vi v1;
  va chạm hash được chấp nhận với xác suất thấp.
- Ngôn ngữ mô tả (`overview`/`synopsis`) từ API luôn là tiếng Anh — Gemini API
  sẽ dịch/diễn giải sang tiếng Việt tự nhiên.
