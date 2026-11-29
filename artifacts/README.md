# HỒ SƠ KẾT QUẢ ĐÃ ĐƯỢC PHÊ DUYỆT (OFFICIAL ARTIFACTS)

> **Học phần**: Hệ quản trị Cơ sở dữ liệu (DBMS) — INT3202  
> **Đề tài**: Kiến trúc Lưu trữ MergeTree trong ClickHouse  
> **Nhóm thực hiện**: INT3202_I_GROUP_8 (Hà – Tuấn – Tài)

---

## 1. NGUYÊN TẮC QUẢN LÝ ARTIFACTS

Thư mục `artifacts/` chứa các bộ kết quả thực nghiệm chính thức đã được kiểm tra, rà soát chéo giữa các thành viên và đóng băng trước khi đưa vào Báo cáo Khoa học (`report/[dbms] final 5.docx`).
- Mọi số liệu trong thư mục này đều có nguồn gốc từ các lượt chạy benchmark thực tế trên hệ thống.
- Tuyệt đối không commit các kết quả chạy thử (smoke test) hoặc dữ liệu synthetic vào thư mục artifacts.
- Các tệp kết quả thô có dung lượng quá lớn được nén vào `share_results.zip` và quản lý tại bản phát hành GitHub Release.

---

## 2. CẤU TRÚC DANH MỤC ARTIFACTS

```
artifacts/
├── ha/laptop1/main01/          # Hồ sơ thực nghiệm E1 (Sorting Key & Calibration)
│   ├── config.json             # Bản chụp cấu hình thực nghiệm protocol.json
│   ├── effective_settings.json # Thiết lập tham số thực tế của ClickHouse
│   ├── environment.json        # Thông số phần cứng máy đo laptop1 (Ryzen 7 5800H, NVMe)
│   ├── input_manifest.json     # Mã băm SHA-256 các tệp dữ liệu đầu vào
│   ├── checks/                 # Kết quả kiểm tra tính đúng đắn dữ liệu
│   ├── ddl/                    # Lệnh DDL tạo các bảng keys_1m, keys_3m, keys_10m, keys_30m
│   ├── explain/                # Kế hoạch thực thi EXPLAIN indexes = 1 của 15 kịch bản
│   ├── figures/                # Hệ thống biểu đồ định dạng SVG và PNG
│   ├── model/                  # Trọng số mô hình OLS và dự báo trước thời gian chạy
│   ├── queries/                # Thời gian đo đạc chi tiết từng lượt (10 runs + 2 warmups)
│   ├── setup/                  # Cấu hình phần cứng và thông số nhân Linux
│   └── summary/                # Bảng CSV tổng hợp: queries.csv, storage.csv, model_accuracy.json
└── addons/laptop1/             # Hồ sơ các thực nghiệm chuyên sâu bổ sung
    ├── duckdb_vs_clickhouse.json   # Kết quả đối chứng trực diện DuckDB 2.0.1 vs ClickHouse (kèm Mann-Whitney U test)
    ├── mergetree_features.json     # Khảo sát Skipping Index (minmax, bloom_filter), Projections và External Memory Spill
    └── ch5_compact_wide_final.json # Kết quả PoC Chương 5: Streaming Clickstream Micro-batch 500 ms và đo lường ReplacingMergeTree FINAL
```

---

## 3. THẨM ĐỊNH KẾT QUẢ VÀ TÁI LẬP

Các kết quả trong thư mục này được sử dụng để xuất tự động ra các bảng mã LaTeX tại `report/tables/` và được phân tích chi tiết trong các tài liệu bổ sung:
- [Tài liệu Bổ sung Kết quả Thực nghiệm](file:///D:/demo/clickhouse-mergetree-study/docs/TAI_LIEU_BO_SUNG_KET_QUA_THUC_NGHIEM.md)
- [Tài liệu Bổ sung Kịch bản Demo](file:///D:/demo/clickhouse-mergetree-study/docs/TAI_LIEU_BO_SUNG_KICH_BAN_DEMO.md)
- [Biên bản Nghiệm thu Kỹ thuật](file:///D:/demo/clickhouse-mergetree-study/docs/VALIDATION.md)
