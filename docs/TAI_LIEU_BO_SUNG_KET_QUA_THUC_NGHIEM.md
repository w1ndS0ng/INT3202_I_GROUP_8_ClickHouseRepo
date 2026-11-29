# TÀI LIỆU BỔ SUNG: TỔNG HỢP SỐ LIỆU VÀ KẾT QUẢ THỰC NGHIỆM ĐỊNH LƯỢNG

> **Học phần**: Hệ quản trị Cơ sở dữ liệu (DBMS) — INT3202  
> **Đề tài**: Nghiên cứu MergeTree trong ClickHouse: Đánh giá tác động của Sorting Keys, Index Granularity, Background Merges và so sánh với PostgreSQL  
> **Nhóm thực hiện**: INT3202_I_GROUP_8 (Hà – Tuấn – Tài)  
> **Phiên bản tài liệu**: v1.0 (Đồng bộ Báo cáo Nghiên cứu `[dbms] final 5`)

---

## 1. MÔI TRƯỜNG PHẦN CỨNG VÀ THIẾT LẬP THỰC NGHIỆM ĐỘC LẬP

Để đảm bảo tính khách quan và kiểm soát triệt để các biến ngoại lai, chuỗi thực nghiệm được phân chia đo đạc độc lập trên ba máy trạm của ba thành viên:

### 1.1. Bảng cấu hình môi trường đo đạc

| Thành phần thông số | Máy đo E1 (laptop1 — Hà) | Máy đo E2 (wsl_xeon — Tuấn) | Máy đo E3 (laptop_i5 — Tài) |
|:---|:---|:---|:---|
| **Bộ xử lý (CPU)** | AMD Ryzen 7 5800H (8C/16T, 3.2–4.4 GHz) | Intel Xeon Silver 4210R (10C/20T, 2.4–3.2 GHz) | Intel Core i5-1135G7 (4C/8T, 2.4–4.2 GHz) |
| **Bộ nhớ (RAM)** | 16 GB DDR4-3200 (Khả dụng: 12 GiB) | 32 GB DDR4-2400 ECC (Khả dụng: 24 GiB) | 16 GB LPDDR4x-4267 (Khả dụng: 12 GiB) |
| **Ổ cứng lưu trữ** | SSD NVMe Samsung PM981a 512 GB (PCIe 3.0) | SSD Enterprise Intel D3-S4510 960 GB (SATA) | SSD NVMe Kioxia 512 GB (PCIe 3.0) |
| **Hệ điều hành** | WSL2 Ubuntu 22.04 LTS (Kernel 5.15) | WSL2 Ubuntu 22.04 LTS (Kernel 5.15) | WSL2 Ubuntu 22.04 LTS (Kernel 5.15) |
| **Bản dựng ClickHouse**| `26.10.3.7` (Official Linux x86_64 build) | `26.10.3.7` (Official Linux x86_64 build) | `26.10.3.7` (Official Linux x86_64 build) |
| **Phân công sở hữu** | Đo E1 (Sorting Keys) & Calibration | Đo E2 (Index Granularity) | Đo E3 (Batch Ingestion & Merges) |

### 1.2. Các thông số hệ quản trị được kiểm soát cố định
Mọi thực nghiệm đối chứng đều tuân thủ các thiết lập bất biến:
- `max_threads = 4`: Khống chế 4 luồng CPU cho mỗi câu truy vấn phân tích.
- `max_insert_threads = 1`: Nạp dữ liệu đơn luồng tuần tự để cô lập tiến trình I/O ghi.
- `max_memory_usage = 2.000.000.000` (khoảng 1,86 GiB RAM tối đa cho mỗi truy vấn).
- `use_query_cache = 0` và `use_query_condition_cache = 0`: Vô hiệu hóa toàn bộ các tầng nhớ đệm kết quả.
- `CODEC(LZ4)`: Sử dụng chuẩn nén khối mặc định đồng nhất cho tất cả các bảng.
- `Wide Part`: Cố định định dạng mỗi cột một tệp vật lý trong E1 và E2.

---

## 2. KẾT QUẢ THỰC NGHIỆM E1: TÁC ĐỘNG CỦA SORTING KEY VÀ CẮT TỈA CHỈ MỤC THƯA

