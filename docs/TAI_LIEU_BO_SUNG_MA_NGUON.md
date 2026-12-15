# TÀI LIỆU BỔ SUNG: KIẾN TRÚC MÃ NGUỒN VÀ HƯỚNG DẪN KỸ THUẬT

> **Học phần**: Hệ quản trị Cơ sở dữ liệu (DBMS) — INT3202  
> **Đề tài**: Nghiên cứu MergeTree trong ClickHouse: Đánh giá tác động của Sorting Keys, Index Granularity, Background Merges và so sánh với PostgreSQL  
> **Nhóm thực hiện**: INT3202_I_GROUP_8 (Hà – Tuấn – Tài)  
> **Phiên bản mã nguồn**: v2.0 · [Báo cáo](../report/main.pdf) · [Thực nghiệm bổ sung](THUC_NGHIEM_BO_SUNG.md)

---

## 1. TỔNG QUAN HỆ THỐNG MÃ NGUỒN

Bộ mã nguồn của nghiên cứu được thiết kế với triết lý:
1. **Khả năng tái lập tuyệt đối (Reproducibility)**: Toàn bộ quy trình từ tải dữ liệu, chuẩn hóa, phân vùng, nạp bảng, đo lường truy vấn, khớp mô hình toán học đến sinh bảng biểu/biểu đồ đều được tự động hóa qua CLI và script độc lập.
2. **Không phụ thuộc thư viện ngoài cho runner lõi**: Tầng giao tiếp HTTP ClickHouse và runner đo lường chỉ sử dụng thư viện chuẩn của Python (`urllib.request`, `http.client`, `xml.etree.ElementTree`, `json`, `csv`). Các thư viện khoa học (`numpy`, `duckdb`, `matplotlib`) chỉ được sử dụng ở các module phân tích thống kê, đối chứng và vẽ hình.
3. **Phân tách trách nhiệm và cô lập thực nghiệm**: Mỗi thành viên/máy tính vận hành trên cơ sở dữ liệu riêng biệt (`mtr_<member>_<machine>_<run>`), không xung đột tài nguyên hay ghi đè kết quả.
4. **Cấu trúc tích hợp hai lớp**: Hệ thống vừa duy trì cấu trúc module mở rộng theo chương (`chapter-2/` đến `chapter-5/`) phục vụ thẩm định phân tán, vừa duy trì điểm vào CLI tập trung (`scripts/study.py`) và thư viện lõi chuẩn hóa (`src/mtstudy/`).

---

## 2. CẤU TRÚC THƯ MỤC DỰ ÁN

