<!--
BÁO CÁO ĐỒNG BỘ
================
Thay đổi phiên bản: 1.0.1 → 2.0.0

Nguyên tắc thay đổi: MAJOR — Thay thế toàn bộ Principle V:
  Trước: C# .NET (Dashboard/Backend bắt buộc)
  Sau:   FastAPI (API backend) + Streamlit (Dashboard) — toàn bộ Python
  Lý do: Stack thực tế của dự án đã được chốt là Python toàn bộ.
         Không có C# .NET trong môi trường phát triển. Quyết định kiến trúc
         mới là FastAPI phục vụ REST API nội bộ, Streamlit là giao diện
         dashboard, toàn bộ container hóa bằng Docker Compose.

Thay đổi bổ sung:
  - Bảng Ngăn Xếp Công Nghệ: cập nhật đầy đủ với PostgreSQL + DuckDB,
    n8n scheduler, Gemini API, Docker Compose.
  - Mô tả etl path: /etl/ thay cho /data-pipeline/ cho khớp cấu trúc thực.

Các phần được thêm mới: Không có.

Các phần bị xóa: Không có.

Templates cần cập nhật:
  ✅ .specify/templates/plan-template.md — Gate V đã cập nhật (FastAPI/Streamlit)
  ✅ .specify/templates/spec-template.md — CFR-V-1 đã cập nhật
  ✅ .specify/templates/tasks-template.md — test runner xUnit đã loại bỏ

TODO còn lại: Không có.
-->

# HybridRec — Hiến Pháp Dự Án

## Các Nguyên Tắc Cốt Lõi

### I. Lõi Gợi Ý Hybrid (BẮT BUỘC — KHÔNG THỂ THƯƠNG LƯỢNG)

Động cơ gợi ý PHẢI kết hợp hai mô hình hoạt động độc lập:

- **Lọc Cộng Tác (Collaborative Filtering)** thông qua Phân Tích Giá Trị Suy Biến (SVD)
  trên ma trận đánh giá người dùng — sản phẩm.
- **Lọc Dựa Trên Nội Dung (Content-Based Filtering)** thông qua vector hóa TF-IDF
  và Độ Tương Đồng Cosine trên siêu dữ liệu sản phẩm.

Cả hai mô hình PHẢI có khả năng triển khai và kiểm thử độc lập. Tầng kết hợp hybrid
PHẢI cho phép cấu hình trọng số giữa hai phương pháp. Không mô hình nào được phép
xóa hoặc thay thế mà không có sửa đổi phiên bản MAJOR trong hiến pháp này.

**Lý do**: Một mô hình đơn lẻ dễ mắc lỗi; thiết kế hybrid đảm bảo xử lý bài toán
khởi động lạnh (content-based) và độ sâu cá nhân hóa (collaborative). Phạm vi áp dụng
chỉ gồm Phim và Anime — không thể bổ sung loại phương tiện khác mà không có sửa đổi MINOR.

### II. Kiến Trúc Dữ Liệu Hình Sao (BẮT BUỘC — KHÔNG THỂ THƯƠNG LƯỢNG)

Toàn bộ dữ liệu lưu trữ trong Data Warehouse PHẢI tuân theo mô hình **Lược Đồ Hình Sao**:

- Bảng sự kiện: `fact_ratings`, `fact_interactions`.
- Bảng chiều: `dim_movie`, `dim_anime`, `dim_user`, `dim_date`, `dim_genre`.
- Không được snowflake hóa các chiều trừ khi được lý giải và ghi lại rõ ràng.

Toàn bộ code biến đổi dữ liệu trong `/data-pipeline` PHẢI dùng Python với
**vector hóa Pandas**. Vòng lặp Python theo từng hàng trong thao tác DataFrame bị
CẤM; dùng `.apply()` một cách hạn chế và chỉ khi không có phương án vector hóa
thay thế (ghi chú từng trường hợp ngoại lệ ngay trong code).

**Lý do**: Lược đồ Hình Sao cho phép truy vấn OLAP hiệu quả cho đánh giá và báo cáo.
Pandas vector hóa đảm bảo pipeline xử lý được quy mô hơn 1 triệu hàng mà không tốn
thời gian chạy quá mức.

### III. Quy Mô Dữ Liệu & Tuân Thủ ETL (BẮT BUỘC — KHÔNG THỂ THƯƠNG LƯỢNG)

Pipeline ETL PHẢI:

- Thu thập dữ liệu **tự động** từ TMDB API (phim) và Jikan API (anime) mà thôi.
  Nhập dữ liệu thủ công hoặc import dataset tĩnh đều bị CẤM làm nguồn chính.
- Đảm bảo tối thiểu **10.000 sản phẩm phân biệt** (phim + anime cộng lại) và
  **1.000.000 lượt đánh giá của người dùng** trước khi bất kỳ lần chạy huấn luyện
  mô hình nào được phép thực hiện.
- Có tính **idempotent**: chạy lại pipeline trên dữ liệu đã thu thập KHÔNG ĐƯỢC tạo
  bản ghi trùng lặp hoặc làm hỏng trạng thái warehouse hiện có.
