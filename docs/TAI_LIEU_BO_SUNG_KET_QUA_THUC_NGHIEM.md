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

### 3.1. Bảng số liệu tài nguyên chỉ mục, marks và dung lượng đĩa (Bảng 3.4 trong báo cáo)

| Độ mịn ($g$) | Số lượng Marks thực tế | Bộ nhớ RAM `primary_key_bytes_in_memory` | Dung lượng Marks trên đĩa (`marks_bytes`) | Dữ liệu nén / Toàn bảng (MiB) | Thời gian nạp ($T_{ACK}$) / OPTIMIZE FINAL |
|:---:|:---:|:---:|:---:|:---:|:---:|
| **$g = 2.048$** | 14.649 marks | **87.894 B** (85,8 KiB) | 251.092 B (245,2 KiB) | 498,16 / 498,41 MiB | 10,749 s / 7.983,7 ms |
| **$g = 8.192$** | 3.663 marks | **21.978 B** (21,5 KiB) | 103.008 B (100,6 KiB) | 498,10 / 498,20 MiB | 14,384 s / 7.514,7 ms |
| **$g = 32.768$** | 916 marks | **5.496 B** (5,4 KiB) | 33.161 B (32,4 KiB) | 488,36 / 488,40 MiB (−2,0%) | 14,872 s / 7.245,1 ms |

### 3.2. Hiệu năng truy vấn tương ứng (`client_ms` trung vị, $n = 10$ lượt/tổ hợp)

| Workload | Độ mịn ($g$) | Số dòng quét thực tế (`read_rows`) | Số Marks chọn / Tổng (Pruning) | Trung vị `client_ms` (IQR) |
|:---|:---:|:---:|:---:|:---:|
| **W1 (Lọc CounterID)** | $g = 2.048$ | **40.960 dòng** | 20 / 14.649 (99,863%) | 3,75 ms (1,00 ms) |
| **W1 (Lọc CounterID)** | $g = 8.192$ | 49.152 dòng | 6 / 3.663 (99,836%) | **3,15 ms** (1,00 ms) |
| **W1 (Lọc CounterID)** | $g = 32.768$ | 98.304 dòng | 3 / 916 (99,672%) | 3,34 ms (0,71 ms) |
| **W2 (Lọc dải ngày)** | $g = 2.048$ | **12.780.416 dòng** | 6.241 / 14.649 (57,396%) | 35,08 ms (8,43 ms) |
| **W2 (Lọc dải ngày)** | $g = 8.192$ | 14.377.856 dòng | 1.756 / 3.663 (52,061%) | 35,85 ms (9,92 ms) |
| **W2 (Lọc dải ngày)** | $g = 32.768$ | 16.827.264 dòng | 514 / 916 (43,886%) | 36,70 ms (6,43 ms) |
| **W3 (Lọc kết hợp)** | $g = 2.048$ | **6.144 dòng** | 3 / 14.649 (99,980%) | 3,60 ms (0,19 ms) |
| **W3 (Lọc kết hợp)** | $g = 8.192$ | 16.384 dòng | 2 / 3.663 (99,945%) | **3,35 ms** (0,63 ms) |
| **W3 (Lọc kết hợp)** | $g = 32.768$ | 32.768 dòng | 1 / 916 (99,891%) | 3,61 ms (1,22 ms) |
| **W0 (Full Scan)** | $g = 2.048$ | 30.000.000 dòng | 14.649 / 14.649 (0,000%) | 34,78 ms (12,94 ms) |
| **W0 (Full Scan)** | $g = 8.192$ | 30.000.000 dòng | 3.663 / 3.663 (0,000%) | 38,76 ms (13,21 ms) |
| **W0 (Full Scan)** | $g = 32.768$ | 30.000.000 dòng | 916 / 916 (0,000%) | **33,45 ms** (6,59 ms) |