```
INT3202_I_GROUP_8_ClickHouseRepo/
├── .github/workflows/          # CI/CD tự động kiểm tra code style và unit tests
│   └── check.yml
├── configs/                    # Cấu hình thực nghiệm và file kết nối mẫu
│   ├── client.example.xml      # Mẫu cấu hình tài khoản ClickHouse cục bộ
│   ├── protocol.json           # Protocol chuẩn hóa (schema, queries, tham số)
│   ├── protocol.e3.v2.json     # Cấu hình độc lập cho thực nghiệm nạp E3
│   └── comparison.json         # Cấu hình đối chứng ClickHouse vs PostgreSQL
├── data/                       # Dữ liệu 30 shard Parquet và RowBinary (git-ignored)
│   ├── hits_0.parquet ... hits_92.parquet
│   ├── hits_0.rowbinary ... hits_92.rowbinary
│   ├── sample_1m.rowbinary, sample_3m.rowbinary, sample_10m.rowbinary
│   └── manifest.json, samples.json, sample_consistency.json
├── chapter-2/                  # Mã kiểm chứng và kết quả đo lý thuyết cơ chế MergeTree
├── chapter-3/                  # Dữ liệu thực nghiệm chính E1, E2, E3 và mô hình OLS
├── chapter-4/                  # Dữ liệu đối chứng đa hệ quản trị ClickHouse vs PostgreSQL vs DuckDB
├── chapter-5/                  # Triển khai giải pháp thực tiễn: Clickstream thời gian thực và PoC
├── docs/                       # Toàn bộ hệ thống tài liệu học thuật và tài liệu bổ sung
│   ├── TAI_LIEU_BO_SUNG_MA_NGUON.md        # [Tài liệu này] Kiến trúc mã nguồn và kỹ thuật
│   ├── TAI_LIEU_BO_SUNG_DU_LIEU.md          # Đặc tả dữ liệu, shard và quy chuẩn lấy mẫu
│   ├── TAI_LIEU_BO_SUNG_KICH_BAN_DEMO.md   # Kịch bản demo trình diễn 7 màn từng bước
│   ├── TAI_LIEU_BO_SUNG_KET_QUA_THUC_NGHIEM.md # Tổng hợp số liệu đo đạc & kiểm định Mann-Whitney U
│   ├── PROTOCOL_VI.md          # Quy chuẩn giao thức thực nghiệm chuẩn hóa (mergetree-v2)
│   ├── START_HERE_VI.md        # Hướng dẫn khởi động nhanh và tái lập toàn bộ nghiên cứu
│   ├── VALIDATION.md           # Biên bản kiểm định và nghiệm thu kỹ thuật toàn diện
│   └── figures/                # Biểu đồ khoa học chất lượng cao (450 DPI)
├── manifests/                  # Khóa toàn vẹn và phân tích dữ liệu
│   ├── hits30m.lock.json       # SHA-256 của toàn bộ 30 shard Parquet/RowBinary
│   ├── hits30m.profile.json    # Phân bố thống kê (CounterID, RegionID, Date)
│   ├── hits30m.sampling-audit.json # Kiểm định tính lồng nhau và phân bố mẫu
│   ├── hits30m.schema-audit.json   # Kiểm định kiểu dữ liệu và độ rộng byte
│   ├── hits30m.sources.json    # Danh mục nguồn gốc tải từ ClickBench AWS S3
│   ├── hits30m.e3.lock.json    # Khóa SHA-256 đợt đo nạp E3
│   └── README.md               # Quản lý manifest và quy trình xác thực
├── report/                     # Báo cáo học thuật LaTeX và tài liệu tổng kết
│   ├── main.pdf                # Báo cáo cuối kỳ, 58 trang
│   ├── main.tex                # Mã nguồn LaTeX báo cáo khoa học chính thức
│   ├── preview.html            # Bản xem trước HTML trực quan
│   ├── compile_latex_to_preview.py # Tạo trang xem trước PDF
│   ├── tables/                 # Thư mục đích xuất bảng LaTeX (.gitkeep)
│   ├── uet_logo.png            # Logo Đại học Công nghệ (VNU-UET)
│   └── fig*.png                # 16 ảnh nguồn, hình còn lại vẽ bằng TikZ
├── slides/presentation.pptx     # 24 slide
├── requirements-supplement.txt # Môi trường cho các phép đo bổ sung
├── results/                    # Dữ liệu thô thu thập từ các lần chạy benchmark
│   └── ha/laptop1/main01/      # Kết quả chi tiết lượt chạy chính của thành viên Hà
├── artifacts/                  # Hồ sơ log JSON mở rộng (bằng chứng E1–E3 & PG đặt theo chapter-3/ và chapter-4/)
│   ├── README.md
│   └── addons/
│       ├── README.md
│       ├── uet_*.json          # Sáu bộ kết quả bổ sung
│       └── laptop1/            # Kết quả đợt gốc
│           ├── duckdb_vs_clickhouse.json   # Đo đạc đối chứng DuckDB 2.0.1
│           ├── mergetree_features.json     # Skipping indexes, Projections, Spill
│           ├── ch5_compact_wide_final.json # Khảo sát Compact->Wide & FINAL
│           └── ch5_poc_clickstream.json    # Log PoC Clickstream 10.000 eps
├── scripts/                    # Scripts thực thi nghiên cứu và công cụ phụ trợ
│   ├── study.py                # Điểm vào CLI chính của dự án
│   ├── run_member.sh           # Script chạy tự động theo phân công thành viên (1 đợt E3 = 9 lượt)
│   ├── aggregate_e3_runs.py    # Tổng hợp 3 đợt E3 (27 lượt) theo Bảng 3.9
│   ├── smoke_test.py           # Test nhanh toàn bộ pipeline trên dữ liệu giả
│   ├── compare_databases.py    # Benchmark đối chứng PostgreSQL
│   ├── exp_uet_supplement.py
│   ├── exp_uet_cdc.py
│   ├── exp_duckdb_vs_clickhouse.py     # Script đối chứng DuckDB vs ClickHouse
│   ├── exp_mergetree_features.py       # Script khảo sát tính năng nâng cao MergeTree
│   ├── exp_ch5_compact_wide_and_final.py # Script đo lường PoC Chương 5 Compact->Wide
│   ├── exp_ch5_poc_clickstream.py      # Script kiểm chứng & tóm tắt log PoC Clickstream 36M
│   └── plot_figures_ch3_ch5.py         # Script kết xuất hệ thống biểu đồ Hình 3.3 và 5.2
├── src/mtstudy/                # Thư viện lõi Python của dự án
│   ├── __init__.py
│   ├── cli.py                  # Định nghĩa và phân phối các lệnh CLI
│   ├── common.py               # HTTP Client, I/O JSON/CSV, hàm thống kê
│   ├── comparison.py           # Bộ điều phối so sánh trực diện ClickHouse - PostgreSQL
│   ├── dataset.py              # Xử lý shard, chuyển đổi RowBinary, lấy mẫu
│   ├── runner.py               # Điều phối vòng đời bảng, đo đạc nạp/đọc
│   ├── model.py                # Mô hình chi phí toán học tuyến tính
│   └── analysis.py             # Tổng hợp số liệu, vẽ biểu đồ, xuất LaTeX
├── tests/                      # Bộ kiểm thử đơn vị tự động
│   ├── test_core.py            # Unit tests kiểm tra logic cốt lõi & tái lập (11 tests)
│   └── test_comparison.py      # Unit tests kiểm tra logic đối chứng PostgreSQL (7 tests)
├── requirements.txt            # Thư viện phụ thuộc cho runner chính
├── requirements-comparison.txt # Thư viện phụ thuộc cho đối chứng PostgreSQL (psycopg[binary]==3.3.9)
└── README.md                   # Hướng dẫn tổng quan repository
```

