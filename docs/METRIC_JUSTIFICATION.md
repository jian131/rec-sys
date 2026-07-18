# Metric Justification - HybridRec

## 1. Vai Trò Của Từng Metric

### RMSE Và MAE

RMSE và MAE dùng để đánh giá rating prediction. Hai metric này trả lời câu hỏi: nếu user chấm điểm một title, mô hình dự đoán điểm đó gần thực tế đến mức nào.

- RMSE phạt lỗi lớn mạnh hơn vì bình phương sai số.
- MAE dễ diễn giải hơn vì là sai số tuyệt đối trung bình.
- Với rating scale 1-10, RMSE quanh 1-1.6 nghĩa là sai số trung bình ở mức khoảng 1 điểm hoặc hơn tùy cohort.

### Precision@10

Precision@10 dùng cho top-N exact match evaluation. Metric này đo tỷ lệ item trong top 10 recommendation trùng với held-out relevant items.

Trong project này, P@10 rất nghiêm khắc vì:

- mỗi user chỉ có một tập held-out positives nhỏ;
- candidate catalog có hàng nghìn title;
- recommendation đúng về chủ đề/genre vẫn bị tính sai nếu không trùng exact held-out item;
- movie users có catalog rộng hơn và mapping metadata phức tạp hơn.

Vì vậy P@10 nên được báo cáo, nhưng không nên là metric duy nhất để kết luận chất lượng hệ thống.

### NDCG@10

NDCG@10 đánh giá chất lượng thứ tự xếp hạng. Nếu item relevant nằm ở vị trí cao, điểm NDCG tốt hơn. Metric này phù hợp với recommender vì thứ tự top result quan trọng hơn việc chỉ đếm số item trúng.

### HitRate@10

HitRate@10 đánh giá liệu top 10 có ít nhất một item phù hợp hay không. Đây là metric thực dụng cho demo: user thường chỉ cần thấy một vài recommendation hợp lý ở đầu danh sách để hệ thống có giá trị.

### Coverage

Coverage đo tỷ lệ catalog được recommender gợi ý ít nhất một lần. Metric này quan trọng vì hệ thống có thể đạt precision cao bằng cách lặp lại các item phổ biến, nhưng như vậy trải nghiệm catalog sẽ nghèo và ít cá nhân hóa.

### Diversity Và Novelty

Diversity/Novelty là metric phụ:

- Diversity đánh giá các item trong cùng danh sách có đa dạng hay không.
- Novelty đánh giá hệ thống có tránh chỉ gợi ý item quá phổ biến hay không.

Hai metric này hữu ích khi giải thích tradeoff giữa popularity, precision và trải nghiệm người dùng.

## 2. Vì Sao Movie Cohort Khó Hơn Anime Cohort

Movie cohort khó hơn anime cohort vì:

- Movie catalog rộng và đa dạng hơn.
- ML-25M rating distribution khác MAL rating distribution.
- MovieLens users không có lịch sử anime, MAL users không có lịch sử movie.
- Không có collaborative bridge thật giữa MAL và MovieLens.
- Mapping ML-25M qua TMDB chỉ giữ được subset title map vào warehouse.
- Metadata text của movie và anime có cấu trúc khác nhau, làm content similarity khó đồng nhất.

Kết quả thực tế phản ánh điều này:

| Cohort | RMSE | MAE | Best Hybrid P@10 | Coverage |
|---|---:|---:|---:|---:|
| Anime / MAL | `1.1680` | `0.8779` | `0.0673` | `35.29%` |
| Movie / ML-25M | `1.6002` | `1.1999` | `0.0174` | `58.33%` |
| Global / Domain Router | `1.4009` | `1.0389` | `0.0445` | `34.10%` |

## 3. Vì Sao Global Metric Có Thể Giảm Sau Khi Thêm ML-25M

Thêm ML-25M làm hệ thống bao phủ thêm movie domain, nhưng global metric không nhất thiết tăng vì:

- dữ liệu trở thành mixed-domain;
- user space tăng từ một cộng đồng MAL sang hai cộng đồng rời nhau;
- movie domain khó hơn và kéo metric trung bình xuống;
- candidate title set rộng hơn;
- cross-domain collaborative signal không tồn tại.

Đổi lại, hệ thống có giá trị thực tiễn hơn vì không còn chỉ là anime recommender. Nó trở thành hệ thống movie/anime recommender thống nhất với cohort evaluation rõ ràng.

## 4. Candidate Generation: Vì Sao Không Promote

Candidate generation full validation cho kết quả:

| Cohort | Stable P@10 | Candidate P@10 | Stable Coverage | Candidate Coverage |
|---|---:|---:|---:|---:|
| Anime / MAL | `0.0673` | `0.1193` | `35.29%` | `12.23%` |
| Movie / ML-25M | `0.0174` | `0.0278` | `58.33%` | `21.23%` |
| Global | `0.0445` | `0.0735` | `34.10%` | `12.22%` |

Nhận xét:

- P@10 tăng rõ rệt.
- Global coverage giảm mạnh từ `34.10%` xuống `12.22%`.
- Coverage drop là `-21.88%`, vượt ngưỡng chấp nhận cho MVP cân bằng.

Kết luận: candidate generation là hướng nghiên cứu tốt, nhưng chưa nên promote làm production default. Stable domain router hợp lý hơn cho demo vì cân bằng precision và coverage.

## 5. Cách Viết Trong Báo Cáo

Có thể dùng đoạn sau trong báo cáo:

> Mục tiêu ban đầu RMSE < 1.0 và P@10 > 0.3 là tham vọng trong bối cảnh dữ liệu sparse và hai nguồn user rời nhau. Kết quả thực nghiệm được phân tích trung thực, đồng thời bổ sung NDCG@10, HitRate@10 và Coverage để đánh giá toàn diện hơn chất lượng gợi ý. Candidate generation giúp tăng Precision@10 nhưng làm giảm mạnh Coverage, nên chưa được đưa vào production path. Hệ thống MVP sử dụng domain router ổn định để cân bằng giữa chất lượng ranking, độ phủ catalog và khả năng demo.

## 6. Defense Position

Khi bị hỏi vì sao metric chưa đạt target ban đầu, câu trả lời nên là:

1. Target được đặt theo kỳ vọng ban đầu trước khi có đầy đủ hiểu biết về sparsity và mixed-domain data.
2. Project không chỉ báo cáo metric global mà đã tách cohort anime/movie để phân tích công bằng.
3. Hệ thống bổ sung các metric ranking thực dụng hơn: NDCG@10, HitRate@10, Coverage.
4. Candidate generation được validate nghiêm túc nhưng không promote vì tradeoff coverage không phù hợp.
5. Đây là quyết định kỹ thuật bảo thủ và trung thực, ưu tiên demo ổn định hơn là tối ưu một metric đơn lẻ.
