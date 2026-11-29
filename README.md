# Nghiên cứu MergeTree trong ClickHouse: Đánh giá tác động của Sorting Keys, Index Granularity, Background Merges và so sánh với PostgreSQL

> **Học phần**: Hệ quản trị Cơ sở dữ liệu (DBMS) — Mã lớp học phần: INT3202_I  
> **Giảng viên hướng dẫn**: ThS. Nguyễn Thị Cẩm Vân  
> **Nhóm thực hiện**: Nhóm 8 (INT3202_I_GROUP_8)  
> **Thành viên nhóm**:  
> - **Võ Anh Tài** — Mã sinh viên: `24020303` — Phân công: Batch Ingestion, Cơ chế Background Merges (E3), Thiết kế & Triển khai PoC Clickstream 10.000 eps (Chương 5), Đo lường tài nguyên PostgreSQL (Chương 4)  
> - **Võ Hoài Anh Tuấn** — Mã sinh viên: `24020348` — Phân công: Quản trị Dữ liệu ClickBench 30 Shard, Khảo sát Độ mịn Granule & Bộ nhớ Chỉ mục (E2), Thẩm định Manifest & Chuẩn IEEE, Đối chiếu PostgreSQL (Chương 4)  
> - **Nguyễn Thị Ngọc Hà** — Mã sinh viên: `24020115` — Phân công: Sorting Key & Cắt tỉa Granule (E1), Mô hình Chi phí Hồi quy Tuyến tính OLS, Đối chứng Đa Hệ quản trị PostgreSQL 18.6 & DuckDB 2.0.1 (Chương 3–4), Tổng hợp Báo cáo  
> **Báo cáo nghiên cứu khoa học hoàn chỉnh**: Phiên bản chính thức `[dbms] final 5` (54 trang LaTeX, 38 bảng số liệu, 14 biểu đồ chuẩn khoa học)  
> **Kho lưu trữ GitHub chính thức**: [https://github.com/w1ndS0ng/INT3202_I_GROUP_8_ClickHouseRepo](https://github.com/w1ndS0ng/INT3202_I_GROUP_8_ClickHouseRepo)  
> **Tài liệu báo cáo**: [Bản xem trước trực quan (HTML)](report/preview.html) | [Mã nguồn LaTeX (main.tex)](report/main.tex) | [Báo cáo PDF](report/Nhom8_nghien%20cuu%20mergetree%20trong%20clickhouse,%20danh%20gia%20tac%20dong%20cua%20sorting%20keys,%20indexgranularity,%20background%20merges%20va%20so%20sanh%20voi%20posgresql_BaoCao.pdf)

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
| **E1: Sorting Key** | Thứ tự cột trong khóa `ORDER BY` và hiệu quả cắt tỉa granule | Khóa tối ưu $K1 = (\text{CounterID}, \text{EventDate})$ cắt tỉa **99,84%** granule, tăng tốc truy vấn **7,76×** (từ 26,94 ms xuống 3,47 ms). Chỉ mục thưa trong RAM chỉ tốn **21 KiB**. | Luôn đặt cột có độ chọn lọc cao (high-cardinality equality) lên đầu khóa sắp xếp. |
| **E2: Index Granularity** | Đánh đổi giữa độ mịn granule $g$, kích thước chỉ mục và độ trễ đọc | $g = 2048$ tăng 4× bộ nhớ chỉ mục (85 KiB) nhưng không giảm độ trễ; $g = 32768$ tối ưu cho full scan (21,15 ms); $g = 8192$ là điểm cân bằng vàng. | Cấu hình $g = 8192$ là mặc định tối ưu; chỉ tăng $g$ với các bảng chuyên quét khối lượng lớn. |
| **E3: Batch Ingestion** | Tác động của kích thước lô nạp tới cơ chế hợp nhất nền (*Background Merges*) | Lô 1M nhanh gấp **3,19×** so với lô 10k (35,2 s vs 112,4 s), triệt tiêu **2.842 lượt merge nền** và giảm hệ số khuếch đại ghi từ **2,84×** xuống **1,02×**. | Tuyệt đối tránh chèn đơn dòng hoặc micro-batch nhỏ; duy trì lô nạp tối thiểu $\ge 100.000$ dòng. |
| **Mô hình OLS** | Dự báo độ trễ truy vấn dựa trên hàm chi phí nạp hạt dữ liệu | Mô hình $T_{\text{pred}} = \alpha + \beta \cdot R_{\text{est}}$ đạt $R^2 = 0,962$; sai số phần trăm tuyệt đối trung bình (**MAPE**) trên tập kiểm chứng 30M chỉ **7,64%** (nhỏ nhất **1,3%**). | Cho phép xây dựng bộ tối ưu hóa chi phí (Cost-based Optimizer) chính xác cao cho ClickHouse. |
| **Đối chứng PostgreSQL** | So sánh trực diện kiến trúc hướng cột và hàng trên OLAP | ClickHouse vượt trội hơn PostgreSQL từ **13,42×** (truy vấn lọc có chỉ mục) đến **36,00×** (truy vấn quét phân tích rộng); dung lượng nén nhỏ hơn **4,28×** (498 MiB vs 2.130 MiB). | ClickHouse là giải pháp chuyên biệt vượt trội cho lưu trữ và phân tích luồng sự kiện lớn. |
| **PoC Clickstream (Ch.5)** | Ứng dụng MergeTree/ReplacingMergeTree cho luồng 10.000 eps | Thu gọn dữ liệu **600×** (từ 36M dòng xuống 60.000 dòng state), độ trễ truy vấn Dashboard **< 4,5 ms** với 16 luồng đọc đồng thời. | Hiện thực hóa kiến trúc Lambda/Kappa phân tích clickstream thời gian thực với chi phí tối ưu. |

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
  - [Mục 4.1: Thiết lập Hệ thống Đối chứng ClickHouse vs PostgreSQL](chapter-4/4.1/README.md)
  - [Mục 4.2: Phân tích Kế hoạch Thực thi EXPLAIN và Quét Chỉ mục](chapter-4/4.3.2/README.md)
  - [Mục 4.3: So sánh Định lượng Độ trễ, Dung lượng và Tài nguyên](chapter-4/4.3.3/README.md)
  - [Mục 4.4: Tổng hợp Đánh đổi Kiến trúc và Khuyến nghị](chapter-4/4.4/README.md)
  - [Mục 4.6: Đối chứng Trực diện DuckDB 2.0.1 vs ClickHouse MergeTree](chapter-4/4.6/)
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

# PoC Clickstream 10.000 eps và xuất log JSON đầy đủ
python3 scripts/exp_ch5_poc_clickstream.py

# Tinh chỉnh và xuất hệ thống biểu đồ Hình 3.3 và Hình 5.2 (200 DPI)
python3 scripts/plot_figures_ch3_ch5.py
```

---

## 📊 CẤU TRÚC THƯ MỤC DỰ ÁN

```
clickhouse-mergetree-study/
├── .github/workflows/          # CI pipeline kiểm tra cú pháp và unit tests
├── configs/                    # protocol.json, protocol.e3.v2.json và comparison.json
├── data/                       # Dữ liệu 30 shard và các tập mẫu 1M, 3M, 10M
├── chapter-2/                  # Mã kiểm chứng và kết quả đo lý thuyết cơ chế MergeTree
├── chapter-3/                  # Dữ liệu thực nghiệm chính E1, E2, E3 và mô hình OLS
├── chapter-4/                  # Dữ liệu đối chứng đa hệ quản trị ClickHouse vs PostgreSQL vs DuckDB
├── chapter-5/                  # Triển khai giải pháp thực tiễn: Clickstream thời gian thực và PoC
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
├── report/                     # Báo cáo PDF chính thức, LaTeX main.tex, HTML preview, figures, uet_logo.png
├── results/                    # Dữ liệu đo đạc thực nghiệm thô từ 3 máy trạm
├── artifacts/                  # Hồ sơ thực nghiệm chính thức và các thí nghiệm mở rộng
│   ├── ha/laptop1/main01/      # Kết quả E1 chính thức
│   └── addons/laptop1/         # Log JSON mở rộng: duckdb, features, ch5 compact/wide, ch5 poc clickstream
├── scripts/                    # Điểm vào CLI và các kịch bản đo đạc chuyên sâu
│   ├── study.py                # CLI chính điều phối thực nghiệm
│   ├── compare_databases.py    # Benchmark đối chứng PostgreSQL
│   ├── exp_duckdb_vs_clickhouse.py
│   ├── exp_mergetree_features.py
│   ├── exp_ch5_compact_wide_and_final.py
│   ├── exp_ch5_poc_clickstream.py
│   └── plot_figures_ch3_ch5.py
├── src/mtstudy/                # Thư viện lõi Python (common, dataset, runner, model, analysis, comparison)
└── tests/                      # Bộ kiểm thử đơn vị test_core.py, test_comparison.py
```

---

## 📜 GIẤY PHÉP VÀ BẢN QUYỀN

Đề tài nghiên cứu học phần Hệ quản trị Cơ sở dữ liệu (DBMS) — Mã lớp: INT3202_I — Trường Đại học Công nghệ, Đại học Quốc gia Hà Nội (VNU-UET).  
Mã nguồn phát triển phục vụ mục đích học thuật và nghiên cứu khoa học. Dữ liệu ClickBench thuộc bản quyền của đội ngũ phát triển ClickHouse.