---

## 3. KIẾN TRÚC CÁC MODULE TRONG `src/mtstudy/`

```mermaid
flowchart TD
    CLI[cli.py: Điểm tiếp nhận lệnh dòng lệnh] --> DATASET[dataset.py: Chuẩn bị & lấy mẫu dữ liệu]
    CLI --> RUNNER[runner.py: Điều phối thực nghiệm Run]
    CLI --> ANALYSIS[analysis.py: Phân tích & sinh báo cáo]
    CLI --> COMPARISON[comparison.py: Đối chứng PostgreSQL]
    
    RUNNER --> COMMON[common.py: ClickHouse HTTP Client & Tiện ích]
    ANALYSIS --> MODEL[model.py: Mô hình chi phí tuyến tính]
    ANALYSIS --> COMMON
    DATASET --> COMMON
    COMPARISON --> COMMON
```

### 3.1. `mtstudy.common` — Hạ tầng kết nối và tiện ích toán học
- **`Client`**: Lớp bao đóng kết nối HTTP nguyên bản tới ClickHouse Server (mặc định cổng `8123`).
  - Hỗ trợ gửi truy vấn qua phương thức POST, truyền tải cấu hình tối ưu (`max_threads`, `use_query_cache=0`).
  - Đọc cấu hình xác thực từ XML (`client.xml`) hoặc biến môi trường `CH_HOST`, `CH_HTTP_PORT`, `CH_USER`, `CH_PASSWORD`.
  - Hàm `execute()`: Thực thi DDL/INSERT và trả về text phản hồi.
  - Hàm `rows()`: Thực thi truy vấn với định dạng `FORMAT JSONEachRow` hoặc `FORMAT TabSeparatedWithNamesAndTypes`, tự động phân tích cú pháp sang kiểu dữ liệu Python.
- **Xử lý thống kê**:
  - `median()`, `percentile()`: Tính trung vị, phân vị Q1, Q3, IQR chính xác.
  - `distribution()`: Tính bộ chỉ số thống kê mô tả (count, median, q1, q3, iqr) cho mảng số liệu latency.
- **Tiện ích hệ thống**:
  - `utc()`: Trả về dấu thời gian ISO 8601 chuẩn UTC.
  - `read()` / `save()`: Đọc và ghi tệp JSON/CSV với mã hóa UTF-8 an toàn.
  - `quote()`: Xử lý ký tự đặc biệt trong câu lệnh SQL để chống lỗi cú pháp.

### 3.2. `mtstudy.dataset` — Tải, chuyển đổi định dạng và lấy mẫu xác định
- **Quy trình chuẩn bị dữ liệu**:
  - Tải 30 phân đoạn dữ liệu chuẩn từ nguồn ClickBench hits gốc (tệp Parquet nén zstd).
  - Trích xuất chính xác 12 cột số/ngày/giờ được quy định trong `configs/protocol.json`.
  - Chuyển đổi luồng byte nhị phân sang định dạng `RowBinary` chuẩn hóa của ClickHouse với độ rộng cố định **đúng 44 byte/dòng**:
    - `WatchID`: 8 byte (`Int64`).
    - `UserID`: 8 byte (`Int64`).
    - `CounterID`: 4 byte (`Int32`).
    - `EventDate`: 2 byte (`Date` — Epoch day).
    - `EventTime`: 4 byte (`DateTime('UTC')` — Unix epoch UTC).
    - `RegionID`: 4 byte (`Int32`).
    - 5 cờ / kích thước `Int16` (2 byte mỗi cột): `AdvEngineID`, `IsRefresh`, `ResolutionWidth`, `ResolutionHeight`, `DontCountHits`.
    - `ResponseEndTiming`: 4 byte (`Int32`).
