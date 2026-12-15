# TÀI LIỆU BỔ SUNG: KỊCH BẢN TRÌNH DIỄN VÀ BẢO VỆ ĐỒ ÁN (DEMO WALKTHROUGH)

> **Học phần**: Hệ quản trị Cơ sở dữ liệu (DBMS) — INT3202  
> **Đề tài**: Nghiên cứu MergeTree trong ClickHouse: Đánh giá tác động của Sorting Keys, Index Granularity, Background Merges và so sánh với PostgreSQL  
> **Nhóm thực hiện**: INT3202_I_GROUP_8 (Hà – Tuấn – Tài)  
> **Phiên bản tài liệu**: v1.0 · [Báo cáo](../report/main.pdf) · [Thực nghiệm bổ sung](THUC_NGHIEM_BO_SUNG.md)

---

## 1. MỤC ĐÍCH VÀ CẤU TRÚC BUỔI TRÌNH DIỄN (DEMO)

Tài liệu này cung cấp kịch bản thực nghiệm trực tiếp từng bước (step-by-step interactive demo walkthrough) nhằm phục vụ các buổi báo cáo, phản biện hoặc kiểm tra đồ án với giảng viên.

Cấu trúc kịch bản được phân bổ theo 7 màn trình diễn logic:
- **Pha 1**: Kiểm tra môi trường, kết nối và tính toàn vẹn của 30 triệu bản ghi (1 phút).
- **Pha 2**: Giải phẫu vật lý Data Parts trên đĩa và tệp Marks (2 phút).
- **Pha 3 (Trọng tâm 1)**: Demo Thực nghiệm E1 — Quyền năng của Sorting Key & Cắt tỉa Granule 99,84% (3 phút).
- **Pha 4**: Demo Thực nghiệm E2 — Đánh đổi độ mịn Granule, Marks và RAM (2 phút).
- **Pha 5**: Demo Thực nghiệm E3 — Trực quan hóa cơ chế Background Merges & Part Lifecycle (3 phút).
- **Pha 6**: Demo Đối chứng Đa hệ quản trị: ClickHouse vs DuckDB vs PostgreSQL (3 phút).
- **Pha 7 (Trọng tâm 2)**: Demo PoC Chương 5 — Pipeline Clickstream 10.000 sự kiện/giây với AggregatingMergeTree (4 phút).

---

## 2. CHUẨN BỊ MÔI TRƯỜNG & CHEAT-SHEET LỆNH NHANH

### 2.1. Kiểm tra trạng thái dịch vụ trước khi lên bảng demo
Mở terminal Ubuntu trên WSL2 (hoặc Linux Server), kích hoạt môi trường và kiểm tra trạng thái dịch vụ ClickHouse:

```bash
# Di chuyển vào thư mục dự án
cd /path/to/INT3202_I_GROUP_8_ClickHouseRepo

# Kích hoạt môi trường Python ảo
source .venv/bin/activate

# Khai báo cấu hình kết nối ClickHouse cục bộ
export CH_CONFIG="$HOME/.config/mergetree-study/client.xml"
export CH_HOST=127.0.0.1
export CH_HTTP_PORT=8123

# Kiểm tra tình trạng kết nối HTTP và thông số phần cứng
python3 scripts/study.py status
```
*Kết quả hiển thị*: JSON chứa phiên bản ClickHouse (`26.10.x`), CPU, bộ nhớ RAM và múi giờ hệ thống.

---

## 3. CHI TIẾT 7 MÀN TRÌNH DIỄN TRỰC TIẾP

### MÀN 1: KIỂM TRA MÔI TRƯỜNG VÀ THẨM ĐỊNH TOÀN VẸN DỮ LIỆU
**Mục tiêu**: Chứng minh dữ liệu thực nghiệm là 30 triệu dòng ClickBench thật, hoàn toàn nguyên bản, được quản lý bằng mã băm SHA-256 xác thực.

1. **Kiểm tra phiên bản ClickHouse Client**:
   ```bash
   clickhouse-client --config-file="$CH_CONFIG" --query "SELECT version(), timezone()"
   ```
