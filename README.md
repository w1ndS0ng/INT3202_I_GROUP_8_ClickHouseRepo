# Nghiên cứu MergeTree trong ClickHouse: Đánh giá tác động của Sorting Keys, Index Granularity, Background Merges và so sánh với PostgreSQL

> **Học phần**: Hệ quản trị Cơ sở dữ liệu (DBMS) — Mã lớp học phần: INT3202_I  
> **Giảng viên hướng dẫn**: TS. Nguyễn Thị Cẩm Vân  
> **Nhóm thực hiện**: Nhóm 8 (INT3202_I_GROUP_8)  
> **Thành viên nhóm**:  
> - **Võ Anh Tài** — Mã sinh viên: `24020303` — Phân công: Batch Ingestion, Cơ chế Background Merges (E3), Thiết kế & Triển khai PoC Clickstream 10.000 eps (Chương 5), Đo lường tài nguyên PostgreSQL (Chương 4)  
> - **Võ Hoài Anh Tuấn** — Mã sinh viên: `24020348` — Phân công: Quản trị Dữ liệu ClickBench 30 Shard, Khảo sát Độ mịn Granule & Bộ nhớ Chỉ mục (E2), Thẩm định Manifest & Chuẩn IEEE, Đối chiếu PostgreSQL (Chương 4)  
> - **Nguyễn Thị Ngọc Hà** — Mã sinh viên: `24020115` — Phân công: Sorting Key & Cắt tỉa Granule (E1), Mô hình Chi phí Hồi quy Tuyến tính OLS, Đối chứng Đa Hệ quản trị PostgreSQL 18.6 & DuckDB 2.0.1 (Chương 3–4), Tổng hợp Báo cáo  
> **Báo cáo cuối kỳ** · 58 trang, 38 bảng, 17 hình và 48 tài liệu tham khảo.<br>
> **Kho lưu trữ GitHub chính thức**: [https://github.com/w1ndS0ng/INT3202_I_GROUP_8_ClickHouseRepo](https://github.com/w1ndS0ng/INT3202_I_GROUP_8_ClickHouseRepo)  
> [Đọc báo cáo PDF](report/main.pdf) · [Mã nguồn LaTeX](report/main.tex) · [Slide thuyết trình](slides/presentation.pptx) · [Bản xem trước GitHub](https://github.com/w1ndS0ng/INT3202_I_GROUP_8_ClickHouseRepo/blob/pdf-preview/main.pdf)

[Hướng dẫn tái lập](docs/THUC_NGHIEM_BO_SUNG.md) và [sáu tệp kết quả](artifacts/addons/README.md) trình bày các phép đo bổ sung ngày 14/12/2026. Slide 15–16 tóm tắt kết quả trong bảng 5.5 và 5.6 của báo cáo.

---

## 📌 TỔNG QUAN ĐỀ TÀI VÀ CÁC PHÁT HIỆN CỐT LÕI

Dự án này thực hiện một nghiên cứu thực nghiệm chuyên sâu và giải phẫu toàn diện về kiến trúc lưu trữ hướng cột **MergeTree** — trái tim tạo nên hiệu năng phân tích vượt trội của hệ quản trị cơ sở dữ liệu **ClickHouse**. Nghiên cứu được triển khai trên tập dữ liệu chuẩn công nghiệp **ClickBench hits** (quy mô **30 triệu bản ghi**, 12 cột số/ngày/giờ cố định, 44 byte/dòng) và được kiểm chứng độc lập trên 3 môi trường máy tính trạm (`laptop1`, `wsl_xeon`, `laptop_i5`).

```
                           KIẾN TRÚC LƯU TRỮ VÀ TRUY XUẤT MERGETREE
  ┌─────────────────────────────────────────────────────────────────────────────┐
  │                            Write Path (Đường ghi)                           │
  │  Client INSERT ──► In-memory Sorting ──► Granule Slice ──► Immutable Part   │
  │                                                                │            │
  │                                 Background Merges (Compaction) ▼            │
  │                                 [Part 1] + [Part 2] ──► [Merged Part]       │
  ├─────────────────────────────────────────────────────────────────────────────┤
  │                            Read Path (Đường đọc)                            │
  │  WHERE Clause ──► Primary Index (RAM) ──► Binary Search ──► Mark Pruning    │
  │                                                                  │          │
  │                             Column Vector Decompression (LZ4)    ▼          │
  │                             SIMD Vectorized Processing Engine (Filter/Agg)  │
  └─────────────────────────────────────────────────────────────────────────────┘
```

### Các nội dung thực nghiệm trọng tâm
- **E1 (`3.3`):** Thứ tự khóa sắp xếp (`ORDER BY`) và khả năng cắt tỉa của chỉ mục chính thưa (*sparse primary index*).
- **E2 (`3.4`):** Độ mịn chỉ mục (`index_granularity`) và đánh đổi giữa lượng dữ liệu đọc, độ trễ và kích thước chỉ mục/marks.
- **E3 (`3.5`):** Kích thước lô `Batch INSERT`, tốc độ nạp và áp lực hợp nhất nền (*background merges*).
- **Mô hình ước lượng & mở rộng (`3.6`):** Đánh giá sai số dự đoán thời gian thực thi theo quy mô dữ liệu (`3.6.1`, Bảng 3.10–3.11), lọc cột ngoài khóa bằng Skipping Index và Projection (`3.6.2`, Bảng 3.12), giới hạn bộ nhớ và external aggregation (`3.6.3`, Bảng 3.13; hồ sơ tại `chapter-3/3.6.6/`), cùng xóa tập nhỏ và ảnh hưởng page cache (`3.6.4`, Bảng 3.14).
- **Đối chiếu đa hệ quản trị (`Chương 4`):** So sánh trực diện MergeTree với PostgreSQL Heap kết hợp chỉ mục BRIN/B-tree (`4.1–4.3`, Bảng 4.1–4.7) và hệ cột nhúng DuckDB `2.0.1` (`4.4`, Bảng 4.8–4.9; hồ sơ đợt gốc tại `chapter-4/4.6/`) trên cùng tập dữ liệu 30M dòng.
- **Clickstream và giao dịch** · Chương 5 đối chiếu tải đọc liên tục với tải làm mới định kỳ, kiểm tra trường hợp gửi lặp và đo thời gian cập nhật từ PostgreSQL qua Kafka đến trình duyệt.

### Bảng tổng hợp các phát hiện định lượng cốt lõi

| Thực nghiệm | Vấn đề khoa học nghiên cứu | Phát hiện định lượng cốt lõi | Ý nghĩa thực tiễn kỹ thuật |
|---|---|---|---|
| **E1: Sorting Key** | Thứ tự cột trong khóa `ORDER BY` và hiệu quả cắt tỉa granule | Khóa tối ưu $K1 = (\text{CounterID}, \text{EventDate})$ cắt tỉa **99,84%** granule, tăng tốc `W1` **7,76×** (`26,94 ms → 3,47 ms`); $K2 = (\text{EventDate}, \text{CounterID})$ tăng tốc `W2` **1,86×** (`28,83 ms → 15,47 ms`); `primary.idx` trong RAM chỉ tốn **21,5 KiB** (`21.978 B`). | Luôn đặt cột lọc chọn lọc cao lên đầu khóa theo tải truy vấn chủ đạo. |
| **E2: Index Granularity** | Đánh đổi giữa độ mịn granule $g$, kích thước chỉ mục và độ trễ đọc | $g = 2.048$ tăng `4×` RAM chỉ mục (**85,8 KiB**) nhưng **15/15** cặp kiểm định Mann–Whitney U đều cho $p \in [0{,}121;\, 1{,}000] > 0{,}05$ (chưa khác biệt độ trễ trên RAM ấm); $g = 32.768$ chỉ giảm **2,0%** đĩa (`498,10 → 488,36 MiB`, `W0 = 33,45 ms`) nhưng tăng `read_rows` **17–100%**; $g = 8.192$ là điểm cân bằng cho bảng hẹp `44 B/dòng`. | Giữ mặc định $g = 8.192$ cho bảng hẹp; chỉ hạ $g$ khi cột rộng nhiều KiB/dòng. |
| **E3: Batch Ingestion** | Tác động của kích thước lô nạp tới cơ chế hợp nhất nền (*Background Merges*) | Lô `1M` giảm $T_{\text{ACK}}$ trung bình **3,48×** (`98,51 s` vs `343,07 s`, `−71,3%`), tăng tốc độ nạp trung bình **4,44×** (`410.617` dòng/s), giảm số lượt merge nền từ **605 xuống 5** và hệ số đọc lặp $\Sigma r / N$ từ **4,517 xuống 1,000**. | Tránh chèn lô nhỏ lẻ khi nạp ngoại tuyến; gom lô lớn hoặc dùng Streaming MV. |
| **Mô hình dự báo & mở rộng (3.6)** | Dự báo độ trễ `SELECT` từ `EXPLAIN ESTIMATE` và ngoại suy pha nạp | Mô hình tuyến tính $T_{\text{est}} = \alpha + \beta \cdot R_{\text{est}}$ trên holdout 30M (15 ca) đạt **MAE = 1,88 ms**, trung vị APE **7,38%**; ngược lại ngoại suy tuyến tính pha nạp E3 có **MAPE = 46,27%** do bản chất phi tuyến của merge nền và `fsync`. | Đọc `SELECT` dễ dự báo bằng ước lượng dòng đọc; pha nạp cần đo thực ở quy mô đích. |
| **Đối chứng PostgreSQL (Ch. 4)** | So sánh trực diện kiến trúc hướng cột và hàng trên OLAP | ClickHouse `CH1` nhanh hơn `PG2 (B-tree)` từ **13,4×** (`W4`) đến **36,0×** (`W0`) trên truy vấn quét rộng và gọn đĩa hơn **5,25×** (`498,20 MiB` vs `2.616,27 MiB`, tiết kiệm **80,96%**; **4,85×** so với Heap `PG0` `2.417,38 MiB`); riêng tra cứu điểm siêu hẹp `W3` (`4.012` dòng), `PG2` đạt **1,16 ms** nhanh hơn `CH1` (`5,56 ms`) **4,79×**. | Dùng kiến trúc lai: ClickHouse cho phân tích rộng, PostgreSQL B-tree cho ACID & tra cứu điểm. |
| **Dashboard chỉ đọc** | Đợt E1, 16 kết nối, g = 256 | Phân vị 95 phía client là 19,95 ms. Đây là phép đo riêng với dữ liệu đã nạp. |
| **Đọc trong lúc ghi** | 16 kết nối, 10.000 sự kiện/giây, truy vấn một giờ | Khi làm mới mỗi 250 ms, trung vị p95 của ba lượt là 32,96 ms với Compact và 43,99 ms với Wide ở 64 QPS. Khi đọc liên tục, hai giá trị lần lượt là 56,47 và 65,22 ms. |
| **Từ giao dịch đến trình duyệt** | PostgreSQL → CDC → Kafka → ClickHouse → Chrome | Với 30 lô trên một máy, p95 là 701,49 ms. Cả 30 lần cập nhật đều khớp số giao dịch và tổng ròng. |

---

## 📂 PHÂN CÔNG VÀ MỤC LỤC CHI TIẾT THEO CHƯƠNG

### 1. Phân công chuyên môn
| Thành viên | Phạm vi phụ trách | Mục lục chi tiết |
|---|---|---|
| **Hà** | Cơ sở lý thuyết `2.1–2.2`; Thực nghiệm **E1** (`3.1`, `3.3`); Mô hình SELECT & mở rộng (`3.6.1–3.6.3`, Bảng 3.10, 3.12–3.13); DuckDB (`4.4`, Bảng 4.8); Chương 5 | [`chapter-3/3.3.3`](chapter-3/3.3.3/), [`chapter-3/3.6.6`](chapter-3/3.6.6/), [`chapter-4/4.6`](chapter-4/4.6/), [`chapter-5/`](chapter-5/README.md) |
| **Tuấn** | Dataset chung & cơ sở lý thuyết `2.3–2.4`; Thiết lập chung & **E2** (`3.2`, `3.4`); Đối chiếu PG (`4.2`, `4.3.1`, `4.3.3`, Bảng 4.1–4.5) | [`chapter-2/`](chapter-2/README.md), [`chapter-3/3.4.3`](chapter-3/3.4.3/), [`chapter-4/`](chapter-4/README.md) |
| **Tài** | Cơ sở lý thuyết `2.5`; Thực nghiệm **E3** (`3.5`, Bảng 3.9); Ngoại suy nạp (`3.6.1`, Bảng 3.11); Dung lượng & chi phí PG (`4.1`, `4.3.2`, Bảng 4.6–4.7) | [`chapter-3/3.5.3`](chapter-3/3.5.3/), [`chapter-4/4.3.3`](chapter-4/4.3.3/), [`chapter-4/4.3.4`](chapter-4/4.3.4/) |

### 2. Mục lục các chương báo cáo
- [Mục lục Chương 2: Cơ sở Lý thuyết Kiến trúc MergeTree](chapter-2/README.md)
  - [Mục 2.3: Phân tích Cấu trúc Granule và Đánh giá Bộ nhớ](chapter-2/2.3/README.md)
  - [Mục 2.4: Khảo sát Mô hình Đánh đổi Độ trễ và Kích thước Marks](chapter-2/2.4/README.md)
- [Mục lục Chương 3: Thiết kế Thực nghiệm và Kết quả Đo lường ClickHouse](chapter-3/README.md)
  - [Mục 3.1: Ma trận Câu hỏi Nghiên cứu và Thiết kế Đối chứng](chapter-3/3.1/README.md)
  - [Mục 3.2: Chuẩn hóa Tập dữ liệu 30M Dòng và Môi trường Đo](chapter-3/3.2.1/README.md)
  - [Mục 3.3: Kết quả Thực nghiệm E1 — Khóa Sắp xếp và Cắt tỉa Granule](chapter-3/3.3.3/README.md)
  - [Mục 3.4: Kết quả Thực nghiệm E2 — Đánh đổi Độ mịn Granularity](chapter-3/3.4.3/README.md)
  - [Mục 3.5: Kết quả Thực nghiệm E3 — Kích thước Lô nạp và Background Merges](chapter-3/3.5.3/README.md)
  - [Mục 3.6.1: Dự báo hiệu năng từ quy mô nhỏ — Bảng 3.10–3.11](chapter-3/3.6.3/README.md)
  - [Mục 3.6.2–3.6.3: Lọc cột ngoài khóa (Bảng 3.12) & External Spill (Bảng 3.13)](chapter-3/3.6.6/README.md)
- [Mục lục Chương 4: Đối chiếu ClickHouse với PostgreSQL và DuckDB](chapter-4/README.md)
  - [Mục 4.1: Phạm vi so sánh MergeTree và PostgreSQL (Heap, BRIN, B-tree)](chapter-4/4.1/README.md)
  - [Mục 4.2: Thiết kế đối chiếu với PostgreSQL (Bảng 4.1–4.2) và Pilot 1M](chapter-4/4.2/README.md)
  - [Mục 4.3.1: Độ trễ truy vấn (Bảng 4.3–4.4)](chapter-4/4.3.1/README.md) và [Kế hoạch thực thi EXPLAIN (Bảng 4.5)](chapter-4/4.3.2/README.md)
  - [Mục 4.3.2: Dung lượng lưu trữ (Bảng 4.6)](chapter-4/4.3.3/README.md) và [Thời gian chuẩn bị dữ liệu (Bảng 4.7)](chapter-4/4.3.4/README.md)
  - [Mục 4.3.3: Tổng hợp đánh đổi](chapter-4/4.4/README.md) và [Giới hạn phép đối chiếu PostgreSQL](chapter-4/4.5/README.md)
  - [Mục 4.4: Đối chiếu với DuckDB 2.0.1 trên dữ liệu đã nạp (Bảng 4.8; nạp Parquet ở Mục 4.4.1, Bảng 4.9)](chapter-4/4.6/README.md)
- [Mục lục Chương 5: Case Study — Xử lý Clickstream Thời gian thực](chapter-5/README.md)
  - [Mục 5.2: Thiết kế Kiến trúc Luồng 3 Tầng](chapter-5/5.2/)
  - [Mục 5.3: Kiểm chứng PoC Compact → Wide Merge & ReplacingMergeTree FINAL](chapter-5/5.3/)
  - [Mục 5.4: Kiến trúc Lai PostgreSQL–ClickHouse](chapter-5/5.4/)

### 3. Hệ thống Tài liệu Bổ sung Chuẩn mực
- [Tài liệu Bổ sung Mã nguồn](docs/TAI_LIEU_BO_SUNG_MA_NGUON.md)
- [Tài liệu Bổ sung Dữ liệu](docs/TAI_LIEU_BO_SUNG_DU_LIEU.md)
- [Tài liệu Bổ sung Kịch bản Demo](docs/TAI_LIEU_BO_SUNG_KICH_BAN_DEMO.md)
- [Tài liệu Bổ sung Kết quả Thực nghiệm](docs/TAI_LIEU_BO_SUNG_KET_QUA_THUC_NGHIEM.md)
- [Biên bản Nghiệm thu Kỹ thuật & Kiểm định Chất lượng](docs/VALIDATION.md)
- [Quy chuẩn Giao thức Thực nghiệm Chuẩn hóa](docs/PROTOCOL_VI.md)
- [Hướng dẫn Khởi động và Tái lập Toàn bộ Nghiên cứu](docs/START_HERE_VI.md)

---

## 🚀 HƯỚNG DẪN KHỞI ĐỘNG VÀ TÁI LẬP THỰC NGHIỆM

Xem thêm [cách chạy các phép đo bổ sung và đối chiếu JSON](docs/THUC_NGHIEM_BO_SUNG.md).

### 1. Chuẩn bị Môi trường và Cấu hình

Dùng Linux hoặc WSL2, cài ClickHouse Server và `clickhouse-local` đúng phiên bản cho từng thực nghiệm. Xem [cách thiết lập client.xml](docs/START_HERE_VI.md) trước khi chạy `status`.
```bash
# Clone kho lưu trữ chính thức
git clone https://github.com/w1ndS0ng/INT3202_I_GROUP_8_ClickHouseRepo.git
cd INT3202_I_GROUP_8_ClickHouseRepo

# Thiết lập môi trường Python ảo
python3 -m venv .venv
source .venv/bin/activate
# Gồm DuckDB 2.0.1, NumPy và Matplotlib
python3 -m pip install -r requirements.txt
python3 -m pip install -r requirements-comparison.txt

# Cấu hình file đăng nhập ClickHouse riêng tư
export CH_CONFIG="$HOME/.config/mergetree-study/client.xml"

# Kiểm tra trạng thái máy chủ ClickHouse Server
python3 scripts/study.py status
```

### 2. Kiểm thử Tự động và Thẩm định Dữ liệu
```bash
# Chạy bộ Unit Tests lõi
python3 -m unittest discover -s tests -v

# Kiểm tra cú pháp toàn bộ modules và scripts
python3 -m compileall -q src scripts chapter-2 chapter-3 chapter-4 chapter-5

# Tải và chuyển đổi 30 shard Parquet sang RowBinary 44 byte/dòng có kiểm định SHA-256
python3 scripts/study.py dataset --shards 30 --lock manifests/hits30m.lock.json
```

### 3. Thực thi Thực nghiệm E1: Sorting Key (Thành viên Hà)

Dùng ClickHouse `26.10.4.207` cho E1. Cấu hình `ha` chọn phiên bản này khi khởi tạo. Chạy trên máy đã chuẩn bị đủ 30 shard, với mã phiên mới cho mỗi lần đo.

```bash
export E1_RUN=main01
bash scripts/run_member.sh ha laptop1 "$E1_RUN"
python3 scripts/study.py plot --member ha --machine laptop1 --run "$E1_RUN"
```

Script dựng bảng và đo W0–W4 lần lượt trên 1M, 3M và 10M dòng. Sau bước `fit`, script dựng bảng 30M, chạy `forecast` để lưu dự báo rồi mới đo `queries` trên 30M. Hai bước cuối là `compare` và `summarize`.

### 4. Thực thi Thực nghiệm E2: Index Granularity (Thành viên Tuấn)
Dùng ClickHouse `26.10.3.7` với giao thức mặc định trong `configs/protocol.json`.

```bash
python3 scripts/study.py init --member tuan --machine wsl_xeon --run main01
python3 scripts/study.py build --member tuan --machine wsl_xeon --run main01 --experiment granularity --scale 30m
python3 scripts/study.py queries --member tuan --machine wsl_xeon --run main01 --experiment granularity --scale 30m
python3 scripts/study.py summarize --member tuan --machine wsl_xeon --run main01
```

### 5. Thực thi Thực nghiệm E3: Batch Ingestion & Merges (Thành viên Tài)

Dùng ClickHouse `26.10.3.7` và bật `system.part_log`. Mỗi lần gọi `scripts/run_member.sh tai` thực thi **1 đợt gồm 9 lượt nạp** (3 cỡ lô × 3 vòng xoay Latin). Để tái lập đầy đủ **3 đợt × 9 lượt = 27 lượt** như Bảng 3.9 trong báo cáo, chạy tuần tự 3 mã phiên độc lập rồi tổng hợp kết quả trên máy đã chuẩn bị dữ liệu trong `data/`:

```bash
# Chạy đủ 3 đợt độc lập (tổng 27 lượt nạp 30M dòng) và hậu kiểm từng đợt
for r in main01 main02 main03; do
  bash scripts/run_member.sh tai laptop_i5 "$r"
  python3 scripts/e3_check_results.py --machine laptop_i5 --run "$r" --scale 30m
done

# Tổng hợp 27 lượt thành trung bình chung, SD giữa 3 đợt, trung vị và IQR như Bảng 3.9
python3 scripts/aggregate_e3_runs.py --machine laptop_i5 --runs main01 main02 main03 --scale 30m
```

Ở mỗi đợt, `run_member.sh` chạy `python3 scripts/audit_e3_sources.py` trước `init` để đối chiếu Parquet với RowBinary, kiểm tra dấu vân tay 30 triệu dòng và ghi `fingerprints` vào `data/manifest.json`. Sau đó `init` tự chọn `configs/protocol.e3.v2.json`, lưu bản sao manifest riêng cho đợt, rồi chạy `ingest` (9 lượt) và `summarize`. Cuối cùng `scripts/aggregate_e3_runs.py` kiểm tra tính nhất quán giữa 3 đợt và xuất bảng tổng hợp 27 lượt vào thư mục mới trong `results/tai/laptop_i5/`. Nếu đã khởi tạo phiên thiếu `fingerprints`, hãy dùng mã phiên mới.

### 6. Thực thi Thực nghiệm Chuyên sâu Mở rộng & Xuất Biểu đồ
Hai script DuckDB và MergeTree dùng bảng 10M hoặc 30M của E1 trên máy `laptop1`. Biến `E1_RUN` mặc định là `main01` và phải khớp phiên E1 đã đo. Ba script đo mở rộng lưu kết quả mới vào các thư mục riêng trong `results/addons/`. Script tạo database tạm sẽ chỉ dọn database do chính lần chạy đó tạo.

```bash
# Thực nghiệm đối chứng trực diện DuckDB 2.0.1 vs ClickHouse MergeTree
python3 scripts/exp_duckdb_vs_clickhouse.py

# Khảo sát Skipping Index, Projections và hiện tượng External Memory Spill
python3 scripts/exp_mergetree_features.py

# Khảo sát PoC Chương 5: Streaming Micro-batch 500 ms và ReplacingMergeTree FINAL
python3 scripts/exp_ch5_compact_wide_and_final.py

# Xác thực & tóm tắt hồ sơ log PoC Clickstream 36M (Bảng 5.1, 5.2, 5.3, B.1)
python3 scripts/exp_ch5_poc_clickstream.py

# Tinh chỉnh và xuất hệ thống biểu đồ Hình 3.3 và Hình 5.2 (200 DPI)
python3 scripts/plot_figures_ch3_ch5.py
```

---

## 📊 CẤU TRÚC THƯ MỤC DỰ ÁN

```
INT3202_I_GROUP_8_ClickHouseRepo/
├── .github/workflows/          # CI pipeline kiểm tra cú pháp và unit tests
├── configs/                    # protocol.json, protocol.e3.v2.json, comparison.json, client.example.xml, members/, server/
├── chapter-2/                  # Mã kiểm chứng và kết quả đo lý thuyết cơ chế MergeTree (2.3, 2.4)
├── chapter-3/                  # Dữ liệu thực nghiệm chính E1, E2, E3, mô hình dự báo và thí nghiệm mở rộng (3.1–3.6.6)
├── chapter-4/                  # Dữ liệu đối chứng đa hệ quản trị ClickHouse vs PostgreSQL vs DuckDB (4.1–4.6)
├── chapter-5/                  # Triển khai giải pháp thực tiễn: Clickstream thời gian thực và PoC (5.2–5.4)
├── docs/                       # Toàn bộ hệ thống tài liệu bổ sung và hướng dẫn kỹ thuật
│   ├── TAI_LIEU_BO_SUNG_MA_NGUON.md
│   ├── TAI_LIEU_BO_SUNG_DU_LIEU.md
│   ├── TAI_LIEU_BO_SUNG_KICH_BAN_DEMO.md
│   ├── TAI_LIEU_BO_SUNG_KET_QUA_THUC_NGHIEM.md
│   ├── PROTOCOL_VI.md
│   ├── START_HERE_VI.md
│   ├── VALIDATION.md
│   ├── THUC_NGHIEM_BO_SUNG.md
│   └── figures/                # Biểu đồ kỹ thuật chất lượng cao (450 DPI)
├── manifests/                  # Khóa mã băm SHA-256, schema-audit, profile phân bố
├── report/                     # main.tex, main.pdf, preview.html và hình nguồn
├── slides/
│   └── presentation.pptx       # 24 slide, cập nhật ngày 15/12/2026
├── artifacts/                  # Hồ sơ log JSON mở rộng (bằng chứng E1–E3 & PG đặt theo từng mục trong chapter-3/ và chapter-4/)
│   ├── README.md
│   └── addons/
│       ├── README.md           # Ánh xạ chế độ đo và tệp kết quả
│       ├── uet_*.json          # Sáu tệp đo bổ sung
│       └── laptop1/            # Kết quả đợt gốc
├── scripts/                    # Điểm vào CLI và các kịch bản đo đạc chuyên sâu
│   ├── run_member.sh           # Chạy đúng thứ tự cho E1, E2 hoặc 1 đợt E3 (9 lượt)
│   ├── audit_e3_sources.py     # Kiểm tra nguồn trước khi khởi tạo E3
│   ├── aggregate_e3_runs.py    # Tổng hợp 3 đợt E3 (27 lượt) theo Bảng 3.9
│   ├── study.py                # CLI chính điều phối thực nghiệm
│   ├── compare_databases.py    # Benchmark đối chứng PostgreSQL
│   ├── exp_duckdb_vs_clickhouse.py
│   ├── exp_mergetree_features.py
│   ├── exp_ch5_compact_wide_and_final.py
│   ├── exp_ch5_poc_clickstream.py
│   ├── exp_uet_supplement.py
│   ├── exp_uet_cdc.py
│   └── plot_figures_ch3_ch5.py
├── src/mtstudy/                # Thư viện lõi Python (common, dataset, runner, model, analysis, comparison)
├── tests/                      # Bộ kiểm thử đơn vị test_core.py, test_comparison.py
├── requirements.txt            # DuckDB 2.0.1, NumPy và Matplotlib
├── requirements-comparison.txt # Psycopg cho đối chứng PostgreSQL
├── requirements-supplement.txt # DuckDB, psycopg, Kafka và Playwright
├── data/                       # (Tạo cục bộ khi tải 30 shard ClickBench, bị .gitignore)
└── results/                    # (Tạo cục bộ khi chạy benchmark trên máy trạm, bị .gitignore)
```

---

## 📜 GIẤY PHÉP VÀ BẢN QUYỀN

Đề tài nghiên cứu học phần Hệ quản trị Cơ sở dữ liệu (DBMS) — Mã lớp: INT3202_I — Trường Đại học Công nghệ, Đại học Quốc gia Hà Nội (VNU-UET).  
Mã nguồn phát triển phục vụ mục đích học thuật và nghiên cứu khoa học. Dữ liệu ClickBench thuộc bản quyền của đội ngũ phát triển ClickHouse.
