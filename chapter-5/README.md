# Chương 5 — Case Study nâng cao: Xử lý Clickstream thời gian thực bằng MergeTree

Xem [bảng 5.5 và 5.6 trong báo cáo](../report/main.pdf) cùng [nhật ký bổ sung](../artifacts/addons/README.md) để phân biệt ngưỡng đọc 50 ms với ngưỡng cập nhật 1,5 giây.

Tích hợp từ nhánh `origin/ha/sorting-key` (commit `3f6b6b8`) theo cấu trúc theo chương/tiểu mục của nhánh `main`.

| Mục | Nội dung | Phụ trách | Scripts | Results |
|---|---|---|---|---|
| [`5.2`](5.2/) | Thiết kế giải pháp luồng 3 tầng gắn với 3 cơ chế MergeTree (Hình 5.1) | Hà | [`scripts/`](5.2/scripts/) | [`results/`](5.2/results/) |
| [`5.3`](5.3/) | Kiểm chứng PoC: Chuyển đổi Compact → Wide song song 16 luồng đọc, `ReplacingMergeTree FINAL` 5% tài chính và Hình 5.2 | Hà | [`scripts/`](5.3/scripts/) | [`results/`](5.3/results/) |
| [`5.4`](5.4/) | Kiến trúc lai PostgreSQL–ClickHouse và ranh giới áp dụng (Hình 5.3) | Hà | [`scripts/`](5.4/scripts/) | [`results/`](5.4/results/) |

> **Ghi chú phạm vi hồ sơ tái lập:** Log JSON thô và kịch bản tái lập cho kiểm chứng **Compact → Wide Merge (77,57 MiB song song 16 luồng đọc)** và **`ReplacingMergeTree FINAL` trên 5% luồng tài chính (1,8M dòng)** (Phụ lục B, **Bảng B.2**) được lưu tại [`5.3/results/ch5_compact_wide_final_ver1.json`](5.3/results/ch5_compact_wide_final_ver1.json), kèm 3 hình chính thức (`figure_5_1_ver1.png`–`figure_5_3_ver1.png`). Log JSON đầy đủ của giai đoạn PoC 36M sự kiện (**Bảng 5.1, 5.2, 5.3, B.1** trong báo cáo PDF 58 trang) đã được bổ sung tại [`../artifacts/addons/laptop1/ch5_poc_clickstream.json`](../artifacts/addons/laptop1/ch5_poc_clickstream.json).