2. **Xác thực toàn vẹn 30 shard Parquet và RowBinary bằng Manifest Lock**:
   ```bash
   python3 scripts/study.py dataset --shards 30 --lock manifests/hits30m.lock.json
   ```
   *Điểm nhấn cho giảng viên*: Toàn bộ 30 tệp dữ liệu đều được kiểm tra mã băm SHA-256 trùng khớp 100% với tệp khóa `hits30m.lock.json`, chứng minh tính tái lập khoa học tuyệt đối.

---

### MÀN 2: GIẢI PHẪU VẬT LÝ DATA PARTS VÀ CẤU TRÚC TỆP MARKS
**Mục tiêu**: Trực quan hóa cấu trúc lưu trữ phân cấp Table $\to$ Partition $\to$ Part $\to$ Granule của MergeTree.

1. **Truy vấn bảng hệ thống `system.parts` trên bảng 30 triệu dòng**:
   ```sql
   SELECT 
       table,
       name AS part_name,
       part_type,
       active,
       marks,
       rows,
       formatReadableSize(bytes_on_disk) AS disk_size,
       formatReadableSize(data_uncompressed_bytes) AS uncompressed_size,
       round(data_uncompressed_bytes / bytes_on_disk, 2) AS compression_ratio
   FROM system.parts 
   WHERE database = 'mtr_ha_laptop1_main01' AND table LIKE 'keys_30m_%' AND active = 1;
   ```
   *Quan sát thực tế*:
   - `part_type = 'Wide'`: Mỗi cột dữ liệu được lưu thành các tệp riêng biệt.
   - `rows = 30000000`: Đúng 30 triệu dòng.
   - `marks = 3663`: Số hạt dữ liệu logic (ứng với $30.000.000 / 8192 \approx 3663$ marks).
   - `compression_ratio = 2.31×`: Dữ liệu gốc 1.150 MiB được nén LZ4 chỉ còn 498 MiB.

2. **Khám phá các tệp vật lý trực tiếp trên hệ thống tệp Linux**:
   ```bash
   # Mở thư mục lưu trữ part của ClickHouse (yêu cầu quyền đọc thư mục dữ liệu)
   # Hoặc minh họa qua cấu trúc danh mục tệp
   ls -lh /var/lib/clickhouse/data/mtr_ha_laptop1_main01/keys_30m_k1/all_1_1_0/ | head -n 15
   ```
   *Giải thích cho hội đồng*:
   - `CounterID.bin`: Luồng dữ liệu nén của cột `CounterID`.
   - `CounterID.mrk2`: Tệp đánh dấu (marks) chứa cặp tọa độ: `offset_in_compressed_file` (vị trí khối nén 64KB-1MB) và `offset_in_decompressed_block` (vị trí hạt granule sau giải nén trong RAM).
   - `primary.idx`: Chỉ mục chính thưa, chứa giá trị khóa đầu tiên của từng granule, được nạp thường trực vào RAM chỉ tốn đúng **21 KiB**.

---

### MÀN 3: THỰC NGHIỆM E1 — QUYỀN NĂNG CỦA SORTING KEY VÀ CẮT TỈA GRANULE
**Mục tiêu**: Thực hiện so sánh trực tiếp "Side-by-Side" giữa bảng không có khóa ($K0$) và bảng có khóa phù hợp ($K1$).

1. **Chạy truy vấn W1 trên bảng K0 (`ORDER BY tuple()` — Quét toàn bộ)**:
   ```bash
   clickhouse-client --config-file="$CH_CONFIG" --database="mtr_ha_laptop1_main01" --query="
   SELECT count(), sum(ResolutionWidth) 
   FROM keys_30m_k0 
   WHERE CounterID = 3258
   SETTINGS use_query_cache = 0, use_query_condition_cache = 0;
   " --time
   ```
   *Kết quả thực tế*: Thời gian chạy ~**26.9 ms**. Quét toàn bộ 30.000.000 dòng.