- **Thuật toán lấy mẫu hệ thống lồng nhau (Nested Systematic Sampling)**:
  - Để đảm bảo tính lồng nhau hoàn hảo ($1M \subset 3M \subset 10M \subset 30M$) và phân bố đồng đều trên toàn bộ 30 shard mà không phụ thuộc vào bộ sinh số ngẫu nhiên:
    $$\text{Tập 1M} = \{ r \mid \text{global\_row\_index}(r) \pmod{30} < 1 \}$$
    $$\text{Tập 3M} = \{ r \mid \text{global\_row\_index}(r) \pmod{30} < 3 \}$$
    $$\text{Tập 10M} = \{ r \mid \text{global\_row\_index}(r) \pmod{30} < 10 \}$$
    $$\text{Tập 30M} = \text{Toàn bộ 30 shard (30.000.000 dòng)}$$
- **Kiểm định tính toàn vẹn (Fingerprinting)**:
  - Sinh mã băm SHA-256 cho từng tệp Parquet và RowBinary, ghi nhận vào `manifests/hits30m.lock.json`.
  - Tính checksum nội dung tuần tự của các cột dữ liệu để đảm bảo tệp RowBinary đại diện 100% dữ liệu gốc trong Parquet.

### 3.3. `mtstudy.runner` — Quản trị vòng đời thực nghiệm
Lớp `Run` điều phối các pha thực nghiệm trên môi trường ClickHouse:
- **`initialize()`**:
  - Tạo cơ sở dữ liệu biệt lập: `mtr_<member>_<machine>_<run>`.
  - Khởi tạo thư mục kết quả `results/<member>/<machine>/<run>/` kèm các thư mục con: `ddl/`, `queries/`, `explain/`, `summary/`, `figures/`.
  - Thu thập thông tin phần cứng và môi trường chạy (`environment.json`): phiên bản OS, nhân Linux, xung nhịp CPU, dung lượng RAM, phiên bản ClickHouse Server, múi giờ.
- **`build()`**:
  - Sinh và thực thi câu lệnh `CREATE TABLE` tương ứng với biến thể thực nghiệm:
    - **Thực nghiệm E1**: Bảng `keys_<scale>_k0` (khóa `tuple()`), `keys_<scale>_k1` (khóa `(CounterID, EventDate)`), `keys_<scale>_k2` (khóa `(EventDate, CounterID)`). Cố định `index_granularity = 8192`.
    - **Thực nghiệm E2**: Bảng `granularity_<scale>_g2048`, `granularity_<scale>_g8192`, `granularity_<scale>_g32768`. Cố định khóa K1.
  - Nạp dữ liệu qua HTTP streaming với `FORMAT RowBinary`.
  - Ép gom thành một part duy nhất thông qua lệnh `OPTIMIZE TABLE ... FINAL` (được kiểm soát chặt chẽ trong E1/E2 để cô lập cấu trúc part).
- **`queries()`**:
  - Thực thi tuần tự 5 kịch bản truy vấn chuẩn hóa ($W0, W1, W2, W3, W4$).
  - Giao thức đo lường nghiêm ngặt:
    - **2 lần chạy khởi động (warmup)**: Loại bỏ chi phí nạp metadata và mở tệp ban đầu.
    - **10 lần đo chính thức**: Ghi nhận thời gian đo từ phía Client (`client_ms`) và từ phía Server (`server_ms`).
    - Lấy thông tin giải phẫu từ ClickHouse: `read_rows`, `read_bytes`, `memory_bytes`, `selected_marks`, `total_marks` từ `system.query_log` và `EXPLAIN indexes = 1`.
  - Đảm bảo vô hiệu hóa cache: `use_query_cache = 0`, `use_query_condition_cache = 0`.
- **`ingest()`**:
  - Thực nghiệm E3: Đo lường cơ chế gom lô (Batch Ingestion) với các kích cỡ 10.000, 100.000 và 1.000.000 dòng/lệnh.
  - Ghi nhận thời gian xác nhận ghi của Client (`T_ACK`), số lượng data parts ban đầu sinh ra, theo dõi các lượt hợp nhất nền tự nhiên qua bảng `system.merges` và `system.part_log`.

### 3.4. `mtstudy.model` — Mô hình chi phí toán học tuyến tính
Xây dựng mô hình ước lượng thời gian thực thi truy vấn dựa trên số hạt dữ liệu được quét:
$$T_{\text{predicted}} = \alpha + \beta \cdot R_{\text{est}}$$
Trong đó:
- $R_{\text{est}} = \min(N, \text{selected\_marks} \times g)$: Số lượng dòng ước tính phải nạp vào bộ nhớ.
- $\alpha$: Chi phí khởi tạo cố định của câu truy vấn (AST parsing, query planning, điều phối luồng thread).
- $\beta$: Chi phí biên trên mỗi dòng quét và giải nén qua bộ lọc vector hóa SIMD.
- Module cung cấp hàm khớp bình phương tối thiểu (Ordinary Least Squares - OLS), tính toán hệ số xác định hiệu chỉnh $R^2$, độ lệch chuẩn phần dư, và kiểm chứng chéo trên tập holdout 30M.

