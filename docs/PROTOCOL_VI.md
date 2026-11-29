# QUY CHUẨN GIAO THỨC THỰC NGHIỆM CHUẨN HÓA (STANDARDIZED BENCHMARK PROTOCOL)

> **Học phần**: Hệ quản trị Cơ sở dữ liệu (DBMS) — INT3202  
> **Đề tài**: Nghiên cứu MergeTree trong ClickHouse: Đánh giá tác động của Sorting Keys, Index Granularity, Background Merges và so sánh với PostgreSQL  
> **Nhóm thực hiện**: INT3202_I_GROUP_8 (Hà – Tuấn – Tài)  
> **Phiên bản giao thức**: `mergetree-v2` (Đồng bộ Báo cáo Nghiên cứu `[dbms] final 5`)

---

## 1. NGUYÊN TẮC CỐT LÕI VÀ MÔI TRƯỜNG THỰC NGHIỆM

Giao thức này quy định thiết kế đối chứng, tập dữ liệu, các thiết lập hệ thống cố định và định nghĩa chỉ số đo lường cho các thực nghiệm **E1–E3** ở Chương 3. Phần đối chiếu với PostgreSQL ở Chương 4 sử dụng cấu hình riêng tại [`configs/comparison.json`](../configs/comparison.json) và được dẫn trong [mục lục Chương 4](../chapter-4/README.md).

### 1.1. Nguyên tắc cô lập biến (Isolation of Variables)
- **Tách biệt pha ghi và pha đọc**: Khi khảo sát hiệu năng truy vấn $SELECT$ (E1, E2), toàn bộ dữ liệu phải được hợp nhất thành **1 active Wide part duy nhất** (`active_parts = 1`) để loại bỏ hoàn toàn nhiễu do phân mảnh dữ liệu. Khi khảo sát quá trình ghi $INSERT$ (E3), cơ chế hợp nhất nền tự nhiên (*background merges*) được giữ nguyên bản, không can thiệp bằng lệnh cưỡng bức `OPTIMIZE FINAL` hay `STOP MERGES`.
- **Cố định môi trường phần mềm**: ClickHouse `26.10.3.7`, PostgreSQL `18.6`, DuckDB `2.0.1`, Python `>= 3.10` trên nền tảng Ubuntu/WSL2.
- **Vô hiệu hóa các cơ chế tối ưu hóa phụ trợ**:
  - Tắt toàn bộ bộ nhớ đệm: `use_query_cache = 0`, `query_plan_enable_optimizations = 0`.
  - Tắt tối ưu hóa điều kiện tự động: `enable_early_constant_folding = 0`.
  - Tắt chỉ mục nhảy bước và chiếu trước: `use_skip_indexes = 0`, `optimize_use_projections = 0`.
  - Tắt cơ chế đọc theo thứ tự: `optimize_read_in_order = 0`, `optimize_aggregation_in_order = 0`.
  - Khống chế tài nguyên: `max_threads = 4`, `max_insert_threads = 1`, `max_memory_usage = 2000000000` (~2 GB RAM).

---

## 2. MA TRẬN ĐỐI CHỨNG THỰC NGHIỆM (E1 – E2 – E3)

| Thực nghiệm | Biến độc lập thay đổi | Quy mô dữ liệu | Biến kiểm soát (Cố định) | Mục tiêu kiểm chứng |
|:---|:---|:---|:---|:---|
| **E1: Sorting Key** | - $K0 = \text{tuple()}$ (Không khóa)<br>- $K1 = (\text{CounterID}, \text{EventDate})$<br>- $K2 = (\text{EventDate}, \text{CounterID})$ | 1M, 3M, 10M (Hiệu chuẩn)<br>**30M** (Kiểm chứng) | - $g = 8192$<br>- `1 active Wide part`<br>- Nén LZ4 | Đánh giá khả năng cắt tỉa của sparse primary index và ảnh hưởng của thứ tự cột trong khóa sắp xếp. |
| **E2: Index Granularity** | - $g = 2048$ (Mịn cao)<br>- $g = 8192$ (Mặc định)<br>- $g = 32768$ (Thô) | Pilot 1M<br>**30M** (Chính thức) | - Khóa $K1$<br>- `1 active Wide part`<br>- Nén LZ4<br>- `index_granularity_bytes = 0` | Đánh giá sự đánh đổi (trade-off) giữa khả năng cắt tỉa granule, kích thước bộ nhớ RAM của primary index và độ trễ đọc. |
| **E3: Batch Ingestion** | - Cỡ lô $B = 10.000$ dòng<br>- Cỡ lô $B = 100.000$ dòng<br>- Cỡ lô $B = 1.000.000$ dòng | Pilot 1M<br>**30M** (3 đợt $\times$ 3 vòng) | - Khóa $K1$, $g = 8192$<br>- Hợp nhất nền tự nhiên<br>- Nén LZ4, `async_insert = 0` | Đánh giá tốc độ nạp (rows/s), số lượng parts sinh ra, số chu kỳ merge nền và hệ số khuếch đại ghi (Write Amplification). |

---

## 3. BỘ TRUY VẤN CHUẨN HÓA (W0 – W4)