2. **Chạy truy vấn W1 trên bảng K1 (`ORDER BY (CounterID, EventDate)` — Cắt tỉa nhị phân)**:
   ```bash
   clickhouse-client --config-file="$CH_CONFIG" --database="mtr_ha_laptop1_main01" --query="
   SELECT count(), sum(ResolutionWidth) 
   FROM keys_30m_k1 
   WHERE CounterID = 3258
   SETTINGS use_query_cache = 0, use_query_condition_cache = 0;
   " --time
   ```
   *Kết quả thực tế*: Thời gian chạy chỉ ~**3.47 ms**! Tốc độ tăng vọt **7.76×**!

3. **Mở kế hoạch thực thi bằng `EXPLAIN indexes = 1` để chứng minh cơ chế cắt tỉa**:
   ```bash
   clickhouse-client --config-file="$CH_CONFIG" --database="mtr_ha_laptop1_main01" --query="
   EXPLAIN indexes = 1 
   SELECT count(), sum(ResolutionWidth) 
   FROM keys_30m_k1 
   WHERE CounterID = 3258;
   "
   ```
   *Kết quả hiển thị trên màn hình*:
   ```
   Filter
     ReadFromMergeTree (keys_30m_k1)
     Indexes:
       MinMax
         Keys: CounterID
         Condition: (CounterID in [3258, 3258])
         Parts: 1/1
         Granules: 6/3663
   ```
   *Lời bình luận xuất sắc*: ClickHouse sử dụng tìm kiếm nhị phân trên `primary.idx` trong RAM, chỉ chọn đúng **6 marks** trên tổng số 3.663 marks, loại bỏ hoàn toàn **99,84%** lượng dữ liệu không liên quan mà không cần tốn một I/O đọc đĩa nào cho 3.657 marks còn lại!

4. **Trình diễn sự suy giảm khi đảo khóa (K2: `ORDER BY (EventDate, CounterID)`)**:
   ```bash
   clickhouse-client --config-file="$CH_CONFIG" --database="mtr_ha_laptop1_main01" --query="
   EXPLAIN indexes = 1 
   SELECT count(), sum(ResolutionWidth) 
   FROM keys_30m_k2 
   WHERE CounterID = 3258;
   "
   ```
   *Kết quả*: Đọc **28 marks** (thay vì 6 marks) do `CounterID` đứng sau `EventDate`, buộc ClickHouse phải dùng thuật toán Generic Exclusion Search trên từng ngày, làm tăng thời gian lên 5.09 ms.

5. **Trình diễn truy vấn W4 (Lọc ngoài khóa: `RegionID = 229`)**:
   ```bash
   clickhouse-client --config-file="$CH_CONFIG" --database="mtr_ha_laptop1_main01" --query="
   EXPLAIN indexes = 1 
   SELECT count(), sum(ResolutionWidth) 
   FROM keys_30m_k1 
   WHERE RegionID = 229;
   "
   ```
   *Kết quả*: Đọc `3663/3663` granules (Pruning = 0.00%, thời gian ~44 ms). Minh chứng thực tế: Nếu điều kiện lọc không nằm trong Sorting Key, MergeTree buộc phải quét toàn bộ cột đó từ đĩa.

---

### MÀN 4: THỰC NGHIỆM E2 — ĐÁNH ĐỔI ĐỘ MỊN GRANULE, MARKS VÀ DUNG LƯỢNG RAM
**Mục tiêu**: Chứng minh tại sao giá trị mặc định $g = 8192$ là "điểm ngọt" kỹ thuật và chỉ ra đánh đổi không gian / thời gian.