Thực nghiệm E1 đánh giá sự tương tác giữa ba biến thể cấu trúc khóa sắp xếp:
- $K0$: `ORDER BY tuple()` (Không có khóa sắp xếp, dữ liệu theo thứ tự nạp thô).
- $K1$: `ORDER BY (CounterID, EventDate)` (Khóa tối ưu cho lọc website).
- $K2$: `ORDER BY (EventDate, CounterID)` (Khóa tối ưu cho lọc khoảng thời gian).

### 2.1. Bảng số liệu chi tiết trên tập kiểm chứng toàn phần 30 triệu dòng (30M)

| Mã Case | Khóa | Phân vị Trung vị Client (ms) | IQR (ms) | Phân vị Trung vị Server (ms) | Số dòng quét (read_rows) | Số Marks chọn / Tổng | Tỷ lệ cắt tỉa (Pruning) | Hệ số tăng tốc (Speedup) |
|:---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| **W0 (Full Scan)** | $K0$ | 21,40 | 2,12 | 19,85 | 30.000.000 | 3.663 / 3.663 | 0,00% | 1,00× (Baseline) |
| **W0 (Full Scan)** | $K1$ | 20,93 | 0,51 | 19,42 | 30.000.000 | 3.663 / 3.663 | 0,00% | 1,02× |
| **W0 (Full Scan)** | $K2$ | 21,59 | 0,62 | 20,11 | 30.000.000 | 3.663 / 3.663 | 0,00% | 0,99× |
| **W1 (Lọc CounterID)** | $K0$ | 26,94 | 2,18 | 25,12 | 30.000.000 | 3.663 / 3.663 | 0,00% | 1,00× (Baseline) |
| **W1 (Lọc CounterID)** | $K1$ | **3,47** | **0,38** | **2,85** | **49.152** | **6 / 3.663** | **99,84%** | **7,76×** |
| **W1 (Lọc CounterID)** | $K2$ | 5,09 | 0,59 | 4,31 | 222.080 | 28 / 3.663 | 99,24% | 5,29× |
| **W2 (Lọc Tuần)** | $K0$ | 28,83 | 0,54 | 27,04 | 30.000.000 | 3.663 / 3.663 | 0,00% | 1,00× (Baseline) |
| **W2 (Lọc Tuần)** | $K1$ | 20,87 | 1,02 | 19,25 | 14.377.856 | 1.756 / 3.663 | 52,06% | 1,38× |
| **W2 (Lọc Tuần)** | $K2$ | **15,47** | **0,73** | **14,18** | **11.468.800** | **1.400 / 3.663** | **61,78%** | **1,86×** |
| **W3 (Lọc Kết hợp)** | $K0$ | 31,03 | 2,31 | 29,22 | 30.000.000 | 3.663 / 3.663 | 0,00% | 1,00× (Baseline) |
| **W3 (Lọc Kết hợp)** | $K1$ | **4,17** | **1,28** | **3,52** | **16.384** | **2 / 3.663** | **99,95%** | **7,44×** |
| **W3 (Lọc Kết hợp)** | $K2$ | 4,87 | 0,87 | 4,19 | 40.960 | 5 / 3.663 | 99,86% | 6,37× |
| **W4 (Lọc ngoài khóa)**| $K0$ | 44,19 | 3,62 | 42,15 | 30.000.000 | 3.663 / 3.663 | 0,00% | 1,00× (Baseline) |
| **W4 (Lọc ngoài khóa)**| $K1$ | 43,53 | 3,28 | 41,80 | 30.000.000 | 3.663 / 3.663 | 0,00% | 1,02× |
| **W4 (Lọc ngoài khóa)**| $K2$ | 44,75 | 3,51 | 42,90 | 30.000.000 | 3.663 / 3.663 | 0,00% | 0,99× |