### 3.5. `mtstudy.analysis` — Xử lý kết quả, trực quan hóa và xuất bản
- **`calibrate()`**: Khớp các tham số $\alpha, \beta$ của mô hình trên các tập dữ liệu nhỏ (1M, 3M, 10M).
- **`forecast()`**: Áp dụng mô hình đã huấn luyện để dự báo độ trễ trên tập kiểm chứng 30M và tính sai số phần trăm tuyệt đối trung bình (MAPE).
- **`compare()`**: Đánh giá tương quan giữa các biến thể khóa, tính hệ số tăng tốc (Speedup factor) và tỷ lệ cắt tỉa hạt dữ liệu (Pruning ratio).
- **`summarize()`**: Xuất dữ liệu thống kê tổng hợp ra các tệp CSV (`queries.csv`, `storage.csv`, `estimated_vs_actual.csv`).
- **`plot()`**: Sử dụng `matplotlib` sinh hệ thống biểu đồ chuẩn khoa học: biểu đồ hộp (Boxplot) thể hiện phân bố độ trễ, biểu đồ thanh so sánh pruning, biểu đồ hồi quy tuyến tính.
- **`export_latex()`**: Tự động chuyển đổi các bảng số liệu CSV sang định dạng bảng mã LaTeX sẵn sàng chèn vào báo cáo chính (`report/tables/`).

### 3.6. `mtstudy.comparison` — Đo đạc đối chứng ClickHouse vs PostgreSQL
- **Hỗ trợ thực nghiệm Chương 4**:
  - Quản lý kết nối PostgreSQL qua thư viện `psycopg` (`psycopg[binary]==3.3.9`).
  - Tự động nạp dữ liệu vào bảng Heap của PostgreSQL, tạo các chỉ mục đối chứng: B-tree đa cột trên `(counter_id, event_date)` và chỉ mục khối BRIN (Block Range Index) với `pages_per_range = 128`.
  - Đo lường dung lượng tệp cơ sở dữ liệu trên đĩa qua hàm `pg_total_relation_size()`.
  - Thu thập kế hoạch thực thi `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)` để đo đạc chính xác số shared hit buffers và thời gian thực thi máy chủ.

---

## 4. CHI TIẾT CÁC SCRIPT THỰC NGHIỆM BỔ SUNG TRONG `scripts/`

Ngoài runner lõi, repository bổ sung 5 kịch bản thực nghiệm chuyên sâu nhằm mở rộng phạm vi nghiên cứu, đối chứng đa hệ quản trị và kiểm chứng giải pháp thực tế:

### 4.1. `scripts/exp_duckdb_vs_clickhouse.py`
- **Mục tiêu**: Thực nghiệm đối chứng trực diện giữa ClickHouse MergeTree và DuckDB 2.0.1 (hệ quản trị OLAP nhúng hướng cột hàng đầu hiện nay) trên đúng 30 triệu dòng ClickBench hits và 4 luồng xử lý song song.
- **Phương pháp luận**:
  - Xuất dữ liệu từ ClickHouse sang tệp trung gian Apache Parquet chuẩn trong thư mục tạm riêng cho mỗi lần chạy.
  - Nạp và tạo bảng trong DuckDB, đo lường thời gian xây dựng (`duck_build_s`) và dung lượng tệp cơ sở dữ liệu (`storage_bytes`).
  - Thực thi chuỗi 5 truy vấn phân tích $W0..W4$ trên cả hai hệ quản trị (10 lượt lặp đo lường sau 2 lượt warmup).
  - Áp dụng kiểm định hoán vị phi tham số **Mann-Whitney U Test** với 50.000 hoán vị (`perm_mwu`) để kiểm tra mức độ có ý nghĩa thống kê của sự chênh lệch hiệu năng.
- **Đầu ra**: Tệp `chapter-4/4.6/results/duckdb_vs_clickhouse_ver1.json` và `artifacts/addons/laptop1/duckdb_vs_clickhouse.json`.

### 4.2. `scripts/exp_mergetree_features.py`
- **Mục tiêu**: Giải phẫu sâu các tính năng vật lý nâng cao của ClickHouse MergeTree:
  1. Đánh giá hiệu quả của **Chỉ mục Bỏ qua (Skipping Indexes)**: Tạo bảng với `minmax` và `bloom_filter` trên cột `RegionID`. So sánh khả năng cắt tỉa khi truy vấn trên cột không nằm ở tiền tố khóa ($W4$).
  2. Đánh giá tính năng **Phép chiếu (Projections)**: Tạo bảng có `PROJECTION` được sắp xếp tối ưu theo `RegionID`. Đo lường tốc độ tăng tốc khi ClickHouse tự động chuyển hướng truy vấn sang bản chiếu con.
  3. Kiểm chứng cơ chế **Tràn đĩa khi cạn kiệt bộ nhớ (External Memory Spill)**: Chạy đối chứng giới hạn bảo vệ `max_memory_usage = 80000000` (~76,29 MiB, tắt spill $\to$ gặp lỗi `MEMORY_LIMIT_EXCEEDED` ở 77,62 MiB), sau đó bật `max_bytes_before_external_group_by = 60000000` (cùng `max_memory_usage = 350000000`), chứng minh ClickHouse hoàn tất truy vấn trên 10 triệu dòng (đỉnh RAM `144,7 MiB`, 33 tệp tạm trên đĩa) bằng cách chuyển khối gom nhóm tạm xuống đĩa thay vì sập lỗi bộ nhớ.
