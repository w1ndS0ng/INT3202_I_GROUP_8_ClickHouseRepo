# 3.4.2 — E2 — Chạy đo 150 lượt và kiểm tra công thức marks / primary index

- **Phụ trách:** Tuấn
- **Mô tả:** Thời gian nạp/OPTIMIZE chuẩn bị, câu lệnh SQL, nhật ký 150 lượt đo và kiểm chứng công thức M_est, I_key_est trên tập chính thức 30M (`ver2_formal_30m`).

## Nội dung

- **Scripts:**
  - [`run_e2_queries_and_formulas.py`](scripts/run_e2_queries_and_formulas.py)
- **Results:** **26 tệp** minh chứng bản cuối ([`files.sha256.json`](results/files.sha256.json)).

## Kiểm tra

```bash
python chapter-3/3.4.2/scripts/run_e2_queries_and_formulas.py
```
