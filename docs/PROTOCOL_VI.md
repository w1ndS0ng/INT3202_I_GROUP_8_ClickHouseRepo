# GIAO THỨC THỰC NGHIỆM CHUẨN HÓA (RESEARCH PROTOCOL V1.2)

> **Học phần**: Hệ quản trị Cơ sở dữ liệu (DBMS) — INT3202  
> **Đề tài**: Nghiên cứu MergeTree trong ClickHouse: Đánh giá tác động của Sorting Keys, Index Granularity, Background Merges và so sánh với PostgreSQL  
> **Nhóm thực hiện**: INT3202_I_GROUP_8 (Hà – Tuấn – Tài)  
> **Phiên bản giao thức**: v1.2 (Đồng bộ Báo cáo Nghiên cứu `[dbms] final 5`)

---

## 1. PHẠM VI NGHIÊN CỨU VÀ CÁC GIẢ THUYẾT KHOA HỌC

Nghiên cứu tập trung giải phẫu động cơ lưu trữ **MergeTree** trên một node ClickHouse độc lập, cơ chế thêm dữ liệu (append-only), dữ liệu tĩnh tại thời điểm đo lường truy vấn `SELECT`. Dữ liệu sử dụng là tập sự kiện phân tích web thực tế từ chuẩn **ClickBench**, trích xuất 12 cột số/ngày/giờ có kiểu dữ liệu cố định (đúng 44 byte/dòng).

### 4 Giả thuyết khoa học cần kiểm chứng (Research Hypotheses):
1. **Giả thuyết H1 (Sorting Key & Granule Pruning — E1)**: Đặt đúng cột lọc có độ chọn lọc cao làm tiền tố trong `ORDER BY` sẽ cho phép chỉ mục chính thưa (`primary.idx`) loại bỏ hầu hết các hạt dữ liệu (granules) không liên quan, giúp giảm số lượng dòng giải nén và tăng tốc truy vấn tương ứng với tỷ lệ cắt tỉa.
2. **Giả thuyết H2 (Granularity Trade-off — E2)**: Thu hẹp độ mịn hạt dữ liệu ($g = 2048$ thay vì $g = 8192$) giúp cắt tỉa chính xác hơn ở các truy vấn lọc hẹp, nhưng làm phình to kích thước chỉ mục trong RAM và số lượng marks trên đĩa; đồng thời không mang lại lợi ích cho các truy vấn quét phạm vi rộng do tăng chi phí giải nén overhead.
3. **Giả thuyết H3 (Batch Ingestion & Background Merges — E3)**: Tăng kích thước lô nạp (Batch size từ 10k lên 1M dòng) sẽ giảm số lượng data parts ban đầu sinh ra, giảm số lượt hợp nhất nền (background merges) và hệ số phóng đại đọc ghi (`merge_row_amplification`), từ đó tối ưu hóa tốc độ ghi tổng thể.
4. **Giả thuyết H4 (Columnar vs Row-oriented & Multi-DBMS Comparison — Ch4)**: Kiến trúc lưu trữ hướng cột phân đoạn kết hợp nén khối LZ4 và thực thi SIMD vector hóa của ClickHouse MergeTree sẽ vượt trội áp đảo kiến trúc Heap + B-tree / BRIN của PostgreSQL (ít nhất một bậc độ lớn về tốc độ quét phân tích và tiết kiệm dung lượng đĩa).

---

## 2. THIẾT KẾ ĐỐI CHỨNG VÀ PHÂN CÔNG THỰC NGHIỆM