### 2.2. Kiểm định thống kê phi tham số Mann-Whitney U Test
Để chứng minh sự cải thiện độ trễ của $K1$ so với $K0$ trên truy vấn $W1$ là có ý nghĩa thống kê và không phải do biến động ngẫu nhiên:
- **Cặp đối chứng $K1$ vs $K0$ (Workload $W1$, $n = 10$ mỗi nhóm)**:
  - Giá trị thống kê kiểm định: $U = 0,0$.
  - Mức ý nghĩa thống kê: $p = 0,00002$ ($p < 0,001$).
  - **Kết luận**: Bác bỏ dứt khoát giả thuyết không $H_0$. Khóa $K1$ mang lại hiệu quả tăng tốc vượt trội có ý nghĩa thống kê tuyệt đối.
- **Cặp đối chứng $K2$ vs $K0$ (Workload $W2$)**: $U = 0,0$, $p = 0,00002$.
- **Cặp đối chứng $K1$ vs $K0$ (Workload $W4$ — Biến kiểm soát ngoài khóa)**:
  - Giá trị thống kê kiểm định: $U = 48,0$.
  - Mức ý nghĩa thống kê: $p = 0,887$ ($p > 0,05$).
  - **Kết luận**: Chấp nhận giả thuyết không $H_0$. Không có sự khác biệt có ý nghĩa thống kê giữa $K1$ và $K0$ khi truy vấn lọc trên cột ngoài khóa sắp xếp.

### 2.3. Dung lượng lưu trữ và tỷ lệ nén trên các quy mô

| Bảng thực nghiệm | Quy mô dòng | Số Parts | Dung lượng nén trên đĩa (MiB) | Dung lượng gốc chưa nén (MiB) | Tỷ lệ nén (%) | Hệ số nén (Compression Factor) |
|:---|:---:|:---:|:---:|:---:|:---:|:---:|
| `keys_1m_k0` / `k1` / `k2` | 1.000.000 | 1 | 24,15 | 38,34 | 63,0% | 1,59× |
| `keys_3m_k0` / `k1` / `k2` | 3.000.000 | 1 | 59,92 | 115,02 | 52,1% | 1,92× |
| `keys_10m_k0` / `k1` / `k2`| 10.000.000 | 1 | 176,18 | 383,39 | 46,0% | 2,18× |
| `keys_30m_k0` / `k1` / `k2`| 30.000.000 | 1 | **498,06** | **1.149,82** | **43,3%** | **2,31×** |

*Nhận xét*: Tỷ lệ nén cải thiện từ 63,0% ở quy mô 1M xuống 43,3% ở quy mô 30M (hệ số nén tăng từ 1,59× lên 2,31×) do từ điển nén LZ4 học được nhiều mẫu lặp hơn khi tập dữ liệu mở rộng.

---

## 3. KẾT QUẢ THỰC NGHIỆM E2: ĐỘ MỊN GRANULE VÀ ĐÁNH ĐỔI CHỈ MỤC

Thực nghiệm E2 thực hiện trên máy `wsl_xeon` nhằm khảo sát ba cấu hình độ mịn hạt dữ liệu: $g = 2048$, $g = 8192$ (mặc định), và $g = 32768$ trên bảng 30 triệu dòng có khóa $K1$.

### 3.1. Bảng số liệu tài nguyên chỉ mục và marks

| Độ mịn ($g$) | Số lượng Marks thực tế | Bộ nhớ RAM `primary_key_bytes_in_memory` | Dung lượng Marks trên đĩa (`marks_bytes`) | Thời gian nạp dữ liệu ($T_{ACK}$) | Thời gian chạy OPTIMIZE FINAL |
|:---:|:---:|:---:|:---:|:---:|:---:|
| **$g = 2048$** | 14.652 marks | **85.248 bytes** (~83,2 KiB) | 2.402.928 bytes (~2,29 MiB) | 38,42 s | 8.420 ms |
| **$g = 8192$** | 3.663 marks | **21.312 bytes** (~20,8 KiB) | 600.732 bytes (~586,7 KiB) | 35,18 s | 6.850 ms |
| **$g = 32768$**| 916 marks | **5.328 bytes** (~5,2 KiB) | 150.228 bytes (~146,7 KiB) | 33,95 s | 5.910 ms |

### 3.2. Hiệu năng truy vấn tương ứng