- Ghi log mọi lỗi API và các lần thu thập không đầy đủ; một lần chạy ETL thất bại
  PHẢI để warehouse ở trạng thái hợp lệ trước đó (cần chiến lược rollback hoặc
  bảng staging).

**Lý do**: Tính toàn vẹn dữ liệu và khả năng tái tạo ở quy mô lớn là điều kiện tiên
quyết để đánh giá có ý nghĩa. Ngưỡng tối thiểu bắt buộc ngăn chặn việc huấn luyện
mô hình trên dữ liệu không đủ.

### IV. Mô Tả Tiếng Việt Do LLM Sinh Ra

Mọi mô tả sản phẩm hiển thị đến người dùng PHẢI được sinh ra bởi một LLM và viết
bằng **tiếng Việt tự nhiên**. Cụ thể:

- Văn bản tiếng Anh thô từ TMDB/Jikan APIs KHÔNG ĐƯỢC hiển thị trực tiếp cho người dùng.
- Việc sinh mô tả bằng LLM PHẢI được kích hoạt như một bước trong pipeline ETL
  (bước sau khi nạp dữ liệu).
- Mô tả đã sinh PHẢI được lưu trong các bảng `dim_movie`/`dim_anime` của warehouse
  dưới cột `description_vi` riêng biệt.
- Nhà cung cấp LLM và phiên bản mô hình PHẢI được ghi lại trong bảng `llm_metadata`
  để đảm bảo khả năng kiểm tra và tái tạo.

**Lý do**: Đối tượng mục tiêu là người dùng nói tiếng Việt. Mô tả do LLM sinh ra đảm
bảo nội dung nhất quán, chất lượng cao, đã được bản địa hóa mà không tốn công dịch
thủ công.

### V. FastAPI + Streamlit — Web Backend & Dashboard (BẮT BUỘC — KHÔNG THỂ THƯƠNG LƯỢNG)

Tầng web phục vụ hệ thống PHẢI được triển khai hoàn toàn bằng **Python**:

- **FastAPI** (`api/main.py`) là REST API backend nội bộ duy nhất — nhận yêu cầu gợi ý
  từ Streamlit, gọi vào tầng mô hình, trả về kết quả JSON.
- **Streamlit** (`app/ui.py`) là giao diện dashboard duy nhất cho người dùng cuối —
  hiển thị trạng thái ETL, kết quả đánh giá mô hình, và giao diện truy vấn gợi ý.
- Toàn bộ dịch vụ (FastAPI, Streamlit, PostgreSQL, DuckDB, n8n) PHẢI được container
  hóa và khởi động qua **Docker Compose** (`docker-compose.yml` tại root).
- **n8n** là scheduler duy nhất được phép kích hoạt tác vụ ETL và huấn luyện mô hình
  theo lịch hoặc theo yêu cầu; không dùng cron script thủ công.
- Không công nghệ web ngoài Python (Rails, Java, .NET, Go, v.v.) được phép sử dụng
  trong bất kỳ tầng nào.

**Lý do**: Toàn bộ stack Python đảm bảo tính nhất quán về môi trường, loại bỏ
giao tiếp đa ngôn ngữ phức tạp, và cho phép đội ngũ tập trung vào một ngăn xếp duy nhất.
Docker Compose đảm bảo môi trường tái tạo được và dễ triển khai.

### VI. Đánh Giá Mô Hình Có Thể Đo Lường (BẮT BUỘC — KHÔNG THỂ THƯƠNG LƯỢNG)

Trước khi bất kỳ phiên bản mô hình nào được coi là sẵn sàng cho production, các chỉ số
sau PHẢI được tính toán trên **tập kiểm tra tách biệt** (tối thiểu 20% split,
random seed cố định):

- **RMSE** (Sai số Bình phương Trung bình Gốc) cho dự đoán điểm đánh giá.
- **MAE** (Sai số Tuyệt đối Trung bình) cho dự đoán điểm đánh giá.
- **Precision@K** (K ∈ {5, 10}) cho chất lượng gợi ý top-N.
- **Coverage** (tỷ lệ phần trăm sản phẩm trong danh mục xuất hiện trong ít nhất
  một lần gợi ý).

Kết quả đánh giá PHẢI được lưu trong bảng `evaluation_runs` với timestamp, phiên bản
mô hình, siêu tham số, và cả bốn giá trị chỉ số. Không mô hình nào được triển khai
khi chưa có bản ghi evaluation_run thành công trong bảng đó.

**Lý do**: Các chỉ số khách quan và có thể tái tạo là điều kiện bắt buộc để so sánh
các phiên bản mô hình, biện minh các quyết định triển khai, và chứng minh giá trị
của hệ thống.

## Ngăn Xếp Công Nghệ