1. **Truy vấn so sánh số lượng marks và dung lượng RAM giữa 3 bảng**:
   ```sql
   SELECT 
       table,
       marks,
       formatReadableSize(primary_key_bytes_in_memory) AS ram_index_size,
       formatReadableSize(marks_bytes) AS disk_marks_size
   FROM system.parts 
   WHERE database = 'mtr_tuan_wsl_xeon_main01' AND table LIKE 'granularity_30m_%' AND active = 1;
   ```
   *Bảng số liệu đối chứng hiển thị*:
   - `granularity_30m_g2048`: **14.649 marks**, chỉ mục RAM chiếm **85,8 KiB** (`87.894 B`), tệp marks trên đĩa chiếm **245,2 KiB** (`251.092 B`).
   - `granularity_30m_g8192`: **3.663 marks**, chỉ mục RAM chiếm **21,5 KiB** (`21.978 B`), tệp marks trên đĩa chiếm **100,6 KiB** (`103.008 B`).
   - `granularity_30m_g32768`: **916 marks**, chỉ mục RAM chỉ chiếm **5,4 KiB** (`5.496 B`), tệp marks trên đĩa chiếm **32,4 KiB** (`33.161 B`).

2. **Chạy truy vấn W1 trên g2048 vs g8192**:
   - Trên $g = 2048$: Số dòng đọc giảm từ **49.152 dòng** xuống **40.960 dòng** (`20 × 2.048`, cắt tỉa chính xác hơn).
   - Tuy nhiên thời gian truy vấn hầu như tương đương (hoặc thậm chí chậm hơn vài phần trăm) do chi phí giải nén overhead và kích thước mảng marks lớn hơn.
   - *Kết luận*: Granule quá nhỏ gây lãng phí bộ nhớ và I/O quản lý marks mà không mang lại lợi ích tương xứng cho các truy vấn phân tích quy mô lớn.

---

### MÀN 5: THỰC NGHIỆM E3 — CƠ CHẾ GOM LÔ (BATCHING) VÀ HỢP NHẤT NỀN (BACKGROUND MERGES)
**Mục tiêu**: Trực quan hóa tiến trình sinh part từ các lệnh `INSERT` liên tiếp và hoạt động bất đồng bộ của luồng hợp nhất nền (*background merge*) trong ClickHouse trên một bảng tách biệt theo từng phiên demo.

1. **Tạo bảng riêng cho phiên demo hiện tại và nạp 10 lô nhỏ (10.000 dòng/lệnh)**:
   ```bash
   # Tạo tên bảng duy nhất theo phiên để tránh đụng độ bảng cũ khi chạy lại demo
   export DEMO_MERGE_TABLE="demo_merge_$(date +%Y%m%d_%H%M%S)_$$"
   echo "Bảng demo của phiên hiện tại: default.${DEMO_MERGE_TABLE}"

   clickhouse-client --config-file="$CH_CONFIG" --query="
   CREATE TABLE default.${DEMO_MERGE_TABLE} (
       EventTime DateTime, EventDate Date, CounterID Int32, ResolutionWidth Int16
   ) ENGINE = MergeTree() ORDER BY (CounterID, EventDate);
   "

   # Nạp liên tục 10 lô nhỏ (mỗi lệnh INSERT sinh 1 sự kiện NewPart gồm 10.000 dòng)
   for i in {1..10}; do
       clickhouse-client --config-file="$CH_CONFIG" --query="
       INSERT INTO default.${DEMO_MERGE_TABLE}
       SELECT EventTime, EventDate, CounterID, ResolutionWidth
       FROM mtr_ha_laptop1_main01.keys_30m_k1
       LIMIT 10000;
       "
   done
   ```

2. **Xem trạng thái part hiện có trong `system.parts`**:
   ```bash
   clickhouse-client --config-file="$CH_CONFIG" --query="
   SELECT name, level, active, rows
   FROM system.parts
   WHERE database = 'default' AND table = '${DEMO_MERGE_TABLE}'
   ORDER BY active DESC, name;
   "
   ```
   *Hiện tượng quan sát thực tế*:
   - Tổng số dòng ở các part đang hoạt động (`active = 1`) luôn bằng **100.000 dòng** (từ 10 lệnh `INSERT`), nhưng số lượng part `active = 1` **không cố định ở con số 10**.
   - Nếu luồng background merge chưa kịp gộp trong lúc vòng lặp chạy, màn hình có thể hiển thị tối đa 10 part mức gốc (`level = 0`, ví dụ `all_1_1_0` ... `all_10_10_0`).
   - Trên thực tế, ClickHouse thường đã kích hoạt merge nền ngay khi các lô đang được nạp, nên số part `active = 1` có thể nhỏ hơn 10 (xuất hiện các part đã gộp có `level >= 1`, kèm các part nguồn cũ ở trạng thái `active = 0` chờ dọn dẹp). Đây cũng chính là hiện tượng ghi nhận trong Bảng 3.9 của báo cáo (số part sau ACK thấp hơn nhiều so với số lệnh `INSERT`).

