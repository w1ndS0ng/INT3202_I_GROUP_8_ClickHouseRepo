# Chương 4 — Đối chiếu ClickHouse với PostgreSQL và DuckDB

> **Ánh xạ với báo cáo PDF 58 trang ([`report/main.pdf`](../report/main.pdf)):** Các thư mục con giữ nguyên tên gói lưu trữ ban đầu. Trong bản PDF 58 trang: `4.3.1` và `4.3.2` tương ứng **Mục 4.3.1** (Bảng 4.3–4.5); `4.3.3` và `4.3.4` tương ứng **Mục 4.3.2** (Bảng 4.6–4.7); `4.4` và `4.5` là hồ sơ tổng hợp đánh đổi và kiểm toán cho **Mục 4.3.2–4.3.3**; còn **Mục 4.4** trong PDF 58 trang là *Đối chiếu với DuckDB trên dữ liệu đã nạp* (**Bảng 4.8**, hồ sơ tại [`4.6/`](4.6/)) cùng **Mục 4.4.1** (*Thời gian nạp từ cùng một tệp Parquet*, **Bảng 4.9**, hồ sơ tại [`artifacts/addons/uet_core_20261214.json`](../artifacts/addons/uet_core_20261214.json)).

| Thư mục | Mục / Bảng trong PDF 58 trang | Nội dung | Phụ trách | Scripts | Results |
|---|---|---|---|---|---|
| [`4.1`](4.1/) | Mục 4.1 | Phạm vi và cơ sở so sánh MergeTree với PostgreSQL (Heap, BRIN, B-tree) | Tài | [`scripts/`](4.1/scripts/) | [`results/`](4.1/results/) |
| [`4.2`](4.2/) | Mục 4.2 (Bảng 4.1–4.2) | Thiết kế đối chứng CH0/CH1 – PG0/PG1/PG2, cấu hình và chạy thử Pilot 1M | Tuấn (ver1 Xeon) & Tài (ver2 Core i5) | [`scripts/`](4.2/scripts/) | [`results/`](4.2/results/) |
| [`4.3.1`](4.3.1/) | Mục 4.3.1 (Bảng 4.3–4.4) | Kết quả so sánh — Độ trễ truy vấn theo workload W0–W4 | Tuấn | [`scripts/`](4.3.1/scripts/) | [`results/`](4.3.1/results/) |
| [`4.3.2`](4.3.2/) | Mục 4.3.1 (Bảng 4.5) | Granule pruning, heap blocks và bằng chứng kế hoạch thực thi EXPLAIN | Tuấn | [`scripts/`](4.3.2/scripts/) | [`results/`](4.3.2/results/) |
| [`4.3.3`](4.3.3/) | Mục 4.3.2 (Bảng 4.6) | Dung lượng dữ liệu và chỉ mục (ver1: Xeon; ver2: Core i5) | Tài (Bảng 4.6 i5 — ver2) & Tuấn (hồ sơ Xeon đối chiếu — ver1) | [`scripts/`](4.3.3/scripts/) | [`results/`](4.3.3/results/) |
| [`4.3.4`](4.3.4/) | Mục 4.3.2 (Bảng 4.7) | Chi phí nạp, tạo chỉ mục và sắp xếp vật lý / bảo trì (ver1: Xeon; ver2: Core i5) | Tài (Bảng 4.7 i5 — ver2) & Tuấn (hồ sơ Xeon đối chiếu — ver1) | [`scripts/`](4.3.4/scripts/) | [`results/`](4.3.4/results/) |
| [`4.4`](4.4/) | Mục 4.3.2–4.3.3 | Tổng hợp đánh đổi tốc độ, dung lượng và chi phí chuẩn bị với PostgreSQL | Tài | [`scripts/`](4.4/scripts/) | [`results/`](4.4/results/) |
| [`4.5`](4.5/) | Mục 4.3.3 | Kiểm toán đối chiếu PostgreSQL và tổng hợp bảng báo cáo | Tuấn | [`scripts/`](4.5/scripts/) | [`results/`](4.5/results/) |
| [`4.6`](4.6/) | Mục 4.4 (Bảng 4.8; Mục 4.4.1 Bảng 4.9) | Đối chiếu cùng hệ cột: ClickHouse MergeTree vs DuckDB 2.0.1 | Hà | [`scripts/`](4.6/scripts/) | [`results/`](4.6/results/) |
