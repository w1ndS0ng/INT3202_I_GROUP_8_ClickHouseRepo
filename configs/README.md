# Cấu hình Thực nghiệm (`configs/`)

Thư mục này chứa toàn bộ tham số giao thức, mẫu xác thực và cấu hình máy chủ được chuẩn hóa cho chuỗi thực nghiệm E1–E3 (Chương 3) và đối chứng PostgreSQL (Chương 4).

| Tệp / Thư mục | Mô tả ngắn gọn |
|---|---|
| [`protocol.json`](protocol.json) | Giao thức chuẩn `mergetree-v2`: schema 12 cột (44 B/dòng), tham số W0–W4 (`CounterID = 3258`, `RegionID = 229`), thiết lập chung và phiên bản E2 `26.10.3.7`. Khi khởi tạo E1, [cấu hình Hà](members/ha.json) chọn `26.10.4.207`. |
| [`protocol.e3.v2.json`](protocol.e3.v2.json) | Giao thức tự chọn khi khởi tạo cho Tài trên ClickHouse `26.10.3.7`, dùng cho thực nghiệm nạp theo lô và hợp nhất nền E3 (`10k`, `100k`, `1M`). |
| [`comparison.json`](comparison.json) | Ma trận 5 cấu hình đối chứng ClickHouse (`CH0`, `CH1`) và PostgreSQL 18.6 (`PG0`, `PG1` BRIN, `PG2` B-tree). |
| [`client.example.xml`](client.example.xml) | Mẫu cấu hình kết nối ClickHouse (sao chép ra `~/.config/mergetree-study/client.xml`, không lưu mật khẩu trong repo). |
| `members/` | Cấu hình định danh 3 thành viên (`ha.json`, `tuan.json`, `tai.json`). |
| `server/part_log.xml` | Cấu hình bật ghi `system.part_log` phục vụ theo dõi hợp nhất nền trong E3. |