3. **Xả bộ đệm log và theo dõi đầy đủ `NewPart` / `MergeParts` trong `system.part_log`**:
   ```bash
   # Đẩy bộ đệm log xuống bảng hệ thống trước khi truy vấn
   clickhouse-client --config-file="$CH_CONFIG" --query="SYSTEM FLUSH LOGS;"

   # Kiểm tra 10 sự kiện tạo part gốc (NewPart) và các lượt gộp nền đã xảy ra (MergeParts)
   clickhouse-client --config-file="$CH_CONFIG" --query="
   SELECT
       event_type,
       merge_reason,
       duration_ms,
       merged_from,
       part_name,
       rows,
       read_rows
   FROM system.part_log
   WHERE database = 'default'
     AND table = '${DEMO_MERGE_TABLE}'
     AND event_type IN ('NewPart', 'MergeParts')
   ORDER BY event_time_microseconds ASC;
   "
   ```
   *Giải thích cho hội đồng*:
   - Các bản ghi `NewPart` chứng minh cả **10 lệnh `INSERT`** đều đã tạo ra 10 part bất biến ban đầu (mỗi part 10.000 dòng).
   - Các bản ghi `MergeParts` cho thấy bộ chọn merge nền (*background merge selector*) tự động gom các nhóm part liền kề theo lịch trình bất đồng bộ (tên part kết quả và số lượt merge phụ thuộc vào nhịp nạp và tải máy tại thời điểm demo — không giả định luôn gộp đúng một lần thành `all_1_10_1`). Nếu vừa nạp xong mà chưa thấy `MergeParts`, chờ vài giây rồi chạy lại `SYSTEM FLUSH LOGS` và câu truy vấn trên.
   - Sau mỗi lượt merge, các part nguồn cũ được đánh dấu không hoạt động (`active = 0`) để không chặn các truy vấn đọc đang chạy và được tiến trình nền dọn dẹp sau khoảng thời gian `old_parts_lifetime` (mặc định 8 phút).

4. **Dọn dẹp bảng tạm của riêng phiên demo sau khi kết thúc Màn 5**:
   ```bash
   clickhouse-client --config-file="$CH_CONFIG" --query="DROP TABLE IF EXISTS default.${DEMO_MERGE_TABLE};"
   ```

---

### MÀN 6: ĐỐI CHỨNG ĐA HỆ QUẢN TRỊ (CLICKHOUSE VS DUCKDB VS POSTGRESQL)
**Mục tiêu**: Chứng minh vị thế vượt trội của kiến trúc Columnar MergeTree so với RDBMS truyền thống và so sánh với công cụ OLAP nhúng hiện đại.

1. **Chạy script đối chứng trực tiếp ClickHouse vs DuckDB 2.0.1**:
   ```bash
   python3 scripts/exp_duckdb_vs_clickhouse.py
   ```
   *Kết quả hiển thị trên terminal*:
   - Tốc độ quét vector hóa trong RAM trên 30 triệu dòng Parquet.
   - Giá trị kiểm định thống kê Mann-Whitney U test và p-value cho từng câu truy vấn $W0..W4$.

