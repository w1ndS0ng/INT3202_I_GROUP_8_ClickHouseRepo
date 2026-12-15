# Nhật ký thực nghiệm bổ sung

Dùng [báo cáo](../../report/main.pdf) và [hướng dẫn chạy](../../docs/THUC_NGHIEM_BO_SUNG.md) để đối chiếu dữ liệu ngày 14/12/2026. Các tệp ở [laptop1/](laptop1/) thuộc đợt đo ban đầu.

| Dữ liệu | Nội dung và vị trí trong báo cáo | Trường cần đối chiếu |
|---|---|---|
| [core](uet_core_20261214.json) | Spill, xóa và cache ở bảng 3.13–3.14. Nạp từ Parquet ở bảng 4.9 | `spill`, `deletes`, `cache`, `build` |
| [columns](uet_columns_20261214.json) | Dung lượng nén theo từng cột, mục 5.3.1 | `by_page`, `by_minute` |
| [stream](uet_stream_20261214.json) | Gửi lại giao dịch ở mục 5.2.2 và một lượt đọc kèm ghi ở bảng 5.4 | `replay`, `compact`, `wide` |
| [windows](uet_windows_20261214.json) | 12 lượt đọc liên tục ở bảng 5.5, 60 hoặc 301 nhóm phút | `p95_ms`, `p95_server_ms`, `qps`, `reads` |
| [paced](uet_paced_20261214.json) | Sáu lượt làm mới mỗi 250 ms ở bảng 5.5, mỗi lượt 960 truy vấn | `p95_ms`, `qps`, `batches` |
| [cdc](uet_cdc_20261214.json) | 30 lô giao dịch qua Kafka đến Chrome ở bảng 5.6 | `events`, `timing_ms` |

Trong `windows` và `paced`, tên mỗi lượt có dạng `định_dạng_số_phút_vòng`, ví dụ `compact_60_0`. Mỗi phần tử của `reads` ghi thời điểm kết thúc so với đầu cửa sổ theo giây, độ trễ client theo ms và số lô đã thấy. Tính p95 theo hạng làm tròn lên trong từng lượt, sau đó lấy trung vị ba lượt cùng cấu hình.

Bảng 5.6 tính riêng từng công đoạn và tổng thời gian trên từng lô. Ba giá trị trong mỗi dãy `timing_ms` lần lượt là phân vị 50, phân vị 95 và giá trị lớn nhất. Tổng thời gian dùng trực tiếp khoảng từ `source` đến `ack`.