| Mã | Người phụ trách | Biến độc lập (Thay đổi) | Biến phụ thuộc (Đo đạc) | Quy mô dữ liệu | Điều kiện cố định (Kiểm soát) |
|:---:|:---|:---|:---|:---:|:---|
| **E1** | **Nguyễn Thị Ngọc Hà** | Khóa $K0$ `tuple()`; $K1$ `(CounterID, EventDate)`; $K2$ `(EventDate, CounterID)` | `client_ms`, `server_ms`, `read_rows`, `selected_marks`, `speedup` | 1M, 3M, 10M (Calibration); **30M** (Kiểm chứng) | $g = 8192$, 1 part (`OPTIMIZE FINAL`), `CODEC(LZ4)`, Wide Part, 4 threads |
| **E2** | **Võ Hoài Anh Tuấn** | Độ mịn $g \in \{2048, 8192, 32768\}$ | `marks`, `primary_key_bytes_in_memory`, `marks_bytes`, `read_rows`, `server_ms` | 1M (Pilot); **30M** (Chính thức) | Khóa $K1$, 1 part (`OPTIMIZE FINAL`), `CODEC(LZ4)`, Wide Part, 4 threads |
| **E3** | **Võ Anh Tài** | Cỡ lô $\in \{10\text{k}, 100\text{k}, 1\text{M}\}$ dòng/request | $T_{ACK}$, số part cực đại, số lần merge, `merge_row_amplification` | 1M (Pilot); **30M** (Chính thức, 3 vòng nạp luân phiên) | Khóa $K1$, $g = 8192$, merge nền tự nhiên (không ép `FINAL`), 1 insert thread |
| **Ch4** | **Cả nhóm** | ClickHouse ($K0, K1$) vs PostgreSQL 18.6 (Heap, BRIN, B-tree) | Latency truy vấn ($W0..W4$), dung lượng bảng, dung lượng chỉ mục | **30M** dòng ClickBench | Cùng phần cứng, 4 luồng, bộ nhớ khống chế tương đương |
| **Ch5** | **Võ Anh Tài** | PoC Streaming Clickstream: Bảng thô vs `AggregatingMergeTree`, Compact vs Wide | Độ trễ Dashboard, throughput 10k eps, sai số HLL12, tải đồng thời $C=1..128$ | **36M** sự kiện clickstream | Micro-batch 500 ms, `SimpleAggregateFunction`, $g = 256$ |

---

## 3. BỘ TRUY VẤN CHUẨN HÓA (WORKLOAD MATRIX)

Bộ truy vấn sử dụng cùng biểu thức chiếu `SELECT count(), sum(ResolutionWidth)` để buộc hệ quản trị phải giải mã và đọc dữ liệu số học từ tệp cột, không thể hoàn thành chỉ bằng metadata:

| Mã Case | Mệnh đề lọc `WHERE` | Vai trò trong đối chứng khoa học | Kỳ vọng cắt tỉa |
|:---:|:---|:---|:---|
| **W0** | Không có mệnh đề `WHERE` | Full-scan đối chứng cơ sở (Baseline scan) | Không cắt tỉa (Pruning = 0%) trên mọi khóa |
| **W1** | `WHERE CounterID = 3258` | Phù hợp cột đầu khóa $K1$, kiểm tra tìm kiếm nhị phân | Cắt tỉa cực đại trên $K1$ (> 99%), kém hơn trên $K2$ |
| **W2** | `WHERE EventDate >= '2013-07-15' AND EventDate < '2013-07-23'` | Phù hợp cột đầu khóa $K2$, lọc phạm vi tuần | Cắt tỉa tốt hơn trên $K2$ (~61%) so với $K1$ (~52%) |
| **W3** | `WHERE CounterID = 3258 AND EventDate >= '2013-07-15' AND ...` | Lọc kết hợp 2 cột, kiểm tra tiền tố phức hợp | Cắt tỉa sâu nhất trên $K1$ (> 99,9%) |
| **W4** | `WHERE RegionID = 225` | Đối chứng tiêu cực (Negative control) ngoài khóa | Buộc full-scan trên cả $K0, K1, K2$ để đo baseline lọc |

---

## 4. QUY TRÌNH THỰC HIỆN VÀ PHƯƠNG PHÁP KIỂM ĐỊNH THỐNG KÊ

### 4.1. Quy trình đo lường nghiêm ngặt
Mỗi ô thực nghiệm (cell) tuân thủ quy trình đo đạc 12 lượt:
1. **2 lượt khởi động (Warmup runs)**: Nhằm nạp metadata tệp vào bộ nhớ, kết quả bị hủy bỏ và không đưa vào tập số liệu thống kê.
2. **10 lượt đo lường chính thức (Measured runs)**: Ghi nhận thời gian chi tiết từ cả phía Client (`client_ms`) và phía Server (`server_ms`).
3. Sử dụng các chỉ số thống kê bền vững: **Trung vị (Median)** và **Khoảng tứ phân vị (IQR = Q3 - Q1)** để loại trừ ảnh hưởng của các ngoại lai ngẫu nhiên do hệ điều hành.