| Tầng                 | Công Nghệ                        | Ràng Buộc Phiên Bản        | Vị Trí Nguồn                                  |
| -------------------- | -------------------------------- | -------------------------- | --------------------------------------------- |
| ETL — Thu Thập       | Python + Requests/httpx          | Python ≥ 3.11              | `etl/extract_tmdb.py`, `etl/extract_jikan.py` |
| ETL — Biến Đổi & Nạp | Python + Pandas (vector hóa)     | Pandas ≥ 2.0               | `etl/transform_load.py`                       |
| Lưu Trữ (OLTP)       | PostgreSQL                       | PostgreSQL ≥ 15            | Docker Compose service                        |
| Phân Tích (OLAP)     | DuckDB                           | DuckDB ≥ 0.10              | In-process, không service                     |
| Lọc Cộng Tác (CF)    | Surprise library (SVD)           | Phiên bản ổn định mới nhất | `models/train_svd.py`                         |
| Lọc Nội Dung (CB)    | scikit-learn (TF-IDF + Cosine)   | Phiên bản ổn định mới nhất | `models/build_tfidf.py`                       |
| LLM — Sinh Mô Tả VI  | Gemini API (google-generativeai) | Gemini 1.5 Flash trở lên   | Bước post-ingest trong ETL                    |
| Scheduler            | n8n                              | Phiên bản ổn định mới nhất | Docker Compose service                        |
| REST API Backend     | FastAPI                          | FastAPI ≥ 0.110            | `api/main.py`                                 |
| Dashboard UI         | Streamlit                        | Streamlit ≥ 1.30           | `app/ui.py`                                   |
| Container Hóa        | Docker Compose                   | Docker Compose ≥ 2.20      | `docker-compose.yml`                          |
| Nguồn Dữ Liệu        | TMDB REST API, Jikan REST API    | TMDB v3, Jikan v4          | N/A                                           |
| Kiểm Thử             | pytest                           | Phiên bản ổn định mới nhất | `tests/`                                      |

Thay đổi công nghệ ảnh hưởng đến nguyên tắc BẮT BUỘC cần sửa đổi phiên bản MAJOR.
Mọi nâng cấp công nghệ khác cần sửa đổi PATCH và ghi vào changelog.

## Tiêu Chuẩn Chất Lượng & Quy Mô Dữ Liệu

- Tất cả bản ghi bảng chiều PHẢI có khóa đại diện khác null và khóa kinh doanh tự nhiên.
- Các hàng `fact_ratings` PHẢI tham chiếu các khóa ngoại hợp lệ trong tất cả bảng chiều
  (bắt buộc tại thời điểm nạp dữ liệu vào warehouse, không được deferred).
- Cặp đánh giá người dùng–sản phẩm trùng lặp được giải quyết bằng cách giữ lại bản
  ghi đánh giá gần nhất.
- Sản phẩm không có ít nhất một thẻ thể loại KHÔNG ĐƯỢC vào warehouse (lọc tại ETL).
- Trường `description_vi` PHẢI vượt qua kiểm tra độ dài tối thiểu (≥ 50 ký tự) trước
  khi lưu; đầu ra LLM thất bại PHẢI được thử lại tối đa 3 lần rồi gắn cờ để xem xét
  thủ công.
- Chỉ số tập kiểm tra đánh giá PHẢI được lưu và quản lý phiên bản để đảm bảo khả năng
  tái tạo qua các lần huấn luyện.

## Quản Trị

Hiến pháp này thay thế mọi tài liệu thực hành, thỏa thuận miệng, và quy ước tùy tiện
khác. Trong trường hợp xung đột, tài liệu này là thẩm quyền tối cao.

**Quy Trình Sửa Đổi**:

1. Đề xuất thay đổi bằng văn bản kèm lý do và phân tích tác động.
2. Phân loại mức tăng phiên bản (MAJOR / MINOR / PATCH) theo quy tắc bên dưới.
3. Cập nhật file này, tăng phiên bản, đặt `Last Amended` là ngày hôm nay.
4. Chạy Danh Sách Kiểm Tra Đồng Bộ (xem constitution agent) để cập nhật templates.
5. Ghi lại sửa đổi trong Báo Cáo Đồng Bộ ở phần comment đầu file này.

**Chính Sách Đánh Phiên Bản**:

- **MAJOR** (X.0.0): Xóa nguyên tắc BẮT BUỘC, định nghĩa lại schema dữ liệu cốt lõi
  (lược đồ hình sao), hoặc thay đổi công nghệ bắt buộc cho toàn bộ một tầng.
- **MINOR** (1.X.0): Thêm nguyên tắc mới, thêm phần bắt buộc mới, thêm chỉ số bắt buộc
  mới, hoặc mở rộng đáng kể phạm vi của nguyên tắc hiện có.
- **PATCH** (1.0.X): Làm rõ, cải thiện diễn đạt, sửa lỗi đánh máy, định dạng bảng —
  không thay đổi ngữ nghĩa của bất kỳ quy tắc nào.

**Soát Xét Tuân Thủ**: Mọi spec tính năng (spec.md) và kế hoạch triển khai (plan.md)
PHẢI có phần Constitution Check xác minh tuân thủ cả sáu nguyên tắc trước khi bắt đầu
làm việc. Mọi vi phạm PHẢI được lý giải trong phần Complexity Tracking hoặc giải quyết
trước khi kế hoạch được chấp thuận.

**Phiên bản**: 2.0.0 | **Phê duyệt**: 2026-03-26 | **Sửa đổi lần cuối**: 2026-03-26
