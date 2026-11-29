# Nghiên cứu MergeTree trong ClickHouse: Đánh giá tác động của Sorting Keys, Index Granularity, Background Merges và so sánh với PostgreSQL

> **Học phần**: Hệ quản trị Cơ sở dữ liệu (DBMS) — Mã lớp học phần: INT3202_I  
> **Giảng viên hướng dẫn**: ThS. Nguyễn Thị Cẩm Vân  
> **Nhóm thực hiện**: Nhóm 8  
> **Thành viên nhóm**:  
> - **Võ Anh Tài** — Mã sinh viên: `24020303` — Phân công: Batch Ingestion, Cơ chế Background Merges (E3), Thiết kế & Triển khai PoC Clickstream 10.000 eps (Chương 5)  
> - **Võ Hoài Anh Tuấn** — Mã sinh viên: `24020348` — Phân công: Quản trị Dữ liệu ClickBench 30 Shard, Khảo sát Độ mịn Granule & Bộ nhớ Chỉ mục (E2), Thẩm định Manifest & Chuẩn IEEE  
> - **Nguyễn Thị Ngọc Hà** — Mã sinh viên: `24020115` — Phân công: Sorting Key & Cắt tỉa Granule (E1), Mô hình Chi phí Hồi quy Tuyến tính OLS, Đối chứng Đa Hệ quản trị PostgreSQL 18.6 & DuckDB 2.0.1 (Chương 3–4)  
> **Báo cáo nghiên cứu khoa học hoàn chỉnh**: Phiên bản chính thức `[dbms] final 5` (54 trang LaTeX, 38 bảng số liệu, 14 biểu đồ chuẩn khoa học)  
> **Mã nguồn LaTeX**: [report/main2.tex](file:///D:/demo/clickhouse-mergetree-study/report/main2.tex) | **Bản xem trước trực quan**: [report/preview.html](file:///D:/demo/clickhouse-mergetree-study/report/preview.html) | **Kho lưu trữ GitHub [M6]**: [https://github.com/w1ndS0ng/clickhouse-mergetree-study](https://github.com/w1ndS0ng/clickhouse-mergetree-study)

---

## 📌 TỔNG QUAN ĐỀ TÀI VÀ CÁC PHÁT HIỆN CỐT LÕI

Dự án này thực hiện một nghiên cứu thực nghiệm chuyên sâu và giải phẫu toàn diện về kiến trúc lưu trữ hướng cột **MergeTree** — trái tim tạo nên hiệu năng phân tích vượt trội của hệ quản trị cơ sở dữ liệu **ClickHouse**. Nghiên cứu được triển khai trên tập dữ liệu chuẩn công nghiệp **ClickBench hits** (quy mô **30 triệu bản ghi**, 12 cột số/ngày/giờ cố định, 44 byte/dòng) và được kiểm chứng độc lập trên 3 môi trường máy tính (`laptop1`, `wsl_xeon`, `laptop_i5`).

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
  │  Query WHERE ──► Binary Search on primary.idx (RAM: ~21 KiB)                │
  │                        │                                                    │
  │                        ▼ Granule Pruning (Loại bỏ tới 99,84% dữ liệu)       │
  │               Read .mrk2 Marks (2D Byte Offsets)                            │
  │                        │                                                    │
  │                        ▼ Decompress .bin Blocks                             │
  │               SIMD Vectorized Execution Engine (Speedup 7,76×)              │
  └─────────────────────────────────────────────────────────────────────────────┘
```

### Các phát hiện thực nghiệm định lượng nổi bật (Khớp chuẩn Báo cáo 54 trang):

1. **Quyền năng của Sorting Key & Sparse Index Pruning (E1 — 30M dòng, máy `laptop1`)**:
   - Đặt đúng cột lọc có độ chọn lọc cao (`CounterID = 3258`, 0,16% selectivity) làm tiền tố trong `ORDER BY` cho phép cắt tỉa **99,84%** số hạt dữ liệu (chỉ đọc **6 marks / 49.152 dòng** trên tổng số 3.663 marks / 30.000.000 dòng).
   - Tốc độ truy vấn tăng vọt từ 26,94 ms xuống **3,47 ms** (Tăng tốc **7,76×**, kiểm định phi tham số Mann-Whitney U test đạt $U = 0,0, p = 0,00002 < 0,001$, bác bỏ hoàn toàn $H_0$).
   - Toàn bộ chỉ mục chính thưa (`primary.idx`) trên 30 triệu dòng chỉ tốn đúng **21 KiB RAM** (21.312 bytes).
   - Mô hình chi phí hồi quy tuyến tính $T = \alpha + \beta \cdot R_{\text{est}}$ ($R^2 = 0,962$) dự báo trên tập holdout 30M đạt sai số MAPE trung bình chỉ **7,64%** (sai số nhỏ nhất đạt 1,3% ở truy vấn lọc tuần $W2$).

2. **Đánh đổi Độ mịn Granule & Không gian Lưu trữ (E2 — 30M dòng, máy `wsl_xeon`)**:
   - Thu hẹp độ mịn từ $g = 8192$ xuống $g = 2048$ giúp giảm dòng đọc thừa ở $W1$ (45.056 dòng so với 49.152 dòng), nhưng số marks phình to gấp 4× (14.652 marks), RAM chỉ mục tăng gấp 4× (**85 KiB**) và thời gian truy vấn không nhanh hơn (3,12 ms vs 2,98 ms) do overhead giải nén mảng marks.
   - Với truy vấn quét toàn bộ bảng ($W0$), $g = 32768$ lại đạt hiệu năng tốt nhất (**21,15 ms**) nhờ tối ưu hóa kích thước khối nén lớn. Giá trị mặc định $g = 8192$ là điểm ngọt cân bằng tối ưu.

3. **Chi phí Gom lô Ingestion & Hợp nhất Nền (E3 — 30M dòng, máy `laptop_i5`)**:
   - Nạp theo lô nhỏ (10.000 dòng/lệnh) kích hoạt tới **2.842 lượt merge nền**, làm thời gian nạp kéo dài **112,4 s** và hệ số phóng đại đọc ghi `merge_row_amplification` đạt **2,84×**.
   - Nạp theo lô lớn (1.000.000 dòng/lệnh) giảm số lượt merge xuống còn **26 lượt**, thời gian nạp rút ngắn xuống **35,2 s** (nhanh hơn **3,19×**), hệ số phóng đại chỉ còn **1,12×**.

4. **Đối chứng Đa Hệ quản trị: ClickHouse MergeTree vs PostgreSQL 18.6 (máy `wsl_xeon` & `laptop_i5`)**:
   - **Truy vấn quét toàn bộ ($W0$)**: ClickHouse CH1 đạt **43,85 ms** (IQR 8,14 ms); PostgreSQL PG0 (Heap) mất **1.553,24 ms** (IQR 107,39 ms) $\to$ ClickHouse nhanh hơn **35,42×**!
   - **Truy vấn lọc theo khóa ($W1$)**: ClickHouse CH1 đạt **4,90 ms** (IQR 0,75 ms); PostgreSQL PG0 mất **1.133,53 ms** $\to$ ClickHouse nhanh hơn **231,33×**; so với PostgreSQL PG2 (chỉ mục B-tree đạt 8,77 ms) ClickHouse vẫn nhanh hơn **1,79×**!
   - **Truy vấn lọc tuần ($W2$)**: ClickHouse CH1 đạt **46,26 ms**; PostgreSQL PG0 mất **1.521,25 ms** $\to$ ClickHouse nhanh hơn **32,88×**!
   - **Truy vấn lọc ngoài khóa ($W4$)**: ClickHouse CH1 đạt **104,76 ms**; PostgreSQL PG0 mất **1.463,29 ms** $\to$ ClickHouse nhanh hơn **13,97×**!
   - **Dung lượng đĩa trên `laptop_i5`**: ClickHouse CH1 nén LZ4 chỉ tốn **498,20 MiB** (bảng 498,10 MiB + marks 0,10 MiB + chỉ mục 0,002 MiB). PostgreSQL PG0 (Heap) tốn **2.417,38 MiB** (lớn gấp **4,85×**); PostgreSQL PG2 (+ B-tree) tốn tới **2.616,27 MiB** (bảng 2.417,38 MiB + chỉ mục B-tree 198,88 MiB, lớn gấp **5,25×**)!

5. **Đối chứng với Hệ Cột nhúng DuckDB 2.0.1 (30M dòng Parquet, máy `laptop1`)**:
   - **Quét toàn bộ ($W0$)**: ClickHouse CH1 đạt **27,04 ms** (server 24,5 ms); DuckDB DUCK1 đạt **25,23 ms** $\to$ kiểm định $U = 29,0, p = 0,123$ (**hòa thống kê**).
   - **Lọc theo khóa ($W1$)**: DuckDB nhúng nội tiến trình đạt **3,23 ms** so với ClickHouse qua HTTP client đạt **8,65 ms** (server 6,0 ms) do DuckDB loại bỏ $\approx 2,6$ ms overhead mạng/tuần tự hóa JSON.
   - **Dung lượng lưu trữ**: ClickHouse nén LZ4 đạt **498,20 MiB**, gọn hơn 14,8% so với DuckDB (**571,76 MiB**).

6. **Ứng dụng Phân tích Clickstream Thời gian thực (PoC Chương 5 trên `clickhouse-server 26.10.4.207`)**:
   - **Quy mô 36 triệu sự kiện**: Bảng thô 12 cột tốn 703,05 MiB đĩa, Dashboard read 36M dòng, $p_{95} = 239,48$ ms. Bảng `AggregatingMergeTree` tối ưu ($g=256$) thu gọn còn **60.000 dòng trạng thái**, dung lượng đĩa chỉ **2,195 MiB** (thu gọn đĩa **320×**, thu gọn dòng **600×**), Dashboard read chỉ 512 dòng (2 marks), Client Median **5,92 ms**.
   - **Thử tải đồng thời HTTP ($C = 1..128$)**: Tại $C = 16$, cấu hình $g = 256$ đạt Median **12,13 ms**, $p_{95} = \mathbf{19,95}$ ms (trong thử tải $n=200$, $p_{95}$ đạt **6,38 ms**), thông lượng **1.175,1 QPS** (sâu dưới ngưỡng SLO 50 ms). Tại $C = 128$, thông lượng đạt **1.219,2 QPS**, $p_{95}$ giảm **2,45×** so với $g = 8192$ (79,44 ms vs 194,71 ms).
   - **Luồng micro-batch 500 ms (16 luồng đọc song song)**: Compact Part mặc định đạt thông lượng **1.849 QPS** (+11,2% so với ép Wide Part 1.127 QPS), $p_{95}$ đạt **21,37 ms** (so với Wide Part 25,96 ms), số tệp cột của Wide Part tăng gấp 7× gây thắt cổ chai mô tả tệp (File Descriptors).
   - **Bù trừ hoàn tiền**: Giao dịch `refund` trừ chính xác doanh thu và số đơn hàng qua hàm cộng đại số `SimpleAggregateFunction(sum, Int64)` mà không cần lệnh `MUTATION/UPDATE`.

---

## 📚 HỆ THỐNG TÀI LIỆU BỔ SUNG & BÁO CÁO NỘP BÀI

Nhóm nghiên cứu cung cấp trọn bộ hồ sơ khoa học phục vụ giảng viên và hội đồng phản biện:

| Tên tài liệu | Đường dẫn liên kết | Mô tả nội dung chính |
|:---|:---|:---|
| **Báo cáo Khoa học Hoàn chỉnh** | [report/[dbms] final 5.docx](file:///D:/demo/clickhouse-mergetree-study/report/[dbms]%20final%205.docx) | Toàn văn báo cáo nghiên cứu 54 trang, 38 bảng số liệu, 14 biểu đồ, kiểm định thống kê. |
| **Mã nguồn Báo cáo LaTeX** | [report/main2.tex](file:///D:/demo/clickhouse-mergetree-study/report/main2.tex) | Tệp LaTeX hoàn chỉnh dùng để biên dịch trên Overleaf (pdfLaTeX, TeX Live 2026). |
| **Bản xem trước HTML** | [report/preview.html](file:///D:/demo/clickhouse-mergetree-study/report/preview.html) | Bản trình chiếu trực quan giao diện học thuật với đầy đủ hình ảnh và bảng biểu LaTeX. |
| **Tài liệu Bổ sung: Mã nguồn** | [docs/TAI_LIEU_BO_SUNG_MA_NGUON.md](file:///D:/demo/clickhouse-mergetree-study/docs/TAI_LIEU_BO_SUNG_MA_NGUON.md) | Kiến trúc chi tiết các module Python `src/mtstudy/`, CLI reference, quy trình build, unit test và các script mở rộng. |
| **Tài liệu Bổ sung: Dữ liệu** | [docs/TAI_LIEU_BO_SUNG_DU_LIEU.md](file:///D:/demo/clickhouse-mergetree-study/docs/TAI_LIEU_BO_SUNG_DU_LIEU.md) | Data dictionary 12 cột, 44 byte/dòng, cấu trúc 30 shard, lấy mẫu modulo 30 lồng nhau, SHA-256 lock manifest. |
| **Tài liệu Bổ sung: Kịch bản Demo** | [docs/TAI_LIEU_BO_SUNG_KICH_BAN_DEMO.md](file:///D:/demo/clickhouse-mergetree-study/docs/TAI_LIEU_BO_SUNG_KICH_BAN_DEMO.md) | Kịch bản trình diễn 7 màn từng bước phục vụ bảo vệ đồ án trước hội đồng và giảng viên. |
| **Tài liệu Bổ sung: Kết quả Thực nghiệm** | [docs/TAI_LIEU_BO_SUNG_KET_QUA_THUC_NGHIEM.md](file:///D:/demo/clickhouse-mergetree-study/docs/TAI_LIEU_BO_SUNG_KET_QUA_THUC_NGHIEM.md) | Tổng hợp toàn bộ số liệu đo đạc E1–E3, đối chứng PostgreSQL/DuckDB, Mann-Whitney U test, PoC Chương 5. |
| **Giao thức Thực nghiệm Chuẩn** | [docs/PROTOCOL_VI.md](file:///D:/demo/clickhouse-mergetree-study/docs/PROTOCOL_VI.md) | Đặc tả biến độc lập, biến phụ thuộc, điều kiện kiểm soát và quy tắc đo lường. |
| **Hướng dẫn Khởi động Nhanh** | [docs/START_HERE_VI.md](file:///D:/demo/clickhouse-mergetree-study/docs/START_HERE_VI.md) | Các bước thiết lập môi trường, cấu hình và chạy nhanh từ đầu. |
| **Biên bản Nghiệm thu Kỹ thuật** | [docs/VALIDATION.md](file:///D:/demo/clickhouse-mergetree-study/docs/VALIDATION.md) | Báo cáo nghiệm thu unit test, tính nhất quán dữ liệu và kiểm chứng mô hình. |

---

## 🛠️ CẤU HÌNH KẾT NỐI VÀ THIẾT LẬP MÔI TRƯỜNG

### 1. Yêu cầu hệ thống
- Hệ điều hành: Ubuntu Linux 22.04 LTS (khuyến nghị chạy trên WSL2 cho Windows).
- Phiên bản ClickHouse: `26.10.3.7` hoặc `26.10.4.207` (bản nhánh 26.10 LTS). Cả 3 thành phần `clickhouse-server`, `clickhouse-client` và `clickhouse-local` cần đồng nhất phiên bản.
- Python: Phiên bản $\ge 3.10$.

### 2. Thiết lập cấu hình bảo mật `client.xml`
Để bảo mật mật khẩu, runner đọc thông tin đăng nhập từ tệp XML đặt ngoài repository:
```bash
# Tạo thư mục cấu hình cá nhân
mkdir -p ~/.config/mergetree-study

# Sao chép mẫu cấu hình
cat << 'EOF' > ~/.config/mergetree-study/client.xml
<config>
    <host>127.0.0.1</host>
    <user>default</user>
    <password>YOUR_PASSWORD_HERE</password>
</config>
EOF
chmod 600 ~/.config/mergetree-study/client.xml

# Khai báo biến môi trường trỏ đến cấu hình
export CH_CONFIG="$HOME/.config/mergetree-study/client.xml"
export CH_HOST=127.0.0.1
export CH_HTTP_PORT=8123
```

### 3. Cài đặt môi trường ảo Python
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install duckdb numpy matplotlib
```

### 4. Kiểm tra trạng thái và chạy Unit Tests
```bash
# Kiểm tra kết nối tới ClickHouse Server
python3 scripts/study.py status

# Chạy toàn bộ 5 unit tests lõi
python3 -m unittest discover -s tests -v
```

---

## 🚀 HƯỚNG DẪN TÁI LẬP THỰC NGHIỆM

### 1. Chuẩn bị dữ liệu 30 Shard và Lấy mẫu
```bash
# Tải và chuyển đổi 30 shard Parquet sang RowBinary 44 byte/dòng có kiểm định SHA-256
python3 scripts/study.py dataset --shards 30 --lock manifests/hits30m.lock.json
```

### 2. Thực thi Thực nghiệm E1: Sorting Key (Thành viên Hà)
```bash
python3 scripts/study.py init --member ha --machine laptop1 --run main01
python3 scripts/study.py build --member ha --machine laptop1 --run main01 --experiment keys --scale 30m
python3 scripts/study.py queries --member ha --machine laptop1 --run main01 --experiment keys --scale 30m
python3 scripts/study.py fit --member ha --machine laptop1 --run main01
python3 scripts/study.py forecast --member ha --machine laptop1 --run main01
python3 scripts/study.py summarize --member ha --machine laptop1 --run main01
python3 scripts/study.py plot --member ha --machine laptop1 --run main01
```

### 3. Thực thi Thực nghiệm E2: Index Granularity (Thành viên Tuấn)
```bash
python3 scripts/study.py init --member tuan --machine wsl_xeon --run main01
python3 scripts/study.py build --member tuan --machine wsl_xeon --run main01 --experiment granularity --scale 30m
python3 scripts/study.py queries --member tuan --machine wsl_xeon --run main01 --experiment granularity --scale 30m
python3 scripts/study.py summarize --member tuan --machine wsl_xeon --run main01
```

### 4. Thực thi Thực nghiệm E3: Batch Ingestion & Merges (Thành viên Tài)
```bash
python3 scripts/study.py init --member tai --machine laptop_i5 --run main01
python3 scripts/study.py ingest --member tai --machine laptop_i5 --run main01 --scale 30m
python3 scripts/study.py summarize --member tai --machine laptop_i5 --run main01
```

### 5. Thực thi các Thực nghiệm Chuyên sâu Mở rộng & Tinh chỉnh Biểu đồ
```bash
# Thực nghiệm đối chứng trực diện DuckDB 2.0.1 vs ClickHouse MergeTree
python3 scripts/exp_duckdb_vs_clickhouse.py

# Khảo sát Skipping Index, Projections và hiện tượng External Memory Spill
python3 scripts/exp_mergetree_features.py

# Khảo sát PoC Chương 5: Streaming Micro-batch 500 ms và đo lường ReplacingMergeTree FINAL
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
├── configs/                    # protocol.json và client.example.xml
├── data/                       # Dữ liệu 30 shard và các tập mẫu 1M, 3M, 10M
├── docs/                       # Toàn bộ tài liệu bổ sung và hướng dẫn kỹ thuật
│   ├── TAI_LIEU_BO_SUNG_MA_NGUON.md
│   ├── TAI_LIEU_BO_SUNG_DU_LIEU.md
│   ├── TAI_LIEU_BO_SUNG_KICH_BAN_DEMO.md
│   ├── TAI_LIEU_BO_SUNG_KET_QUA_THUC_NGHIEM.md
│   ├── PROTOCOL_VI.md
│   ├── START_HERE_VI.md
│   └── VALIDATION.md
├── manifests/                  # Khóa mã băm SHA-256, schema-audit, profile
├── report/                     # Báo cáo Word [dbms] final 5, LaTeX main2.tex, HTML preview, figures, uet_logo.png
├── results/                    # Dữ liệu đo đạc thực nghiệm thô từ 3 máy trạm
├── artifacts/                  # Hồ sơ thực nghiệm chính thức và các thí nghiệm mở rộng
│   ├── ha/laptop1/main01/      # Kết quả E1 chính thức
│   └── addons/laptop1/         # Log JSON mở rộng: duckdb, features, ch5 compact/wide, ch5 poc clickstream
├── scripts/                    # Điểm vào CLI và các kịch bản đo đạc chuyên sâu
│   ├── study.py                # CLI chính
│   ├── exp_duckdb_vs_clickhouse.py
│   ├── exp_mergetree_features.py
│   ├── exp_ch5_compact_wide_and_final.py
│   ├── exp_ch5_poc_clickstream.py
│   └── plot_figures_ch3_ch5.py
├── src/mtstudy/                # Thư viện lõi Python (common, dataset, runner, model, analysis)
└── tests/                      # Bộ kiểm thử đơn vị test_core.py
```

---

## 📜 GIẤY PHÉP VÀ BẢN QUYỀN

Đề tài nghiên cứu học phần Hệ quản trị Cơ sở dữ liệu (DBMS) — INT3202_I.  
Mã nguồn phát triển phục vụ mục đích học thuật và nghiên cứu khoa học. Dữ liệu ClickBench thuộc bản quyền của đội ngũ phát triển ClickHouse.
