# 4.3.4 — Chi phí nạp, tạo chỉ mục và sắp xếp vật lý / bảo trì (ver1: Xeon; ver2: Core i5 — Mục 4.3.2, Bảng 4.7)

- **Phụ trách:** Tài (Bảng 4.7 i5 — ver2) & Tuấn (hồ sơ Xeon đối chiếu — ver1)
- **Vị trí trong báo cáo PDF 58 trang:** Mục **4.3.2** (**Bảng 4.7** thời gian chuẩn bị dữ liệu; thư mục `4.3.4` giữ theo cấu trúc lưu trữ ban đầu).
- **Mô tả:** Thời gian INSERT/COPY BINARY, OPTIMIZE FINAL, CREATE INDEX (BRIN/B-tree) và VACUUM (ANALYZE) trên máy Xeon (ver1) và máy Core i5 (ver2).

## Nội dung

- **Scripts:**
  - [`compare_4_3_4_setup_costs.py`](scripts/compare_4_3_4_setup_costs.py)
- **Results:** **11 tệp** minh chứng ([`files.sha256.json`](results/files.sha256.json)).

## Kiểm tra

```bash
python chapter-4/4.3.4/scripts/compare_4_3_4_setup_costs.py
```
