# Bộ Kiểm thử Đơn vị (`tests/`)

Thư mục này chứa 18 unit tests tự động xác minh logic xử lý nhị phân, lấy mẫu lồng nhau, mô hình tuyến tính OLS, tính cô lập tái lập, tổng hợp 3 đợt E3 (27 lượt) và ngữ nghĩa đối chứng PostgreSQL.

| Tệp kiểm thử | Số lượng | Nội dung kiểm tra |
|---|---:|---|
| [`test_core.py`](test_core.py) | 11 | Ranh giới byte theo batch, schema 12 cột 44 B/dòng, tính lồng nhau modulo 30, hồi quy OLS, khóa giao thức/thứ tự dòng, cô lập thư mục/database tạm và tổng hợp 3 đợt E3 (27 lượt). |
| [`test_comparison.py`](test_comparison.py) | 7 | Ghim giao thức `comparison.json`, chuyển đổi dữ liệu có dấu, bảo toàn thứ tự COPY và tương đương ngữ nghĩa W0–W4. |

## Cách chạy

```bash
python -m unittest discover -s tests -v
```
