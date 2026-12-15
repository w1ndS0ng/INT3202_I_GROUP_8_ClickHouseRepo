# 3.5.2 — E3 — Đo thời gian ACK, số parts và công việc background merge

- **Phụ trách:** Tài
- **Mô tả:** Nhật ký nạp từng lượt, kiểm chứng 30M và gói log đầy đủ cho 3 đợt $\times$ 3 vòng = 27 lượt nạp chính thức (`ver2_three_runs`, Bảng 3.9).

## Nội dung

- **Scripts:**
  - [`run_e3_ingest_and_verify.py`](scripts/run_e3_ingest_and_verify.py)
  - [`e3_check_results.py`](scripts/e3_check_results.py)
- **Results:** **13 tệp** minh chứng bản cuối ([`files.sha256.json`](results/files.sha256.json)).

## Kiểm tra và tái lập đủ 3 đợt (27 lượt)

```bash
# Kiểm tra danh mục minh chứng đã lưu
python chapter-3/3.5.2/scripts/run_e3_ingest_and_verify.py

# Tái lập đủ 3 đợt x 9 lượt = 27 lượt và hậu kiểm từng đợt
for r in main01 main02 main03; do
  bash scripts/run_member.sh tai laptop_i5 "$r"
  python3 scripts/e3_check_results.py --machine laptop_i5 --run "$r" --scale 30m
done
```
