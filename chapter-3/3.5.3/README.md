# 3.5.3 — E3 — Kết quả thông lượng nạp, timeline số part và dung lượng

- **Phụ trách:** Tài
- **Mô tả:** Bảng tổng hợp trung bình/phân vị theo cỡ lô và biểu đồ timeline số active parts cho 3 đợt 27 lượt chính thức (`ver2_three_runs`).

## Nội dung

- **Scripts:**
  - [`summarize_and_plot_e3.py`](scripts/summarize_and_plot_e3.py)
- **Results:** **65 tệp** minh chứng bản cuối ([`files.sha256.json`](results/files.sha256.json)).

## Kiểm tra và tổng hợp 3 đợt (Bảng 3.9)

```bash
# Kiểm tra danh mục minh chứng đã lưu
python chapter-3/3.5.3/scripts/summarize_and_plot_e3.py

# Tổng hợp 3 đợt E3 độc lập (27 lượt) sau khi chạy đủ 3 phiên
python3 scripts/aggregate_e3_runs.py --machine laptop_i5 --runs main01 main02 main03 --scale 30m
```
