# 4.4 — Phân tích đánh đổi giữa tốc độ truy vấn, dung lượng và chi phí chuẩn bị (PostgreSQL)

- **Phụ trách:** Tài
- **Vị trí trong báo cáo PDF 58 trang:** Nội dung phân tích đánh đổi PostgreSQL được tổng hợp trong **Mục 4.3.2–4.3.3** (Bảng 4.3–4.7). Trong PDF 58 trang, **Mục 4.4** là phần *Đối chiếu với DuckDB trên dữ liệu đã nạp* (**Bảng 4.8–4.9**, hồ sơ lưu tại [`../4.6/`](../4.6/) và [`../../artifacts/addons/uet_core_20261214.json`](../../artifacts/addons/uet_core_20261214.json)).
- **Mô tả:** Tổng hợp đa chiều đặt độ trễ (W0–W4), dung lượng lưu trữ/chỉ mục và chi phí chuẩn bị cạnh nhau để phân tích đánh đổi.

## Nội dung

- **Scripts:**
  - [`synthesize_4_4_tradeoffs.py`](scripts/synthesize_4_4_tradeoffs.py)
  - [`analysis_audit_comparison_ver1.py`](scripts/analysis_audit_comparison_ver1.py)
- **Results:** **1 tệp** minh chứng ([`files.sha256.json`](results/files.sha256.json)).

## Kiểm tra

```bash
python chapter-4/4.4/scripts/synthesize_4_4_tradeoffs.py
```