2. **Trình bày bảng đối chứng PostgreSQL 18.6 (Heap + B-tree / BRIN, máy `wsl_xeon` & `laptop_i5`)**:
   - *Chiếu Bảng 4.3 và Bảng 4.6 trong báo cáo*:
     - Với câu truy vấn quét phân tích rộng $W0$: ClickHouse `CH1` hoàn thành trong **43,85 ms**; PostgreSQL `PG2` mất **1.578,53 ms** (`PG0 = 1.553,24 ms`) $\to$ ClickHouse nhanh hơn **36,0×**!
     - Với truy vấn lọc $W1$: ClickHouse `CH1` mất **4,90 ms**; PostgreSQL `PG2` mất **8,77 ms** $\to$ ClickHouse nhanh hơn **1,79×** (riêng tra cứu điểm siêu hẹp $W3$ `4.012` dòng, `PG2` B-tree đạt **1,16 ms** nhanh hơn `CH1` `5,56 ms` **4,79×**).
     - Dung lượng lưu trữ (`laptop_i5`): ClickHouse `CH1` nén LZ4 chỉ tốn **498,20 MiB**, trong khi PostgreSQL `PG2` tốn tới **2.616,27 MiB** (bảng Heap `2.417,38 MiB` + chỉ mục B-tree `198,88 MiB`) $\to$ ClickHouse gọn hơn **5,25×** (tiết kiệm **80,96%**)!

---

### MÀN 7: PO CHƯƠNG 5 — HỆ THỐNG CLICKSTREAM THỜI GIAN THỰC 10.000 SỰ KIỆN/GIÂY
**Mục tiêu**: Trình diễn giải pháp ứng dụng thực tế giải quyết bài toán Clickstream quy mô lớn với kiến trúc Zero-ETL 3 tầng.

1. **Khởi tạo kiến trúc 3 tầng: Kafka Table $\to$ Materialized View $\to$ AggregatingMergeTree**:
   ```sql
   -- 1. Bảng đích lưu trạng thái tiền tổng hợp
   CREATE TABLE default.clickstream_1m_state (
       minute             DateTime CODEC(DoubleDelta, ZSTD(1)),
       page_id            UInt32   CODEC(T64, ZSTD(1)),
       total_views        SimpleAggregateFunction(sum, UInt64),
       total_add_to_carts SimpleAggregateFunction(sum, UInt64),
       total_checkouts    SimpleAggregateFunction(sum, Int64),
       total_revenue      SimpleAggregateFunction(sum, Decimal(38, 2)),
       unique_users       AggregateFunction(uniqHLL12, UInt64)
   ) ENGINE = AggregatingMergeTree()
   PARTITION BY toYYYYMM(minute)
   ORDER BY (page_id, minute)
   SETTINGS index_granularity = 256;
   ```

2. **Mô phỏng phát luồng 10.000 sự kiện/giây qua script**:
   ```bash
   python3 scripts/exp_ch5_compact_wide_and_final.py
   ```

3. **Chạy truy vấn Dashboard theo thời gian thực (Real-time Dashboard Query)**:
   ```sql
   SELECT 
       minute,
       sum(total_views)             AS views,
       sum(total_add_to_carts)      AS carts,
       sum(total_checkouts)         AS net_checkouts,
       sum(total_revenue)           AS net_revenue,
       uniqHLL12Merge(unique_users) AS active_users
   FROM default.clickstream_1m_state
   WHERE page_id = 42 AND minute >= now() - INTERVAL 1 HOUR
   GROUP BY minute
   ORDER BY minute ASC;
   ```
   *Kết quả đo đạc thực tế*: Truy vấn trả về kết quả chính xác với độ trễ **`p50 = 12,13 ms`, `p95 = 19,95 ms` (`< 50 ms`)** ngay cả khi hệ thống chịu tải 16 luồng đọc song song (tắt cache)!

4. **Kiểm chứng cơ chế Giao dịch Bù trừ (Refund Correction)**:
   - Chỉ ra dòng lệnh: `sumIf(toInt64(1), event_type = 'checkout') + sumIf(toInt64(-1), event_type = 'refund') AS total_checkouts`.
   - *Lời giải thích đầy ấn tượng*: ClickHouse không bao giờ cập nhật bản ghi cũ tại chỗ (in-place update). Khi phát sinh giao dịch hoàn tiền (`refund`), hệ thống đẩy một bản ghi vi mô với hệ số âm ($-1$) vào luồng. Hàm `SimpleAggregateFunction(sum, ...)` sẽ tự động bù trừ đại số khi hợp nhất nền hoặc khi thực thi truy vấn. Giải pháp này giúp loại bỏ 100% nhu cầu chạy các câu lệnh `MUTATION / UPDATE` phá hủy hiệu năng!