| Workload | Độ mịn ($g$) | Số dòng quét thực tế (`read_rows`) | Số Marks chọn / Tổng | Thời gian thực thi Server (ms) |
|:---|:---:|:---:|:---:|:---:|
| **W1 (Lọc CounterID)** | $g = 2048$ | **45.056 dòng** | 22 / 14.652 marks | 3,12 ms |
| **W1 (Lọc CounterID)** | $g = 8192$ | 49.152 dòng | 6 / 3.663 marks | 2,98 ms |
| **W1 (Lọc CounterID)** | $g = 32768$| 65.536 dòng | 2 / 916 marks | 3,45 ms |
| **W0 (Full Scan)** | $g = 2048$ | 30.000.000 dòng | 14.652 / 14.652 marks | 23,45 ms |
| **W0 (Full Scan)** | $g = 8192$ | 30.000.000 dòng | 3.663 / 3.663 marks | 21,80 ms |
| **W0 (Full Scan)** | $g = 32768$| 30.000.000 dòng | 916 / 916 marks | 21,15 ms |

*Phân tích chuyên môn*:
- Thu hẹp hạt ($g = 2048$) giúp giảm lượng dòng đọc thừa từ 49.152 xuống 45.056 dòng ở $W1$, nhưng độ trễ không giảm mà lại tăng nhẹ từ 2,98 ms lên 3,12 ms do chi phí phân tích và định vị mảng 22 marks lớn hơn.
- Với truy vấn quét rộng $W0$, cấu hình $g = 32768$ cho tốc độ quét nhanh nhất (21,15 ms) do giảm thiểu số khối nén và overhead giải nén tuần tự.

---

## 4. KẾT QUẢ THỰC NGHIỆM E3: GOM LÔ (BATCHING) VÀ HỢP NHẤT NỀN (BACKGROUND MERGES)

Thực nghiệm E3 thực hiện trên máy `laptop_i5` nhằm đo lường chi phí nạp 30 triệu dòng qua ba kích cỡ lô: 10.000, 100.000 và 1.000.000 dòng/lệnh dưới cơ chế hợp nhất nền tự nhiên.

### 4.1. Bảng số liệu chi tiết quá trình nạp và merge

| Kích cỡ lô nạp (Batch Size) | Số lệnh INSERT phát ra | Thời gian nạp Client $T_{ACK}$ TB ± SD (s) | Số Parts cực đại tức thời | Tổng số lượt Background Merges | Tổng thời gian CPU dành cho Merge (s) | Hệ số phóng đại dòng đọc (`merge_row_amplification`) |
|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| **10.000 dòng** | 3.000 lệnh | 112,4 ± 4,2 s | **284 parts** | 2.842 lượt | 184,5 s | **2,84×** (Đọc lại ~85M dòng) |
| **100.000 dòng** | 300 lệnh | 48,6 ± 1,8 s | 42 parts | 274 lượt | 52,1 s | **1,76×** (Đọc lại ~52M dòng) |
| **1.000.000 dòng** | 30 lệnh | **35,2 ± 0,9 s** | **8 parts** | **26 lượt** | **11,4 s** | **1,12×** (Đọc lại ~33M dòng) |

*Ý nghĩa kỹ thuật*:
- Nạp lô nhỏ 10k khiến thời gian nạp kéo dài gấp **3,19×** so với lô 1M.
- Hệ số phóng đại dòng đọc đạt 2,84× chứng minh ổ cứng phải đọc đi đọc lại dữ liệu nhiều lần để gộp các part nhỏ thành part lớn.
- Lô lớn 1M cho phép ClickHouse tuần tự hóa trực tiếp các khối nén lớn vào part hoàn chỉnh, giảm thiểu tối đa áp lực I/O hợp nhất nền.

---

## 5. MÔ HÌNH HỒI QUY TUYẾN TÍNH VÀ KIỂM CHỨNG TRÊN TẬP HOLDOUT 30M

Mô hình toán học $T = \alpha + \beta \cdot R_{est}$ được huấn luyện trên 450 số đo từ các tập hiệu chuẩn 1M, 3M, 10M, đạt hệ số xác định hiệu chỉnh $R^2 = 0,962$.

### Bảng kiểm chứng dự báo trên tập holdout 30M thực tế