- **Đầu ra**: Tệp `chapter-3/3.6.6/results/mergetree_features_ver1.json` và `artifacts/addons/laptop1/mergetree_features.json`.

### 4.3. `scripts/exp_ch5_compact_wide_and_final.py`
- **Mục tiêu**: Kiểm chứng thực nghiệm PoC Chương 5 — Hệ thống phân tích Clickstream thời gian thực:
  1. **Chuyển dịch phân đoạn từ Compact sang Wide**: Bơm 20 lô dữ liệu vi mô (micro-batches) liên tục mỗi 500 ms vào bảng trạng thái dưới áp lực **16 luồng đọc đồng thời**, quan sát các batch `Compact` (`~25,4 KiB/part`) hợp nhất dần cùng các `Wide` part kích thước lớn (`81,3 MB` tổng part cuối, `p95` đọc giữ ở `35,67 ms`).
  2. **Đo lường chi phí `FINAL` trong ReplacingMergeTree**: Đo trên bảng `ReplacingMergeTree` 2 parts (`1,8M` dòng, 5% cập nhật) cho thấy truy vấn lọc hẹp `page_id = 42` tăng độ trễ từ `8,53 ms` lên `9,98 ms` (`1,17×`), còn truy vấn quét toàn bảng `1,8M` dòng dùng `FINAL` mất tới **`51,12 ms`** (`p95 = 94,22 ms`) do phải giải mã và trộn loại trùng lúc đọc — khẳng định ưu thế của cộng dồn gia tăng trên `AggregatingMergeTree`.
- **Đầu ra**: Tệp `chapter-5/5.3/results/ch5_compact_wide_final_ver1.json` và `artifacts/addons/laptop1/ch5_compact_wide_final.json`.

### 4.4. `scripts/exp_ch5_poc_clickstream.py`
- **Mục tiêu**: Script kiểm chứng ngoại tuyến (offline verifier) và tóm tắt số liệu cho hồ sơ log đã đóng băng của PoC 36.000.000 sự kiện clickstream (`artifacts/addons/laptop1/ch5_poc_clickstream.json`), kiểm tra các bất biến của 4 bảng kết quả trong Chương 5 và Phụ lục B:
  - Tỷ lệ thu gọn dòng **600×** (36.000.000 sự kiện xuống 60.000 bản ghi trạng thái `AggregatingMergeTree`, Bảng 5.1).
  - Độ trễ Dashboard HTTP dưới tải đọc đồng thời `C = 1..128` (`g = 256`, `C = 16`, `p95 = 19,95 ms < 50 ms`, Bảng 5.2) và stream Compact vs Wide (Bảng 5.3).
  - Độ chính xác `uniqHLL12` (`0,76%`) và tính đúng đắn bù trừ đại số của giao dịch hoàn trả (`refund`) không phát sinh `MUTATION` (Bảng B.1). *(Ghi chú: Kịch bản chạy trực tiếp trên ClickHouse cho Compact→Wide streaming và `ReplacingMergeTree FINAL` ở Bảng B.2 nằm ở `scripts/exp_ch5_compact_wide_and_final.py`.)*
- **Đầu vào kiểm chứng**: Tệp `artifacts/addons/laptop1/ch5_poc_clickstream.json`.

### 4.5. `scripts/plot_figures_ch3_ch5.py`
- **Mục tiêu**: Tự động trích xuất các số đo định lượng từ các tệp log JSON/CSV và kết xuất trực tiếp các biểu đồ chuẩn mực khoa học (200 DPI) bằng thư viện `matplotlib`:
  - **Hình 3.3**: Dự báo độ trễ truy vấn E1 ở bên trái và ngoại suy thời gian nạp E3 ở bên phải.
  - **Hình 5.2**: Độ trễ/thông lượng khi tăng số kết nối đồng thời và các phân vị độ trễ ghi–đọc dưới luồng micro-batch 500 ms.
- **Đầu ra**: Các bản dựng mới trong `results/addons/figures_*/` (`fig3_3.png`, `fig5_2.png`).

---

## 5. HƯỚNG DẪN CÀI ĐẶT VÀ SỬ DỤNG MÃ NGUỒN

