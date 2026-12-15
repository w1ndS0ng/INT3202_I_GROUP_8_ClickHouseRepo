# 4.3.3 — Dung lượng dữ liệu và chỉ mục (ver1: Xeon; ver2: Core i5 — Mục 4.3.2, Bảng 4.6)

- **Phụ trách:** Tài (Bảng 4.6 i5 — ver2) & Tuấn (hồ sơ Xeon đối chiếu — ver1)
- **Vị trí trong báo cáo PDF 58 trang:** Mục **4.3.2** (**Bảng 4.6** dung lượng trên đĩa của 30 triệu dòng; thư mục `4.3.3` giữ theo cấu trúc lưu trữ ban đầu).
- **Mô tả:** Số đo dung lượng bảng nén, marks, chỉ mục trên đĩa và RAM cho 5 cấu hình trên máy Xeon (ver1) và máy Core i5 (ver2).

## Nội dung

- **Scripts:**
  - [`compare_4_3_3_storage.py`](scripts/compare_4_3_3_storage.py)
- **Results:** **7 tệp** minh chứng ([`files.sha256.json`](results/files.sha256.json)).

## Kiểm tra

```bash
python chapter-4/4.3.3/scripts/compare_4_3_3_storage.py
```
