# HỒ SƠ KẾT QUẢ ĐÃ ĐƯỢC PHÊ DUYỆT (OFFICIAL ARTIFACTS)

[Danh mục sáu tệp đo bổ sung](addons/README.md) dẫn tới kết quả gốc và hướng dẫn tái lập từng trường hợp.

> **Học phần**: Hệ quản trị Cơ sở dữ liệu (DBMS) — INT3202  
> **Đề tài**: Kiến trúc Lưu trữ MergeTree trong ClickHouse  
> **Nhóm thực hiện**: INT3202_I_GROUP_8 (Hà – Tuấn – Tài)

---

## 1. NGUYÊN TẮC QUẢN LÝ ARTIFACTS

Thư mục `artifacts/` chứa hồ sơ các thực nghiệm mở rộng (`artifacts/addons/`) đã được kiểm tra và đối chiếu trước khi đưa vào Báo cáo Khoa học ([`report/main.tex`](../report/main.tex) và bản PDF chính thức trong [`report/`](../report/README.md)). Các kết quả chính thức của E1–E3 và đối chứng PostgreSQL được tổ chức trực tiếp theo từng mục trong [`../chapter-3/`](../chapter-3/README.md) (`3.3`, `3.4`, `3.5`, `3.6`) và [`../chapter-4/`](../chapter-4/README.md).
- Mọi số liệu trong thư mục này đều có nguồn gốc từ các lượt chạy benchmark thực tế trên hệ thống.
- Tuyệt đối không commit các kết quả chạy thử (smoke test) hoặc dữ liệu synthetic vào thư mục artifacts.
- Toàn bộ hồ sơ đo đạc chính thức theo từng tiểu mục được lưu trực tiếp kèm khóa kiểm chứng `files.sha256.json` trong `chapter-2/`..`chapter-5/`, còn các tệp dữ liệu nhị phân thô kích thước lớn (`data/`, `results/`) được loại trừ qua `.gitignore` và tái lập qua `scripts/study.py`.

---

## 2. CẤU TRÚC DANH MỤC ARTIFACTS

```
artifacts/
├── README.md
└── addons/laptop1/               # Hồ sơ các thực nghiệm chuyên sâu bổ sung
    ├── duckdb_vs_clickhouse.json   # Kết quả đối chứng trực diện DuckDB 2.0.1 vs ClickHouse (kèm Mann-Whitney U test)
    ├── mergetree_features.json     # Khảo sát Skipping Index (minmax, bloom_filter), Projections và External Memory Spill
    ├── ch5_compact_wide_final.json # Kết quả hợp nhất Wide Part 77,57 MiB song song 16 luồng đọc & ReplacingMergeTree FINAL
    └── ch5_poc_clickstream.json    # Log JSON đầy đủ bài toán PoC Clickstream 10.000 eps (Chương 5)
```

*(Ghi chú: Dữ liệu, nhật ký truy vấn và biểu đồ chính thức của E1 được lưu theo cấu trúc từng mục tại `../chapter-3/3.3.1/` đến `../chapter-3/3.3.4/`, E2 tại `../chapter-3/3.4.1/` đến `../chapter-3/3.4.4/`, và E3 tại `../chapter-3/3.5.1/` đến `../chapter-3/3.5.4/`.)*

---

## 3. THẨM ĐỊNH KẾT QUẢ VÀ TÁI LẬP

Các kết quả trong thư mục này được tổng hợp vào hệ thống bảng/hình trong `report/` và được phân tích chi tiết trong các tài liệu bổ sung:
- [Tài liệu Bổ sung Kết quả Thực nghiệm](../docs/TAI_LIEU_BO_SUNG_KET_QUA_THUC_NGHIEM.md)
- [Tài liệu Bổ sung Kịch bản Demo](../docs/TAI_LIEU_BO_SUNG_KICH_BAN_DEMO.md)
- [Biên bản Nghiệm thu Kỹ thuật](../docs/VALIDATION.md)