### 4.2. Phương pháp kiểm định thống kê phi tham số (Mann-Whitney U Test)
Vì dữ liệu độ trễ mạng và CPU thường không tuân theo phân bố chuẩn (non-normal distribution), nghiên cứu áp dụng kiểm định phi tham số **Mann-Whitney U Test** (với 50.000 hoán vị ngẫu nhiên) để kiểm tra giả thuyết thống kê:
- **Giả thuyết $H_0$**: Phân bố thời gian thực thi của cấu hình tối ưu ($K1$) và cấu hình cơ sở ($K0$) là hoàn toàn đồng nhất.
- **Giả thuyết đối $H_1$**: Phân bố thời gian thực thi của $K1$ nhỏ hơn có ý nghĩa thống kê so với $K0$.
- **Ngưỡng bác bỏ**: Mức ý nghĩa $\alpha = 0,05$. Kết quả thực tế $p = 0,00002 < 0,001$ khẳng định sự khác biệt có ý nghĩa thống kê ở mức độ tin cậy $99,999\%$.

---

## 5. MÔ HÌNH HỒI QUY TUYẾN TÍNH DỰ BÁO ĐỘ TRỄ

Dựa trên cơ chế quét hạt dữ liệu, nghiên cứu xây dựng mô hình dự báo thời gian thực thi truy vấn:
$$T_{\text{pred}} = \alpha + \beta \cdot R_{\text{est}}$$
Trong đó:
- $R_{\text{est}} = \min(N, \text{selected\_marks} \times g)$: Số dòng ước tính phải nạp từ đĩa.
- $\alpha$: Chi phí khởi tạo truy vấn (AST parsing, thread scheduling).
- $\beta$: Chi phí biên trên mỗi dòng quét và tính toán SIMD.

**Quy trình đóng băng mô hình**:
1. Huấn luyện mô hình Least Squares độc lập trên 450 số đo từ các tập 1M, 3M, 10M.
2. Đóng băng trọng số $\alpha, \beta$ và lưu mã băm SHA-256 vào tệp `model.json`.
3. Dự báo trước thời gian chạy cho 15 kịch bản trên tập 30M và lưu vào `forecast.json` **trước khi thực hiện đo đạc thực tế**.
4. Đo đạc tập 30M và tính sai số phần trăm tuyệt đối: $\text{APE} = \frac{|T_{\text{pred}} - T_{\text{actual}}|}{T_{\text{actual}}} \times 100\%$.

---

## 6. QUY ĐỊNH BẢO ĐẢM TOÀN VẸN VÀ BÀN GIAO KẾT QUẢ

1. **Khóa dữ liệu**: Toàn bộ 30 shard Parquet và RowBinary phải trùng khớp mã băm SHA-256 trong `manifests/hits30m.lock.json`.
2. **Không dùng chung database**: Mỗi máy tính vận hành trên database riêng biệt (`mtr_<member>_<machine>_<run>`). Tuyệt đối không chia sẻ kết quả trung gian giữa các máy để tính speedup chéo.
3. **Lưu trữ hồ sơ thực nghiệm**: Toàn bộ DDL, SQL, kế hoạch EXPLAIN, raw queries CSV và cấu hình môi trường phải được đóng gói vào `share_results.zip` và lưu bản sạch trong thư mục `artifacts/`.

---

## 7. LIÊN HỆ CÁC TÀI LIỆU KHÁC

- [Tài liệu Bổ sung Mã nguồn](file:///D:/demo/clickhouse-mergetree-study/docs/TAI_LIEU_BO_SUNG_MA_NGUON.md)
- [Tài liệu Bổ sung Dữ liệu](file:///D:/demo/clickhouse-mergetree-study/docs/TAI_LIEU_BO_SUNG_DU_LIEU.md)
- [Tài liệu Bổ sung Kịch bản Demo](file:///D:/demo/clickhouse-mergetree-study/docs/TAI_LIEU_BO_SUNG_KICH_BAN_DEMO.md)
- [Tài liệu Bổ sung Kết quả Thực nghiệm](file:///D:/demo/clickhouse-mergetree-study/docs/TAI_LIEU_BO_SUNG_KET_QUA_THUC_NGHIEM.md)
- [Biên bản Nghiệm thu Kỹ thuật](file:///D:/demo/clickhouse-mergetree-study/docs/VALIDATION.md)