### 5.1. Yêu cầu môi trường
- **Hệ điều hành**: Linux (Ubuntu 22.04 LTS hoặc WSL2 trên Windows).
- **ClickHouse**: Dùng `26.10.4.207` cho E1 và `26.10.3.7` cho E2 và E3. Cả 3 thành phần Server, Client và Local phải đồng nhất phiên bản.
- **PostgreSQL**: Phiên bản `18.6` (phục vụ đối chứng Chương 4).
- **Python**: Phiên bản $\ge 3.10$.
- **Tài nguyên tối thiểu**: 4 Cores CPU, 16 GB RAM, 50 GB dung lượng ổ cứng SSD (ưu tiên NVMe).

### 5.2. Cài đặt các thư viện phụ thuộc
```bash
# Kích hoạt môi trường ảo Python
python3 -m venv .venv
source .venv/bin/activate

# Cài đặt các gói phụ trợ runner và đối chứng
# Gồm DuckDB 2.0.1, NumPy và Matplotlib
python3 -m pip install -r requirements.txt
python3 -m pip install -r requirements-comparison.txt
```

### 5.3. Cấu hình xác thực an toàn (`client.xml`)
Không bao giờ ghi mật khẩu vào code hoặc commit lên GitHub. Tạo tệp XML bên ngoài repository:
```bash
mkdir -p ~/.config/mergetree-study
cat << 'EOF' > ~/.config/mergetree-study/client.xml
<config>
    <host>127.0.0.1</host>
    <user>default</user>
    <password>YOUR_PASSWORD_HERE</password>
</config>
EOF
chmod 600 ~/.config/mergetree-study/client.xml

# Khai báo biến môi trường trỏ đến tệp cấu hình
export CH_CONFIG="$HOME/.config/mergetree-study/client.xml"
export CH_HOST=127.0.0.1
export CH_HTTP_PORT=8123
```

### 5.4. Kiểm tra trạng thái hệ thống
```bash
# Kiểm tra kết nối HTTP và thu thập thông tin môi trường
python3 scripts/study.py status
```

### 5.5. Chạy bộ kiểm thử tự động (Unit Tests)
```bash
python3 -m unittest discover -s tests -v
```
*Kết quả mong đợi*: Toàn bộ các kiểm thử về schema, tính toàn vẹn mẫu lồng nhau, bảo toàn ranh giới byte của batch, tính hội tụ của mô hình chi phí và ngữ nghĩa đối chiếu PostgreSQL đều đạt trạng thái `OK`.

### 5.6. Thực thi nhanh toàn bộ quy trình (Smoke Test)
Để kiểm tra tính thông suốt của toàn bộ chuỗi công cụ mà không cần đợi nạp 30 triệu dòng, chạy smoke test trên dữ liệu giả lập (30.000 dòng):
```bash
# Dùng --member ha trên máy E1 và --member tai trên máy E3
python3 scripts/smoke_test.py --member tuan
```

---

## 6. QUY TRÌNH TÁI LẬP CÁC THỰC NGHIỆM CHÍNH

Chuẩn bị dữ liệu trên từng máy trước khi khởi tạo phiên đo.

```bash
python3 scripts/study.py dataset --shards 30 --lock manifests/hits30m.lock.json
```

### 6.1. Thực nghiệm E1: Tác động của Sorting Key (Thành viên Hà)

Dùng ClickHouse `26.10.4.207` cho E1. Cấu hình `ha` chọn phiên bản này khi khởi tạo. Chạy trên máy đã chuẩn bị đủ 30 shard, với mã phiên mới cho mỗi lần đo.

```bash
export E1_RUN=main01
bash scripts/run_member.sh ha laptop1 "$E1_RUN"
python3 scripts/study.py plot --member ha --machine laptop1 --run "$E1_RUN"
```

Script dựng bảng và đo W0–W4 lần lượt trên 1M, 3M và 10M dòng. Sau bước `fit`, script dựng bảng 30M, chạy `forecast` để lưu dự báo rồi mới đo `queries` trên 30M. Hai bước cuối là `compare` và `summarize`.

### 6.2. Thực nghiệm E2: Tác động của Index Granularity (Thành viên Tuấn)
Dùng ClickHouse `26.10.3.7` với giao thức mặc định trong `configs/protocol.json`.

```bash
python3 scripts/study.py init --member tuan --machine wsl_xeon --run main01
python3 scripts/study.py build --member tuan --machine wsl_xeon --run main01 --experiment granularity --scale 30m
python3 scripts/study.py queries --member tuan --machine wsl_xeon --run main01 --experiment granularity --scale 30m
python3 scripts/study.py summarize --member tuan --machine wsl_xeon --run main01
```

### 6.3. Thực nghiệm E3: Tác động của Batch Ingestion & Merges (Thành viên Tài)