Các truy vấn đều sử dụng chung phép tính tổng hợp `SELECT count(), sum(ResolutionWidth)` để buộc hệ thống phải giải nén dữ liệu vật lý và đọc qua bộ lọc:

| Mã truy vấn | Câu lệnh điều kiện `WHERE` | Bản chất lọc dữ liệu | Kỳ vọng cắt tỉa hạt (Pruning) |
|:---:|:---|:---|:---|
| **W0** | *Không có điều kiện WHERE* | Quét toàn bảng (Full Table Scan) | 0% (Đọc toàn bộ 3.663 marks / 30M dòng) |
| **W1** | `WHERE CounterID = 3258` | Phù hợp cột đầu khóa $K1$, kiểm tra tìm kiếm nhị phân | Cắt tỉa cực đại trên $K1$ (> 99%), kém hơn trên $K2$ |
| **W2** | `WHERE EventDate >= '2013-07-15' AND EventDate < '2013-07-23'` | Phù hợp cột đầu khóa $K2$, lọc phạm vi tuần | Cắt tỉa tốt hơn trên $K2$ (~61%) so với $K1$ (~52%) |
| **W3** | `WHERE CounterID = 3258 AND EventDate >= '2013-07-15' AND EventDate < '2013-07-23'` | Lọc kết hợp 2 cột, kiểm tra tiền tố phức hợp | Cắt tỉa sâu nhất trên $K1$ (> 99,9%) |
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

## 5. ĐỊNH NGHĨA CHỈ SỐ ĐO LƯỜNG

| Nhóm chỉ số | Ký hiệu | Công thức / Định nghĩa kỹ thuật | Đơn vị tính |
|:---|:---:|:---|:---:|
| **Tỷ lệ cắt tỉa hạt** (E1, E2) | $P_{\text{granule}}$ | $1 - \frac{\text{selected\_marks}}{\text{total\_marks}}$ | $\%$ |
| **Thời gian thực thi** (E1, E2) | $T_{\text{client}}$ | $\text{Median}(\text{run}_3 \dots \text{run}_{12})$, kèm $\text{IQR} = Q_3 - Q_1$ | $\text{ms}$ |
| **Dung lượng đọc đĩa** (E1, E2) | $\Delta_{\text{read\_MiB}}$ | $\frac{\text{read\_bytes}}{1024^2}$ | $\text{MiB}$ |
| **Độ ổn định phép đo** | $\text{Jitter}_{\text{IQR}}$ | $\frac{\text{IQR}}{\text{Median}} \times 100\%$ | $\%$ |
| **Tốc độ nạp dữ liệu** (E3) | $R_{\text{ingest}}$ | $\frac{N_{\text{rows}}}{T_{\text{wall}}}$ | $\text{dòng/giây}$ |
| **Khuếch đại ghi** (E3) | $A_{\text{write}}$ | $\frac{\sum \text{bytes\_written}}{\text{uncompressed\_bytes}}$ | $\text{lần}$ |

---

## 6. MÔ HÌNH HỒI QUY TUYẾN TÍNH DỰ BÁO ĐỘ TRỄ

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

## 7. QUY ĐỊNH BẢO ĐẢM TOÀN VẸN VÀ BÀN GIAO KẾT QUẢ

1. **Khóa dữ liệu**: Toàn bộ 30 shard Parquet và RowBinary phải trùng khớp mã băm SHA-256 trong `manifests/hits30m.lock.json`.
2. **Không dùng chung database**: Mỗi máy tính vận hành trên database riêng biệt (`mtr_<member>_<machine>_<run>`). Tuyệt đối không chia sẻ kết quả trung gian giữa các máy để tính speedup chéo.
3. **Lưu trữ hồ sơ thực nghiệm**: Toàn bộ DDL, SQL, kế hoạch EXPLAIN, raw queries CSV và cấu hình môi trường phải được đóng gói vào `share_results.zip` và lưu bản sạch trong thư mục `artifacts/`.

---

## 8. HỆ THỐNG TÀI LIỆU LIÊN KẾT

- [Mục lục Chương 2](../chapter-2/README.md)
- [Mục lục Chương 3](../chapter-3/README.md)
- [Mục lục Chương 4](../chapter-4/README.md)
- [Tài liệu Bổ sung Mã nguồn](file:///D:/demo/clickhouse-mergetree-study/docs/TAI_LIEU_BO_SUNG_MA_NGUON.md)
- [Tài liệu Bổ sung Dữ liệu](file:///D:/demo/clickhouse-mergetree-study/docs/TAI_LIEU_BO_SUNG_DU_LIEU.md)
- [Tài liệu Bổ sung Kịch bản Demo](file:///D:/demo/clickhouse-mergetree-study/docs/TAI_LIEU_BO_SUNG_KICH_BAN_DEMO.md)
- [Tài liệu Bổ sung Kết quả Thực nghiệm](file:///D:/demo/clickhouse-mergetree-study/docs/TAI_LIEU_BO_SUNG_KET_QUA_THUC_NGHIEM.md)
- [Biên bản Nghiệm thu Kỹ thuật](file:///D:/demo/clickhouse-mergetree-study/docs/VALIDATION.md)