*Phân tích chuyên môn*:
- Toàn bộ **15/15 cặp kiểm định Mann–Whitney U** hai phía giữa $g \in \{2.048; 8.192; 32.768\}$ trên 5 workload đều cho $p \in [0{,}121; 1{,}000] > 0{,}05$ trên cấu hình RAM ấm (`wsl_xeon` 15,38 GiB RAM): thay đổi $g$ chưa tạo khác biệt có ý nghĩa thống kê về độ trễ trên bảng hẹp 44 B/dòng khi toàn bộ 498 MiB dữ liệu nằm trong OS Page Cache.
- Hạ xuống $g = 2.048$ tăng `4×` RAM chỉ mục (85,8 KiB) và số marks cần điều phối; ngược lại nâng lên $g = 32.768$ chỉ tiết kiệm `16,1 KiB` RAM và `9,74 MiB` (`2,0%`) đĩa nhưng đẩy `read_rows` tăng `+100%` (gấp `2,00×`) ở `W1/W3` và `+17,0%` (`+2,45M` dòng) ở `W2`.
- Do đó $g = 8.192$ là điểm cân bằng hợp lý cho bảng hẹp `44 B/dòng` (1 hạt `~352 KiB` khớp gọn dải khối nén vật lý `64 KiB–1 MiB`); ngược lại khi bản ghi chứa cột rộng nhiều KiB/dòng (như cột HLL ở Chương 5), hạ $g = 256$ mới phát huy hiệu quả rõ rệt.

---

## 4. KẾT QUẢ THỰC NGHIỆM E3: GOM LÔ (BATCHING) VÀ HỢP NHẤT NỀN (BACKGROUND MERGES)

Thực nghiệm E3 thực hiện trên máy `laptop_i5` (5,65 GiB RAM WSL2, `fsync_after_insert = 1`) qua 3 đợt $\times$ 3 vòng = **27 lượt nạp** ($n = 9$ lượt/cỡ lô) cho 30 triệu dòng ở 3 kích cỡ lô: 10.000, 100.000 và 1.000.000 dòng/lệnh dưới cơ chế hợp nhất nền tự nhiên.

### 4.1. Bảng số liệu chi tiết quá trình nạp và merge (Bảng 3.5 trong báo cáo)

| Kích cỡ lô nạp (Batch Size) | Số lệnh INSERT (`NewPart`) | Thời gian nạp $T_{ACK}$ TB ± SD (Med, s) | Số Parts (ACK $\to$ ổn định) | TB số lượt `MergeParts` | Tổng $\Sigma\text{dur}$ Merge (s) | Hệ số đọc lặp $\Sigma r / N$ |
|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| **10.000 dòng** | 3.000 lệnh | 343,07 ± 62,35 (345,92) | 11,11 $\to$ 10,56 | TB 605 lượt | 76,76 s | **4,517** (Đọc lại 135,52M dòng) |
| **100.000 dòng** | 300 lệnh | 141,54 ± 44,36 (128,97) | 9,00 $\to$ 9,00 | TB 55 lượt | 43,60 s | **2,483** (Đọc lại 74,50M dòng) |
| **1.000.000 dòng** | 30 lệnh | **98,51 ± 42,96** (83,79) | 10,00 $\to$ **5,00** | **TB 5 lượt** | **12,51 s** | **1,000** (Đọc lại 30,00M dòng) |

*Ý nghĩa kỹ thuật*:
- Tăng cỡ lô từ `10k` lên `1M` giúp giảm $T_{ACK}$ trung bình **3,48×** (`−71,3%`), nâng thông lượng trung bình `TB(Q)` lên **4,44×** (từ `92.529` lên `410.617` dòng/s), do giảm 100× số yêu cầu HTTP và số lần ép xả đĩa `fsync`.
- Hệ số đọc lặp hợp nhất nền $\Sigma r / N$ giảm đều $4{,}517 \to 2{,}483 \to 1{,}000$; tuy nhiên giữa `100k` và `1M`, kiểm định Mann–Whitney U cho $p = 0{,}137 > 0{,}05$ (lợi ích cận biên về $T_{ACK}$ giảm dần dưới dao động VHDX 5,65 GiB RAM, dù `1M` vẫn giảm một nửa công việc merge nền).