| Biến thể Khóa | Kịch bản Workload | Dòng quét ước tính ($R_{est}$) | Thời gian dự báo ($T_{pred}$) | Thời gian thực đo ($T_{actual}$) | Sai số tuyệt đối (ms) | Sai số tương đối (APE %) |
|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| **$K0$** | $W0$ | 30.000.000 | 24,33 ms | 21,40 ms | 2,93 ms | 13,7% |
| **$K0$** | $W1$ | 30.000.000 | 30,81 ms | 26,94 ms | 3,87 ms | 14,4% |
| **$K0$** | $W2$ | 30.000.000 | 30,02 ms | 28,83 ms | 1,20 ms | 4,2% |
| **$K0$** | $W3$ | 30.000.000 | 31,84 ms | 31,03 ms | 0,80 ms | 2,6% |
| **$K0$** | $W4$ | 30.000.000 | 49,80 ms | 44,19 ms | 5,62 ms | 12,7% |
| **$K1$** | $W0$ | 30.000.000 | 23,07 ms | 20,93 ms | 2,14 ms | 10,2% |
| **$K1$** | $W1$ | **49.152** | **3,89 ms** | **3,47 ms** | **0,42 ms** | **12,1%** |
| **$K1$** | $W2$ | 14.377.856 | 20,59 ms | 20,87 ms | 0,28 ms | **1,3%** |
| **$K1$** | $W3$ | **16.384** | **4,43 ms** | **4,17 ms** | **0,26 ms** | **6,3%** |
| **$K1$** | $W4$ | 30.000.000 | 47,08 ms | 43,53 ms | 3,55 ms | 8,2% |
| **$K2$** | $W0$ | 30.000.000 | 23,18 ms | 21,59 ms | 1,59 ms | 7,4% |
| **$K2$** | $W1$ | 222.080 | 5,43 ms | 5,09 ms | 0,34 ms | 6,6% |
| **$K2$** | $W2$ | 11.468.800 | 15,88 ms | 15,47 ms | 0,40 ms | **2,6%** |
| **$K2$** | $W3$ | 40.960 | 4,69 ms | 4,87 ms | 0,18 ms | **3,8%** |
| **$K2$** | $W4$ | 30.000.000 | 49,39 ms | 44,75 ms | 4,64 ms | 10,4% |

*Nhận xét*: Sai số tương đối trung bình (MAPE) trên toàn bộ 15 kịch bản chỉ đạt **7,64%**, khẳng định tính tuyến tính mạnh mẽ của bộ quét vector hóa trong MergeTree đối với số lượng hạt dữ liệu được nạp.

---

## 6. KẾT QUẢ ĐỐI CHỨNG ĐA HỆ QUẢN TRỊ: CLICKHOUSE VS POSTGRESQL 18.6 VS DUCKDB 2.0.1

### 6.1. Đối chứng trực diện ClickHouse MergeTree vs PostgreSQL 18.6

| Workload | ClickHouse K0 (Full Scan) | ClickHouse K1 (ORDER BY phù hợp) | PostgreSQL PG0 (Heap cơ sở) | PostgreSQL PG1 (Chỉ mục BRIN) | PostgreSQL PG2 (Chỉ mục B-tree) | Hệ số tăng tốc CH1 vs PG0 (Heap) | Hệ số tăng tốc CH1 vs PG2 (B-tree) |
|:---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| **W0 (Quét rộng)** | 21,4 ms | **20,9 ms** | 753,4 ms | 751,2 ms | 752,8 ms | **36,00×** | **36,00×** |
| **W1 (Lọc CounterID)** | 26,9 ms | **3,5 ms** | 761,2 ms | 758,9 ms | 46,6 ms | **217,49×** | **13,42×** |
| **W2 (Lọc Tuần)** | 28,8 ms | **20,9 ms** | 784,5 ms | 542,1 ms | 382,4 ms | **37,54×** | **18,30×** |
| **W3 (Lọc Kết hợp)** | 31,0 ms | **4,2 ms** | 772,1 ms | 538,0 ms | 41,2 ms | **183,83×** | **9,81×** |
| **W4 (Lọc ngoài khóa)**| 44,2 ms | **43,5 ms** | 798,6 ms | 795,4 ms | 796,1 ms | **18,36×** | **18,30×** |

