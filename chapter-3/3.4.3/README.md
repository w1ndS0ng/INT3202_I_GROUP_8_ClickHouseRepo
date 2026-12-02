# 3.4.3 — E2 — Kết quả loại bỏ granule, thời gian truy vấn và dung lượng chỉ mục

- **Phụ trách:** Tuấn
- **Mô tả:** EXPLAIN 15 tổ hợp, bảng tổng hợp `queries_ver2.csv`, `storage_ver2.csv`, `granularity_cost_ver2.csv` và Hình E2 bản cuối (`v7_ver4` 450 DPI) trên tập 30M (`ver2_formal_30m`).

## Nội dung

- **Scripts:**
  - [`summarize_and_plot_e2.py`](scripts/summarize_and_plot_e2.py) (`--plot` để tái tạo hình `v7_ver4` 450 DPI từ dữ liệu `summary/`)
- **Results:** **29 tệp** minh chứng bản cuối ([`files.sha256.json`](results/files.sha256.json)).

## Kiểm tra

```bash
python chapter-3/3.4.3/scripts/summarize_and_plot_e2.py
```
