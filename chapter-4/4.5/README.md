# 4.5 — Kết luận đối chiếu theo từng workload và kiểm toán Chương 4 (PostgreSQL)

- **Phụ trách:** Tuấn
- **Vị trí trong báo cáo PDF 58 trang:** Hồ sơ kiểm toán và bảng tổng hợp cho phép đối chiếu PostgreSQL ở **Mục 4.3** (Bảng 4.3–4.7 và giới hạn tại **Mục 4.3.3**; thư mục `4.5` giữ theo cấu trúc lưu trữ ban đầu).
- **Mô tả:** Bảng tổng hợp báo cáo Chương 4 (report_tables), kết quả kiểm toán độc lập (audit.json), xác nhận PASS_FORMAL và danh mục SHA-256.

## Nội dung

- **Scripts:**
  - [`verify_4_5_conclusions.py`](scripts/verify_4_5_conclusions.py)
- **Results:** **4 tệp** minh chứng ([`files.sha256.json`](results/files.sha256.json)).

## Kiểm tra

```bash
python chapter-4/4.5/scripts/verify_4_5_conclusions.py
```
