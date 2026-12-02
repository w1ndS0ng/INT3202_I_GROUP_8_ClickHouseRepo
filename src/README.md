# Thư viện Lõi Nghiên cứu (`src/`)

Thư mục `src/mtstudy/` cài đặt toàn bộ thư viện Python chuẩn hóa (dựa trên thư viện chuẩn cho HTTP client ClickHouse) phục vụ chuẩn bị dữ liệu, chạy benchmark, hồi quy tuyến tính và đối chứng đa hệ quản trị.

| Module | Chức năng chính |
|---|---|
| [`mtstudy/cli.py`](mtstudy/cli.py) | Định nghĩa và phân phối toàn bộ lệnh dòng lệnh cho `scripts/study.py`. |
| [`mtstudy/common.py`](mtstudy/common.py) | ClickHouse HTTP client, cấu hình `client.xml`, đọc/ghi JSON/CSV và tính trung vị, Q1–Q3, IQR. |
| [`mtstudy/dataset.py`](mtstudy/dataset.py) | Chuyển đổi 30 shard Parquet sang RowBinary 44 B/dòng, lấy mẫu lồng nhau modulo 30 và kiểm tra SHA-256. |
| [`mtstudy/runner.py`](mtstudy/runner.py) | Quản trị vòng đời thực nghiệm (`init`, `build`, `queries`, `ingest`), thu `system.query_log`, `system.part_log` và `EXPLAIN`. |
| [`mtstudy/model.py`](mtstudy/model.py) | Mô hình chi phí tuyến tính OLS $T = \alpha + \beta \cdot R_{\text{est}}$ theo độ chọn lọc hạt dữ liệu. |
| [`mtstudy/analysis.py`](mtstudy/analysis.py) | Khớp mô hình (`fit`), dự báo holdout (`forecast`), tổng hợp CSV (`summarize`), vẽ đồ thị (`plot`) và xuất bảng LaTeX. |
| [`mtstudy/comparison.py`](mtstudy/comparison.py) | Bộ điều phối đối chứng ClickHouse và PostgreSQL (`psycopg` v3, bảng Heap, B-tree, BRIN, `EXPLAIN ANALYZE`). |