Dùng ClickHouse `26.10.3.7` và bật `system.part_log`. Mỗi lần gọi `scripts/run_member.sh tai` thực thi **1 đợt gồm 9 lượt nạp** (3 cỡ lô × 3 vòng). Để tái lập đầy đủ **3 đợt × 9 lượt = 27 lượt** như Bảng 3.9 trong báo cáo, chạy tuần tự 3 mã phiên độc lập rồi tổng hợp kết quả trên máy đã chuẩn bị dữ liệu trong `data/`:

```bash
# Chạy đủ 3 đợt độc lập (tổng 27 lượt nạp 30M dòng) và hậu kiểm từng đợt
for r in main01 main02 main03; do
  bash scripts/run_member.sh tai laptop_i5 "$r"
  python3 scripts/e3_check_results.py --machine laptop_i5 --run "$r" --scale 30m
done

# Tổng hợp 27 lượt thành trung bình chung, SD giữa 3 đợt, trung vị và IQR như Bảng 3.9
python3 scripts/aggregate_e3_runs.py --machine laptop_i5 --runs main01 main02 main03 --scale 30m
```

Ở mỗi đợt, `run_member.sh` chạy `python3 scripts/audit_e3_sources.py` trước `init` để đối chiếu Parquet với RowBinary, kiểm tra dấu vân tay của 30 triệu dòng và ghi `fingerprints` vào `data/manifest.json`. Sau đó `init` dùng `configs/protocol.e3.v2.json`, lưu bản sao manifest riêng cho phiên chạy rồi chạy `ingest` (9 lượt) và `summarize`. Cuối cùng `scripts/aggregate_e3_runs.py` kiểm tra tính nhất quán giữa 3 đợt và xuất `all_27_cases.csv`, `per_run_summary.csv`, `aggregate_summary.csv` cùng `verification.json` vào thư mục mới trong `results/tai/laptop_i5/`. Nếu đã khởi tạo phiên thiếu `fingerprints`, hãy dùng mã phiên mới.

### 6.4. Thực nghiệm Mở rộng & Đối chứng Đa hệ quản trị
Hai script DuckDB và MergeTree dùng bảng 10M hoặc 30M của E1 trên máy `laptop1`. Biến `E1_RUN` mặc định là `main01` và phải khớp phiên E1 đã đo. Ba script đo mở rộng lưu kết quả mới vào các thư mục riêng trong `results/addons/`. Script tạo database tạm sẽ chỉ dọn database do chính lần chạy đó tạo.

```bash
# Đối chứng DuckDB vs ClickHouse
python3 scripts/exp_duckdb_vs_clickhouse.py

# Khảo sát Skipping Index, Projections & Spill
python3 scripts/exp_mergetree_features.py

# Khảo sát PoC Chương 5: Streaming Micro-batching & ReplacingMergeTree FINAL
python3 scripts/exp_ch5_compact_wide_and_final.py

# Kiểm chứng & tóm tắt log PoC Clickstream 36M (Bảng 5.1, 5.2, 5.3, B.1)
python3 scripts/exp_ch5_poc_clickstream.py

# Xuất hệ thống biểu đồ Hình 3.3 và 5.2
python3 scripts/plot_figures_ch3_ch5.py
```

---

## 7. KẾT LUẬN VÀ LIÊN HỆ TÀI LIỆU

Có thể đối chiếu [báo cáo](../report/main.pdf) với [danh mục dữ liệu](../artifacts/addons/README.md) và [hướng dẫn tái lập](THUC_NGHIEM_BO_SUNG.md).

Để tìm hiểu sâu hơn về các khía cạnh khác của nghiên cứu, vui lòng tham khảo các tài liệu bổ sung liên kết dưới đây:
- [Tài liệu Bổ sung Dữ liệu](TAI_LIEU_BO_SUNG_DU_LIEU.md): Đặc tả cấu trúc 12 cột, 30 shard và cơ chế lấy mẫu lồng nhau.
- [Tài liệu Bổ sung Kịch bản Demo](TAI_LIEU_BO_SUNG_KICH_BAN_DEMO.md): Kịch bản trình diễn trực tiếp 7 màn từng bước.
- [Tài liệu Bổ sung Kết quả Thực nghiệm](TAI_LIEU_BO_SUNG_KET_QUA_THUC_NGHIEM.md): Bảng số liệu chi tiết và kiểm định thống kê Mann-Whitney U.
- [Biên bản Nghiệm thu Kỹ thuật & Kiểm định Chất lượng](VALIDATION.md): Tổng hợp nghiệm thu 12 bài unit tests và độ toàn vẹn hệ thống.
- [Quy chuẩn Giao thức Thực nghiệm Chuẩn hóa](PROTOCOL_VI.md): Đặc tả ma trận đối chứng và công thức đo lường.
- [Hướng dẫn Khởi động và Tái lập Toàn bộ Nghiên cứu](START_HERE_VI.md): Lộ trình từng bước khởi chạy dự án từ đầu.
