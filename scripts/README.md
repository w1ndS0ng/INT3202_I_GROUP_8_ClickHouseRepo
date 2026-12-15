# Kịch bản Điều phối & Thực nghiệm (`scripts/`)

Chạy [exp_uet_supplement.py](exp_uet_supplement.py) để đo bảng và tải đọc, hoặc [exp_uet_cdc.py](exp_uet_cdc.py) để kiểm tra luồng giao dịch. Xem [môi trường và lệnh chạy](../docs/THUC_NGHIEM_BO_SUNG.md).

Hai script DuckDB và MergeTree dùng bảng 10M hoặc 30M của E1 trên máy `laptop1`. Biến `E1_RUN` mặc định là `main01` và phải khớp phiên E1 đã đo. Ba script đo mở rộng lưu kết quả mới vào các thư mục riêng trong `results/addons/`. Script tạo database tạm sẽ chỉ dọn database do chính lần chạy đó tạo.

Thư mục này chứa điểm vào CLI chính, các kịch bản thực nghiệm mở rộng (Chương 3–5) và bộ công cụ kiểm tra/đối chiếu kết quả.

| Script | Vai trò chính |
|---|---|
| [`study.py`](study.py) | Điểm vào CLI trung tâm gọi `mtstudy.cli` (`status`, `dataset`, `init`, `build`, `queries`, `ingest`, `summarize`, `fit`, `forecast`, `compare`, `plot`, `export-latex`). |
| [`compare_databases.py`](compare_databases.py) | Bộ chạy đối chứng trực diện ClickHouse vs PostgreSQL 18.6 (`CH0–CH1`, `PG0–PG2`). |
| [`exp_duckdb_vs_clickhouse.py`](exp_duckdb_vs_clickhouse.py) | Thực nghiệm đối chứng 30M dòng ClickHouse MergeTree vs DuckDB 2.0.1 (Mục 4.4, Bảng 4.8; hồ sơ tại `chapter-4/4.6/`). |
| [`exp_mergetree_features.py`](exp_mergetree_features.py) | Kiểm chứng Skipping Index (`minmax`, `bloom_filter`), `PROJECTION` và `External Memory Spill` (Mục 3.6.2–3.6.3, Bảng 3.12–3.13; hồ sơ tại `chapter-3/3.6.6/`). |
| [`exp_ch5_compact_wide_and_final.py`](exp_ch5_compact_wide_and_final.py) | Benchmark trực tiếp `Compact -> Wide` song song 16 luồng đọc và chi phí `ReplacingMergeTree FINAL` (Mục 5.3 & Phụ lục B.2, Bảng B.2). |
| [`exp_ch5_poc_clickstream.py`](exp_ch5_poc_clickstream.py) | Bộ kiểm chứng ngoại tuyến và tóm tắt log PoC Clickstream 36M (`artifacts/addons/laptop1/ch5_poc_clickstream.json`; Bảng 5.1–5.3, B.1). |
| [`plot_figures_ch3_ch5.py`](plot_figures_ch3_ch5.py) | Vẽ hình báo cáo Hình 3.3 và Hình 5.2 từ dữ liệu thực đo. |
| [`run_member.sh`](run_member.sh), [`smoke_test.py`](smoke_test.py) | Script chạy chuẩn hóa theo thành viên (mỗi lệnh `tai` chạy 1 đợt E3 = 9 lượt) và smoke test nhanh đường ống thực nghiệm. |
| [`aggregate_e3_runs.py`](aggregate_e3_runs.py) | Tổng hợp nhiều đợt E3 độc lập (3 đợt × 9 lượt = 27 lượt) thành trung bình, SD giữa các đợt, trung vị và IQR theo Bảng 3.9. |
| `audit_*.py`, `capture_explain.py`, `check_sample.py`, `compare_e3_estimate.py`, `e3_check_results.py`, `prefetch_e3.py` | Các công cụ phụ trợ kiểm toán nguồn, lấy mẫu, thu `EXPLAIN` và hậu kiểm từng đợt E3 / Chương 4. |