---

## 5. MÔ HÌNH HỒI QUY TUYẾN TÍNH VÀ KIỂM CHỨNG TRÊN TẬP HOLDOUT 30M

Mô hình ước lượng pha đọc $T_{\text{est}} = \alpha + \beta \cdot R_{\text{est}}$ (dựa trên dòng quét dự kiến từ `EXPLAIN ESTIMATE`) được hiệu chỉnh trên các tập 1M, 3M, 10M và đóng băng trước khi đánh giá holdout trên 15 kịch bản 30M (Bảng 3.6 trong báo cáo).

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

*Nhận xét*: Trên toàn bộ 15 kịch bản holdout 30M (`model_accuracy_ver2.json`), pha đọc `SELECT` bám gần tuyến tính theo `read_rows` với **`MAE = 1,88 ms`** (`1,883 ms`) và **trung vị APE = `7,38%`** (giảm 5,5× sai số so với ngoại suy ngây thơ từ 10M); ngược lại ngoại suy tuyến tính 30× cho pha nạp E3 sai số lớn (**MAPE = `46,27%`**) do tính phi tuyến của merge nền, Compact→Wide và `fsync`.

---

## 6. KẾT QUẢ ĐỐI CHỨNG ĐA HỆ QUẢN TRỊ: CLICKHOUSE VS POSTGRESQL 18.6 VS DUCKDB 2.0.1

### 6.1. Đối chứng trực diện ClickHouse MergeTree vs PostgreSQL 18.6 (`wsl_xeon`, 30M dòng, $n = 10$)

| Workload | ClickHouse CH0 (Full Scan) | ClickHouse CH1 (`K1`) | PostgreSQL PG0 (Heap thuần) | PostgreSQL PG1 (BRIN) | PostgreSQL PG2 (B-tree) | Tỉ số CH1 vs PG0 | Tỉ số CH1 vs PG2 |
|:---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| **W0 (Quét rộng)** | 44,73 ms | **43,85 ms** | 1.553,24 ms | 1.641,65 ms | 1.578,53 ms | **35,4×** | **36,0×** |
| **W1 (Lọc CounterID)** | 58,12 ms | **4,90 ms** | 1.133,53 ms | 27,35 ms | 8,77 ms | **231,1×** | **1,79×** |
| **W2 (Lọc dải ngày)** | 69,41 ms | **46,26 ms** | 1.521,25 ms | 1.496,93 ms | 1.547,57 ms | **32,9×** | **33,5×** |
| **W3 (Lọc kết hợp)** | 73,66 ms | 5,56 ms | 1.222,19 ms | 21,42 ms | **1,16 ms** | **219,8×** | **PG2 nhanh 4,79×** |
| **W4 (Lọc ngoài khóa)** | 100,88 ms | **104,76 ms** | 1.463,29 ms | 1.379,17 ms | 1.405,58 ms | **14,0×** | **13,4×** |

### 6.2. So sánh dung lượng lưu trữ trên đĩa giữa ClickHouse và PostgreSQL (`laptop_i5`, 30M dòng)

| Hệ quản trị / Cấu hình | Dữ liệu bảng (MiB) | Chỉ mục (MiB) | Marks (MiB) | Tổng dung lượng trên đĩa (MiB) | Tỷ lệ so với CH1 |
|:---|:---:|:---:|:---:|:---:|:---:|
| **ClickHouse CH0** | 498,126 MiB | 0,000 MiB | 0,098 MiB | 498,226 MiB | **1,00×** |
| **ClickHouse CH1 (LZ4)** | **498,103 MiB** | **0,002 MiB** (`21,5 KiB` RAM) | **0,098 MiB** | **498,204 MiB** | **1,00×** (Chuẩn nhỏ nhất) |
| **PostgreSQL PG0 (Heap)** | 2.417,383 MiB | 0,000 MiB | — | 2.417,383 MiB | **4,85×** lớn hơn |
| **PostgreSQL PG1 (BRIN)** | 2.417,383 MiB | 0,117 MiB | — | 2.417,500 MiB | **4,85×** lớn hơn |
| **PostgreSQL PG2 (B-tree)** | 2.417,383 MiB | **198,883 MiB** | — | **2.616,266 MiB** | **5,25×** lớn hơn (tiết kiệm 80,96%) |

