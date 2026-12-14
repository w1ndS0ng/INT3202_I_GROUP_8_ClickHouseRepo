# Nghiên cứu MergeTree trong ClickHouse: Đánh giá tác động của Sorting Keys, Index Granularity, Background Merges và so sánh với PostgreSQL

> **Học phần**: Hệ quản trị Cơ sở dữ liệu (DBMS) — Mã lớp học phần: INT3202_I  
> **Giảng viên hướng dẫn**: TS. Nguyễn Thị Cẩm Vân  
> **Nhóm thực hiện**: Nhóm 8 (INT3202_I_GROUP_8)  
> **Thành viên nhóm**:  
> - **Võ Anh Tài** — Mã sinh viên: `24020303` — Phân công: Batch Ingestion, Cơ chế Background Merges (E3), Thiết kế & Triển khai PoC Clickstream 10.000 eps (Chương 5), Đo lường tài nguyên PostgreSQL (Chương 4)  
> - **Võ Hoài Anh Tuấn** — Mã sinh viên: `24020348` — Phân công: Quản trị Dữ liệu ClickBench 30 Shard, Khảo sát Độ mịn Granule & Bộ nhớ Chỉ mục (E2), Thẩm định Manifest & Chuẩn IEEE, Đối chiếu PostgreSQL (Chương 4)  
> - **Nguyễn Thị Ngọc Hà** — Mã sinh viên: `24020115` — Phân công: Sorting Key & Cắt tỉa Granule (E1), Mô hình Chi phí Hồi quy Tuyến tính OLS, Đối chứng Đa Hệ quản trị PostgreSQL 18.6 & DuckDB 2.0.1 (Chương 3–4), Tổng hợp Báo cáo  
> **Báo cáo nghiên cứu khoa học hoàn chỉnh**: Phiên bản chính thức `[dbms] final 5` (55 trang LaTeX, 35 bảng số liệu, 15 hình và biểu đồ chuẩn khoa học)  
> **Kho lưu trữ GitHub chính thức**: [https://github.com/w1ndS0ng/INT3202_I_GROUP_8_ClickHouseRepo](https://github.com/w1ndS0ng/INT3202_I_GROUP_8_ClickHouseRepo)  
> **Tài liệu báo cáo**: [Xem PDF biên dịch tự động mới nhất](https://github.com/w1ndS0ng/INT3202_I_GROUP_8_ClickHouseRepo/blob/pdf-preview/main.pdf) | [Mã nguồn LaTeX (main.tex)](report/main.tex) | [Báo cáo PDF lưu trữ](report/Nhom8_nghien%20cuu%20mergetree%20trong%20clickhouse,%20danh%20gia%20tac%20dong%20cua%20sorting%20keys,%20indexgranularity,%20background%20merges%20va%20so%20sanh%20voi%20posgresql_BaoCao.pdf) | [Bản xem trước HTML](report/preview.html)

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
- **Mô hình ước lượng & mở rộng (`3.6`):** Đánh giá sai số dự đoán thời gian thực thi theo quy mô dữ liệu, đối chiếu hồi cứu và kiểm chứng Skipping Index, Projection, External Spill (`3.6.6`).
- **Đối chiếu đa hệ quản trị (`Chương 4`):** So sánh trực diện MergeTree với PostgreSQL Heap kết hợp chỉ mục BRIN/B-tree (`4.1–4.5`) và hệ cột nhúng DuckDB `2.0.1` (`4.6`) trên cùng tập dữ liệu 30M dòng.
- **Case Study nâng cao (`Chương 5`):** Kiến trúc luồng clickstream 3 tầng (`Kafka Engine → Streaming MV → AggregatingMergeTree`), kiểm chứng hợp nhất `Compact → Wide Part` song song 16 luồng đọc và `ReplacingMergeTree FINAL`.

### Bảng tổng hợp các phát hiện định lượng cốt lõi

| Thực nghiệm | Vấn đề khoa học nghiên cứu | Phát hiện định lượng cốt lõi | Ý nghĩa thực tiễn kỹ thuật |
|---|---|---|---|
| **E1: Sorting Key** | Thứ tự cột trong khóa `ORDER BY` và hiệu quả cắt tỉa granule | Khóa tối ưu $K1 = (\text{CounterID}, \text{EventDate})$ cắt tỉa **99,84%** granule, tăng tốc `W1` **7,76×** (`26,94 ms → 3,47 ms`); $K2 = (\text{EventDate}, \text{CounterID})$ tăng tốc `W2` **1,86×** (`28,83 ms → 15,47 ms`); `primary.idx` trong RAM chỉ tốn **21,5 KiB** (`21.978 B`). | Luôn đặt cột lọc chọn lọc cao lên đầu khóa theo tải truy vấn chủ đạo. |
| **E2: Index Granularity** | Đánh đổi giữa độ mịn granule $g$, kích thước chỉ mục và độ trễ đọc | $g = 2.048$ tăng `4×` RAM chỉ mục (**85,8 KiB**) nhưng **15/15** cặp kiểm định Mann–Whitney U đều cho $p \in [0{,}121;\, 1{,}000] > 0{,}05$ (chưa khác biệt độ trễ trên RAM ấm); $g = 32.768$ chỉ giảm **2,0%** đĩa (`498,10 → 488,36 MiB`, `W0 = 33,45 ms`) nhưng tăng `read_rows` **17–100%**; $g = 8.192$ là điểm cân bằng cho bảng hẹp `44 B/dòng`. | Giữ mặc định $g = 8.192$ cho bảng hẹp; chỉ hạ $g$ khi cột rộng nhiều KiB/dòng. |
| **E3: Batch Ingestion** | Tác động của kích thước lô nạp tới cơ chế hợp nhất nền (*Background Merges*) | Lô `1M` giảm $T_{\text{ACK}}$ trung bình **3,48×** (`98,51 s` vs `343,07 s`, `−71,3%`), tăng tốc độ nạp trung bình **4,44×** (`410.617` dòng/s), giảm số lượt merge nền từ **605 xuống 5** và hệ số đọc lặp $\Sigma r / N$ từ **4,517 xuống 1,000**. | Tránh chèn lô nhỏ lẻ khi nạp ngoại tuyến; gom lô lớn hoặc dùng Streaming MV. |
| **Mô hình dự báo & mở rộng (3.6)** | Dự báo độ trễ `SELECT` từ `EXPLAIN ESTIMATE` và ngoại suy pha nạp | Mô hình tuyến tính $T_{\text{est}} = \alpha + \beta \cdot R_{\text{est}}$ trên holdout 30M (15 ca) đạt **MAE = 1,88 ms**, trung vị APE **7,38%**; ngược lại ngoại suy tuyến tính pha nạp E3 có **MAPE = 46,27%** do bản chất phi tuyến của merge nền và `fsync`. | Đọc `SELECT` dễ dự báo bằng ước lượng dòng đọc; pha nạp cần đo thực ở quy mô đích. |
| **Đối chứng PostgreSQL (Ch. 4)** | So sánh trực diện kiến trúc hướng cột và hàng trên OLAP | ClickHouse `CH1` nhanh hơn `PG2 (B-tree)` từ **13,4×** (`W4`) đến **36,0×** (`W0`) trên truy vấn quét rộng và gọn đĩa hơn **5,25×** (`498,20 MiB` vs `2.616,27 MiB`, tiết kiệm **80,96%**; **4,85×** so với Heap `PG0` `2.417,38 MiB`); riêng tra cứu điểm siêu hẹp `W3` (`4.012` dòng), `PG2` đạt **1,16 ms** nhanh hơn `CH1` (`5,56 ms`) **4,79×**. | Dùng kiến trúc lai: ClickHouse cho phân tích rộng, PostgreSQL B-tree cho ACID & tra cứu điểm. |
| **PoC Clickstream (Ch. 5)** | Ứng dụng MergeTree/Aggregating/Replacing cho luồng 10.000 eps | Thu gọn dữ liệu **600×** (`36M → 60.000` dòng/giờ, `2,15 MiB` với `ORDER BY (page_id, minute)`), tinh chỉnh `g = 256` đạt `p50 = 12,13 ms`, **`p95 = 19,95 ms`** (`< 50 ms`) tại **16 luồng đọc đồng thời** (tắt cache), và giữ `p95 = 35,67 ms` ngay khi merge Wide Part `77,57 MiB`. | Phối hợp đúng `ORDER BY`, `g` theo độ rộng dòng và `Compact Part` để đạt SLO `< 50 ms`. |

---

## 📂 PHÂN CÔNG VÀ MỤC LỤC CHI TIẾT THEO CHƯƠNG

### 1. Phân công chuyên môn
| Thành viên | Phạm vi phụ trách | Mục lục chi tiết |
|---|---|---|
| **Hà** | Cơ sở lý thuyết `2.1–2.2`; Thực nghiệm **E1** (`3.1`, `3.3`); Mô hình SELECT & mở rộng (`3.6`); DuckDB (`4.6`); Chương 5 | [`chapter-3/3.3.3`](chapter-3/3.3.3/), [`chapter-3/3.6.6`](chapter-3/3.6.6/), [`chapter-4/4.6`](chapter-4/4.6/), [`chapter-5/`](chapter-5/README.md) |
| **Tuấn** | Dataset chung & cơ sở lý thuyết `2.3–2.4`; Thiết lập chung & **E2** (`3.2`, `3.4`); Đối chiếu PG (`4.2`, `4.3.1–4.3.2`, `4.5`) | [`chapter-2/`](chapter-2/README.md), [`chapter-3/3.4.3`](chapter-3/3.4.3/), [`chapter-4/`](chapter-4/README.md) |
| **Tài** | Cơ sở lý thuyết `2.5–2.6`; Thực nghiệm **E3** (`3.5`); Mô hình nạp (`3.6`); Dung lượng & chi phí PG (`4.1`, `4.3.3–4.3.4`, `4.4`) | [`chapter-3/3.5.3`](chapter-3/3.5.3/), [`chapter-4/4.3.3`](chapter-4/4.3.3/), [`chapter-4/4.3.4`](chapter-4/4.3.4/) |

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
  - [Mục 3.6: Mô hình Hồi quy Tuyến tính Dự báo Độ trễ OLS & Thí nghiệm Mở rộng](chapter-3/3.6.3/README.md)
- [Mục lục Chương 4: Đánh giá Đối chứng Đa Hệ quản trị Cơ sở Dữ liệu](chapter-4/README.md)
  - [Mục 4.1: Cơ sở so sánh MergeTree và PostgreSQL (Heap, BRIN, B-tree)](chapter-4/4.1/README.md)
  - [Mục 4.2: Thiết kế đối chứng CH0/CH1 – PG0/PG1/PG2 và chạy thử Pilot 1M](chapter-4/4.2/README.md)
  - [Mục 4.3.1: Độ trễ truy vấn theo workload W0–W4](chapter-4/4.3.1/README.md)
  - [Mục 4.3.2: Kế hoạch thực thi EXPLAIN, granule pruning và heap blocks](chapter-4/4.3.2/README.md)
  - [Mục 4.3.3: Dung lượng dữ liệu và chỉ mục](chapter-4/4.3.3/README.md)
  - [Mục 4.3.4: Chi phí nạp, tạo chỉ mục và chuẩn bị](chapter-4/4.3.4/README.md)
  - [Mục 4.4: Phân tích đánh đổi tốc độ, dung lượng và chuẩn bị](chapter-4/4.4/README.md)
  - [Mục 4.5: Kết luận đối chiếu theo workload và trả lời RQ5](chapter-4/4.5/README.md)
  - [Mục 4.6: Đối chứng Trực diện DuckDB 2.0.1 vs ClickHouse MergeTree](chapter-4/4.6/README.md)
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

### 1. Chuẩn bị Môi trường và Cấu hình
```bash
# Clone kho lưu trữ chính thức
git clone https://github.com/w1ndS0ng/INT3202_I_GROUP_8_ClickHouseRepo.git
cd INT3202_I_GROUP_8_ClickHouseRepo

# Thiết lập môi trường Python ảo
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install -r requirements-comparison.txt

# Cấu hình file đăng nhập ClickHouse riêng tư
export CH_CONFIG="$HOME/.config/mergetree-study/client.xml"

# Kiểm tra trạng thái máy chủ ClickHouse Server
python3 scripts/study.py status
```

### 2. Kiểm thử Tự động và Thẩm định Dữ liệu
```bash
# Chạy bộ Unit Tests lõi (12/12 tests hoàn thành thành công)
python3 -m unittest discover -s tests -v

# Kiểm tra cú pháp toàn bộ modules và scripts
python3 -m compileall -q src scripts chapter-2 chapter-3 chapter-4 chapter-5

# Tải và chuyển đổi 30 shard Parquet sang RowBinary 44 byte/dòng có kiểm định SHA-256
python3 scripts/study.py dataset --shards 30 --lock manifests/hits30m.lock.json
```

### 3. Thực thi Thực nghiệm E1: Sorting Key (Thành viên Hà)
```bash
python3 scripts/study.py init --member ha --machine laptop1 --run main01
python3 scripts/study.py build --member ha --machine laptop1 --run main01 --experiment keys --scale 30m
python3 scripts/study.py queries --member ha --machine laptop1 --run main01 --experiment keys --scale 30m
python3 scripts/study.py fit --member ha --machine laptop1 --run main01
python3 scripts/study.py forecast --member ha --machine laptop1 --run main01
python3 scripts/study.py summarize --member ha --machine laptop1 --run main01
python3 scripts/study.py plot --member ha --machine laptop1 --run main01
```

### 4. Thực thi Thực nghiệm E2: Index Granularity (Thành viên Tuấn)
```bash
python3 scripts/study.py init --member tuan --machine wsl_xeon --run main01
python3 scripts/study.py build --member tuan --machine wsl_xeon --run main01 --experiment granularity --scale 30m
python3 scripts/study.py queries --member tuan --machine wsl_xeon --run main01 --experiment granularity --scale 30m
python3 scripts/study.py summarize --member tuan --machine wsl_xeon --run main01
```

### 5. Thực thi Thực nghiệm E3: Batch Ingestion & Merges (Thành viên Tài)
```bash
python3 scripts/study.py init --member tai --machine laptop_i5 --run main01
python3 scripts/study.py ingest --member tai --machine laptop_i5 --run main01 --scale 30m
python3 scripts/study.py summarize --member tai --machine laptop_i5 --run main01
```

### 6. Thực thi Thực nghiệm Chuyên sâu Mở rộng & Xuất Biểu đồ
```bash
# Thực nghiệm đối chứng trực diện DuckDB 2.0.1 vs ClickHouse MergeTree
python3 scripts/exp_duckdb_vs_clickhouse.py

# Khảo sát Skipping Index, Projections và hiện tượng External Memory Spill
python3 scripts/exp_mergetree_features.py

# Khảo sát PoC Chương 5: Streaming Micro-batch 500 ms và ReplacingMergeTree FINAL
python3 scripts/exp_ch5_compact_wide_and_final.py

# Xác thực & tóm tắt hồ sơ log PoC Clickstream 36M (Bảng 5.1, 5.3, 5.4, B.1)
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
│   └── figures/                # Biểu đồ kỹ thuật chất lượng cao (450 DPI)
├── manifests/                  # Khóa mã băm SHA-256, schema-audit, profile phân bố
├── report/                     # Báo cáo PDF chính thức, LaTeX main.tex, preview.html, figures, uet_logo.png, tables/ (.gitkeep)
├── artifacts/                  # Hồ sơ log JSON mở rộng (bằng chứng E1–E3 & PG đặt theo từng mục trong chapter-3/ và chapter-4/)
│   ├── README.md
│   └── addons/laptop1/         # duckdb_vs_clickhouse.json, mergetree_features.json, ch5_compact_wide_final.json, ch5_poc_clickstream.json
├── scripts/                    # Điểm vào CLI và các kịch bản đo đạc chuyên sâu
│   ├── study.py                # CLI chính điều phối thực nghiệm
│   ├── compare_databases.py    # Benchmark đối chứng PostgreSQL
│   ├── exp_duckdb_vs_clickhouse.py
│   ├── exp_mergetree_features.py
│   ├── exp_ch5_compact_wide_and_final.py
│   ├── exp_ch5_poc_clickstream.py
│   └── plot_figures_ch3_ch5.py
├── src/mtstudy/                # Thư viện lõi Python (common, dataset, runner, model, analysis, comparison)
├── tests/                      # Bộ kiểm thử đơn vị test_core.py, test_comparison.py
├── requirements.txt            # Thư viện Python lõi thực nghiệm ClickHouse
├── requirements-comparison.txt # Thư viện bổ sung cho đối chứng PostgreSQL/DuckDB
├── data/                       # (Tạo cục bộ khi tải 30 shard ClickBench, bị .gitignore)
└── results/                    # (Tạo cục bộ khi chạy benchmark trên máy trạm, bị .gitignore)
```

---

## 📜 GIẤY PHÉP VÀ BẢN QUYỀN

Đề tài nghiên cứu học phần Hệ quản trị Cơ sở dữ liệu (DBMS) — Mã lớp: INT3202_I — Trường Đại học Công nghệ, Đại học Quốc gia Hà Nội (VNU-UET).  
Mã nguồn phát triển phục vụ mục đích học thuật và nghiên cứu khoa học. Dữ liệu ClickBench thuộc bản quyền của đội ngũ phát triển ClickHouse.