---

## 4. KẾT THÚC BUỔI DEMO VÀ PHẦN HỎI ĐÁP (Q&A)

### Bảng câu hỏi thường gặp và gợi ý trả lời xuất sắc

| Câu hỏi của Giảng viên / Hội đồng | Điểm mấu chốt cần trả lời |
|:---|:---|
| **Tại sao ClickHouse không dùng chỉ mục B-tree như PostgreSQL?** | B-tree trỏ tới từng dòng vật lý (Tuple ID). Trong bảng 30 triệu dòng, B-tree chiếm hàng trăm megabyte RAM, phát sinh đọc ngẫu nhiên (Random I/O) khi quét hàng nghìn dòng. ClickHouse hy sinh tra cứu đơn lẻ (point-lookup) để dùng chỉ mục thưa trỏ theo cụm 8.192 dòng, cho phép nạp toàn bộ chỉ mục vào RAM (21 KiB) và biến mọi thao tác đọc đĩa thành đọc tuần tự tốc độ cao. |
| **Nếu truy vấn trên cột không nằm ở đầu `ORDER BY` thì sao?** | MergeTree sẽ dùng thuật toán Generic Exclusion Search (nếu cột nằm ở vị trí sau trong khóa) hoặc fallback về quét tuần tự toàn bộ cột đó từ đĩa. Để khắc phục, ta có thể bổ sung **Skipping Index** (minmax, bloom_filter) hoặc khai báo **Projections** (tự động tạo bản sao con sắp xếp lại theo cột đó). |
| **Tại sao nạp nhiều lô nhỏ lại gây lỗi `Too many parts`?** | Mỗi lệnh `INSERT` tạo ra ít nhất một Data Part bất biến trên đĩa. Nếu nạp quá nhanh với cỡ lô nhỏ (ví dụ 10 dòng/lệnh), tốc độ sinh part sẽ vượt quá năng lực xử lý của tiến trình Background Merge. Khi số part vượt quá ngưỡng 300, ClickHouse sẽ từ chối ghi (`Too many parts`) để tự bảo vệ tài nguyên. Giải pháp chuẩn là gom lô tại tầng producer (Kafka buffer) ít nhất 1.000–100.000 dòng hoặc giãn cách tối thiểu 500 ms. |
| **Cơ chế HyperLogLog (uniqHLL12) có nhược điểm gì?** | HyperLogLog là cấu trúc monoidal sketch ước lượng số lượng phần tử phân biệt (Cardinality) với sai số lý thuyết $\approx 1,04 / \sqrt{2^{12}} \approx 1,62\%$. Bù lại, nó cho phép gộp các trạng thái trung gian (`uniqHLL12Merge`) từ nhiều node hoặc nhiều phân đoạn cực nhanh mà không cần lưu trữ danh sách UserID thô. |

---

## 5. LIÊN HỆ CÁC TÀI LIỆU KHÁC

- [Tài liệu Bổ sung Mã nguồn](TAI_LIEU_BO_SUNG_MA_NGUON.md)
- [Tài liệu Bổ sung Dữ liệu](TAI_LIEU_BO_SUNG_DU_LIEU.md)
- [Tài liệu Bổ sung Kết quả Thực nghiệm](TAI_LIEU_BO_SUNG_KET_QUA_THUC_NGHIEM.md)
- [Biên bản Nghiệm thu Kỹ thuật & Kiểm định Chất lượng](VALIDATION.md)
- [Quy chuẩn Giao thức Thực nghiệm Chuẩn hóa](PROTOCOL_VI.md)
- [Hướng dẫn Khởi động và Tái lập Toàn bộ Nghiên cứu](START_HERE_VI.md)