### 6.3. Đối chứng DuckDB 2.0.1 (`laptop1`, `duckdb_vs_clickhouse.json`)
- **Dung lượng đĩa:** `CH1 = 498,20 MiB` gọn hơn `DUCK1 (Sort) = 571,76 MiB` (`−12,9%`) và `DUCK0 (NoSort) = 599,26 MiB` (`−16,9%`) nhờ `SerializationSparse` + LZ4.
- **Độ trễ truy vấn (`CH1 HTTP` vs `DUCK1 Sort`):**
  - `W0` (full scan): `CH1 = 27,04 ms` vs `DUCK1 = 25,23 ms` (`p = 0,123`, chưa khác biệt có ý nghĩa thống kê).
  - `W1–W3` (1 luồng nội tiến trình): `DUCK1` thấp hơn (`W1: 3,23 vs 8,65 ms`, `W2: 16,86 vs 27,01 ms`, `W3: 3,36 vs 8,82 ms`) do chạy nhúng không tốn `~2,6 ms` vòng HTTP và tận dụng Zone Maps.
  - `W4` (ngoài khóa): `CH1 + PROJECTION p_reg_order` đạt **`14,39 ms`**, nhanh hơn `DUCK1` (`33,13 ms`) **`2,30×`**.

---

## 7. KẾT QUẢ THỰC NGHIỆM POC CHƯƠNG 5: HỆ THỐNG CLICKSTREAM THỜI GIAN THỰC

### 7.1. Đối chứng 36 triệu sự kiện (1 giờ tải, `laptop1`, $n = 15$, tắt cache)

| Chỉ số thực đo | Bảng thô 12 cột (`tuple()`) | Bảng thô 5 cột (`event_time, page_id`) | `Aggregating (minute, page_id)`, $g=8.192$ | `Aggregating (page_id, minute)`, $g=8.192$ | `Aggregating (page_id, minute)`, $g=256$ |
|:---|:---:|:---:|:---:|:---:|:---:|
| **Số dòng lưu trữ / giờ** | 36.000.000 | 36.000.000 | 60.000 | **60.000** (Thu gọn 600×) | **60.000** |
| **Dung lượng đĩa / giờ** | 703,05 MiB | 287,94 MiB | 40,32 MiB | **2,148 MiB** | 2,195 MiB |
| **`read_rows` (Dashboard)** | 36.000.000 | 31.047.680 | 60.000 | 4.096 | **512** (2 marks) |
| **Client Median (IQR)** | 232,21 ms (2,50) | 285,65 ms (6,89) | 121,97 ms (0,99) | 7,68 ms (0,11) | **5,92 ms** (0,32) |
| **Client $p_{95}$ ($< 50$ ms)** | 239,48 ms (Trượt) | 301,06 ms (Trượt) | 136,48 ms (Trượt) | **8,06 ms** (Đạt) | **14,88 ms** (Đạt) |

### 7.2. Kiểm thử tải đọc đồng thời (`max_threads = 2`, Bảng 5.3 trong báo cáo)

