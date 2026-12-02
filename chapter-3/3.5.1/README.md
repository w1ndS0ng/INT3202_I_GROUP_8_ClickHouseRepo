# 3.5.1 — E3 — Đối chứng lô 10k/100k/1M và chuẩn bị dữ liệu nạp

- **Phụ trách:** Tài
- **Mô tả:** Cấu hình E3, môi trường máy Core i5-11400H (5,65 GiB RAM) và cấu hình 3 đợt chạy chính thức 30M (`ver2_three_runs`, 27 lượt nạp).

## Nội dung

- **Scripts:**
  - [`prepare_e3_configs.py`](scripts/prepare_e3_configs.py)
- **Results:** **12 tệp** minh chứng bản cuối ([`files.sha256.json`](results/files.sha256.json)).

## Kiểm tra

```bash
python chapter-3/3.5.1/scripts/prepare_e3_configs.py
```