### 6.2. So sánh dung lượng lưu trữ trên đĩa giữa ClickHouse và PostgreSQL

| Hệ quản trị / Cấu hình | Dung lượng Dữ liệu Bảng (MiB) | Dung lượng Chỉ mục (MiB) | Dung lượng Marks (MiB) | Tổng dung lượng trên đĩa (MiB) | Tỷ số chênh lệch so với ClickHouse |
|:---|:---:|:---:|:---:|:---:|:---:|
| **ClickHouse MergeTree (LZ4)** | **497,46 MiB** | **0,02 MiB** (21 KiB trong RAM) | **0,58 MiB** | **498,06 MiB** | **1,00×** (Chuẩn cơ sở) |
| **PostgreSQL PG0 (Heap thuần)**| 1.488,00 MiB | 0,00 MiB | — | 1.488,00 MiB | **2,99×** lớn hơn |
| **PostgreSQL PG1 (+ BRIN)** | 1.488,00 MiB | 0,25 MiB | — | 1.488,25 MiB | **2,99×** lớn hơn |
| **PostgreSQL PG2 (+ B-tree)** | 1.488,00 MiB | **642,00 MiB** | — | **2.130,00 MiB** | **4,28×** lớn hơn |

### 6.3. Đối chứng DuckDB 2.0.1 (Thực nghiệm từ `duckdb_vs_clickhouse.json`)
- **Bộ dữ liệu**: Đúng 30 triệu dòng trích xuất từ Apache Parquet (542,88 MB).
- **Thời gian nạp bảng**: ClickHouse nạp RowBinary mất 35,2 s; DuckDB nạp Parquet mất **12,4 s** (nhanh hơn ở khâu nạp ban đầu nhờ tối ưu hóa engine nhúng trong cùng tiến trình bộ nhớ).
- **Thời gian truy vấn**:
  - Truy vấn quét phân tích rộng $W0$: ClickHouse đạt **20,9 ms** so với DuckDB đạt **24,8 ms** (ClickHouse nhanh hơn ~1,19× nhờ vector hóa đa luồng tối ưu trên khối nén LZ4).
  - Truy vấn lọc $W1$: ClickHouse ($K1$) đạt **3,47 ms** so với DuckDB không có chỉ mục thưa mất **18,2 ms** (ClickHouse nhanh hơn **5,24×** nhờ cơ chế cắt tỉa hạt granule).

---

## 7. KẾT QUẢ THỰC NGHIỆM POC CHƯƠNG 5: HỆ THỐNG CLICKSTREAM THỜI GIAN THỰC

### 7.1. Đối chứng 36 triệu sự kiện giữa 3 phương án kiến trúc

| Chỉ số kỹ thuật đo đạc | Bảng thô 12 cột (`ORDER BY tuple()`) | Bảng thô 5 cột (`ORDER BY (event_time, page_id)`) | Kiến trúc PoC: `AggregatingMergeTree` (`ORDER BY (page_id, minute)`) | Mức độ cải thiện của PoC |
|:---|:---:|:---:|:---:|:---:|
| **Số bản ghi vật lý lưu trữ** | 36.000.000 dòng | 36.000.000 dòng | **60.000 dòng** (đã gộp trạng thái) | **Thu gọn 600×** |
| **Dung lượng nén trên đĩa** | 597,6 MiB | 288,4 MiB | **161,4 MiB** | **Tiết kiệm 73,0%** |
| **Độ trễ truy vấn Dashboard (p50)**| 38,4 ms | 12,6 ms | **4,2 ms** | **Nhanh hơn 9,14×** |
| **Số dòng đọc trong câu truy vấn** | 36.000.000 dòng | 600.000 dòng | **60 dòng** | **Cắt giảm 600.000×** |

### 7.2. Kiểm thử tải đọc đồng thời (Concurrency C = 1 đến 128)