| Cấu hình & Cache | Kết nối ($C$) | Lượt đo ($n$) | Median (ms) | $p_{95}$ (ms) | $p_{99}$ (ms) | Thông lượng (QPS) |
|:---|:---:|:---:|:---:|:---:|:---:|:---:|
| **$g = 8.192$ (Cache TẮT)** | 1 | 200 | 7,28 | 8,25 | 8,74 | 138,5 |
| **$g = 8.192$ (Cache TẮT)** | 16 | 640 | 15,72 | 25,69 | 33,15 | 942,4 |
| **$g = 8.192$ (Cache TẮT)** | 128 | 1.280 | 86,44 | 194,71 | 252,52 | 956,2 |
| **$g = 8.192$ (Cache BẬT 5s)** | 128 | 1.280 | 80,74 | 180,20 | 229,91 | 1.009,1 |
| **$g = 256$ (Cache TẮT)** | 1 | 200 | **5,65** | **6,38** | **7,73** | 170,2 |
| **$g = 256$ (Cache TẮT)** | 16 | 640 | **12,13** | **19,95** (Đạt SLO) | 35,50 | 1.175,1 |
| **$g = 256$ (Cache TẮT)** | 64 | 1.280 | 40,63 | 83,07 | 102,97 | 1.188,9 |
| **$g = 256$ (Cache TẮT)** | 128 | 1.280 | 37,99 | 79,44 | 100,33 | **1.219,2** |

### 7.3. Đánh giá Compact vs Wide dưới stream 500 ms (16 luồng đọc) & kiểm chứng Wide Merge (`77,57 MiB`)
- **Luồng micro-batch 500 ms + Streaming MV (15 s phát, 16 luồng đọc song song):**
  - **Compact Part mặc định (`min_bytes_for_wide_part = 10 MiB`):** Thực hiện **16.795** truy vấn đọc (`+11,2%` thông lượng), `p50 = 13,87 ms`, **`p95 = 21,37 ms`** (`< 50 ms`), 30 parts rút về 5 Compact parts sau 5 lượt merge (`Σr/N_raw = 0,200`), tổng dung lượng `333,6 KiB`.
  - **Ép Wide Part (`min_bytes_for_wide_part = 0 B`):** Đạt **15.105** truy vấn đọc, `p50 = 15,15 ms`, **`p95 = 25,96 ms`**, phát sinh gấp **7×** số tệp cột trên đĩa.
- **Kiểm chứng ép hợp nhất Wide Part lớn (`77,57 MiB`):** Hợp nhất 5 Wide Parts trong `3.991 ms` (~4 s) đúng lúc 16 luồng đọc chạy song song (`8.831` truy vấn) vẫn không khóa đọc (`p50 = 19,82 ms`, `p95 = 35,67 ms < 50 ms`, `p99 = 46,11 ms`).
- **Chi phí `ReplacingMergeTree FINAL`:** Luồng giao dịch 1,8M dòng giữ `page_id = 42` tăng nhẹ từ `8,53 ms` lên `9,98 ms` (`+1,45 ms`).

---

## 8. KẾT LUẬN VÀ LIÊN HỆ TÀI LIỆU

Toàn bộ các số liệu thực nghiệm định lượng trên đây phản ánh trung thực kết quả đo đạc từ mã nguồn và dữ liệu thực tế của dự án, khẳng định đầy đủ các kết luận chuyên môn được trình bày trong [Báo cáo Nghiên cứu PDF](../report/Nhom8_nghien%20cuu%20mergetree%20trong%20clickhouse,%20danh%20gia%20tac%20dong%20cua%20sorting%20keys,%20indexgranularity,%20background%20merges%20va%20so%20sanh%20voi%20posgresql_BaoCao.pdf) và [Bản xem trước HTML](../report/preview.html).

Tham khảo thêm:
- [Tài liệu Bổ sung Mã nguồn](TAI_LIEU_BO_SUNG_MA_NGUON.md)
- [Tài liệu Bổ sung Dữ liệu](TAI_LIEU_BO_SUNG_DU_LIEU.md)
- [Tài liệu Bổ sung Kịch bản Demo](TAI_LIEU_BO_SUNG_KICH_BAN_DEMO.md)
- [Biên bản Nghiệm thu Kỹ thuật & Kiểm định Chất lượng](VALIDATION.md)
- [Quy chuẩn Giao thức Thực nghiệm Chuẩn hóa](PROTOCOL_VI.md)
- [Hướng dẫn Khởi động và Tái lập Toàn bộ Nghiên cứu](START_HERE_VI.md)