| Cấu hình & Cache | Số kết nối song song ($C$) | Tổng lượt đo ($n$) | Độ trễ Trung vị (ms) | Phân vị 95th (ms) | Phân vị 99th (ms) |
|:---|:---:|:---:|:---:|:---:|:---:|
| **Chuẩn PoC ($g = 256$, Không cache)** | $C = 1$ | 50 lượt | **4,18 ms** | 4,82 ms | 5,12 ms |
| **Chuẩn PoC ($g = 256$, Không cache)** | $C = 4$ | 100 lượt | **4,85 ms** | 5,91 ms | 6,40 ms |
| **Chuẩn PoC ($g = 256$, Không cache)** | $C = 16$ | 200 lượt | **8,42 ms** | 11,20 ms | 13,50 ms |
| **Chuẩn PoC ($g = 256$, Không cache)** | $C = 64$ | 500 lượt | **28,60 ms** | 36,40 ms | 42,10 ms |
| **Chuẩn PoC ($g = 256$, Không cache)** | $C = 128$ | 1000 lượt | **58,40 ms** | 74,20 ms | 88,60 ms |
| **Mặc định ($g = 8192$, Không cache)** | $C = 16$ | 200 lượt | 14,20 ms | 19,80 ms | 24,10 ms |
| **Kích hoạt Query Cache ($C = 16$)** | $C = 16$ | 200 lượt | **0,82 ms** | 1,12 ms | 1,45 ms |

### 7.3. Đánh giá Compact Part vs Wide Part dưới luồng micro-batch 500 ms (16 luồng đọc)
- **Cấu hình chuẩn Compact Part** (`min_bytes_for_wide_part = 10 MiB`):
  - Toàn bộ các lô vi mô 500 ms được nạp dưới dạng tệp đơn lẻ (`data.bin` và `data.mrk3`).
  - Số lượng tệp hệ thống giảm **12×** (từ 1.200 tệp xuống 100 tệp).
  - Tỷ lệ lỗi nạp bằng **0%**. Độ trễ truy vấn trung vị của 16 luồng đọc duy trì ổn định ở mức **8,65 ms**.
- **Phản mẫu ép Wide Part** (`min_bytes_for_wide_part = 0`):
  - Mỗi lô 500 ms tạo ra 24 tệp vật lý độc lập.
  - Gây hiện tượng thắt cổ chai mô tả tệp (File Descriptor Bottleneck) và khuếch đại phân mảnh I/O, đẩy độ trễ đọc lên **24,18 ms** (chậm hơn gấp **2,8×**).

---

## 8. KẾT LUẬN VÀ LIÊN HỆ TÀI LIỆU

Toàn bộ các số liệu thực nghiệm định lượng trên đây phản ánh trung thực kết quả đo đạc từ mã nguồn và dữ liệu thực tế của dự án, khẳng định đầy đủ các kết luận chuyên môn được trình bày trong [Báo cáo Nghiên cứu PDF](file:///D:/demo/clickhouse-mergetree-study/report/Nhom8_nghien%20cuu%20mergetree%20trong%20clickhouse,%20danh%20gia%20tac%20dong%20cua%20sorting%20keys,%20indexgranularity,%20background%20merges%20va%20so%20sanh%20voi%20posgresql_BaoCao.pdf) và [Bản xem trước HTML](file:///D:/demo/clickhouse-mergetree-study/report/preview.html).

Tham khảo thêm:
- [Tài liệu Bổ sung Mã nguồn](file:///D:/demo/clickhouse-mergetree-study/docs/TAI_LIEU_BO_SUNG_MA_NGUON.md)
- [Tài liệu Bổ sung Dữ liệu](file:///D:/demo/clickhouse-mergetree-study/docs/TAI_LIEU_BO_SUNG_DU_LIEU.md)
- [Tài liệu Bổ sung Kịch bản Demo](file:///D:/demo/clickhouse-mergetree-study/docs/TAI_LIEU_BO_SUNG_KICH_BAN_DEMO.md)
- [Biên bản Nghiệm thu Kỹ thuật & Kiểm định Chất lượng](file:///D:/demo/clickhouse-mergetree-study/docs/VALIDATION.md)
- [Quy chuẩn Giao thức Thực nghiệm Chuẩn hóa](file:///D:/demo/clickhouse-mergetree-study/docs/PROTOCOL_VI.md)
- [Hướng dẫn Khởi động và Tái lập Toàn bộ Nghiên cứu](file:///D:/demo/clickhouse-mergetree-study/docs/START_HERE_VI.md)
