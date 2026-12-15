# QUẢN LÝ MANIFEST VÀ KHÓA TOÀN VẸN DỮ LIỆU (DATA MANIFESTS)

> **Học phần**: Hệ quản trị Cơ sở dữ liệu (DBMS) — INT3202  
> **Đề tài**: Kiến trúc Lưu trữ MergeTree trong ClickHouse  
> **Nhóm thực hiện**: INT3202_I_GROUP_8 (Hà – Tuấn – Tài)

---

## 1. MỤC TIÊU VÀ Ý NGHĨA

Thư mục `manifests/` chứa các tệp kê khai siêu dữ liệu (metadata), mã băm kiểm tra tính toàn vẹn (SHA-256) và kết quả kiểm định phân bố thống kê của tập dữ liệu 30 triệu dòng ClickBench hits (`30.000.000` dòng, `12` cột định kiểu cố định, `44` byte/dòng ở định dạng `RowBinary`). Mã băm giúp phát hiện thay đổi về nội dung và thứ tự dòng.

Khi chuyển từ Parquet, `clickhouse-local` giữ thứ tự nguồn. Đợt xuất gốc có 13 shard với thứ tự khối khác thứ tự nguồn. [Bản đồ thứ tự dòng](hits30m.row-order.json) ghi từng đoạn dưới dạng cặp vị trí bắt đầu tính từ 0 và số dòng. Khi cần, script ghép lại các đoạn theo thứ tự đã ghi rồi kiểm tra SHA-256 theo [khóa chung](hits30m.lock.json). Mỗi dòng phải xuất hiện đúng một lần.

[Khóa E3 gốc](hits30m.e3.lock.json) lưu thứ tự xuất riêng của đợt E3. Để chạy lại E3 trên bộ dữ liệu chung, script kiểm tra số dòng, tổng và XOR của mã băm trên 30 triệu dòng. Kết quả kiểm tra mới nằm trong `data/e3-audit/`. Các mẫu nhỏ phụ thuộc thứ tự dòng.

---

## 2. DANH MỤC CÁC TỆP MANIFEST CHUẨN HÓA

### 2.1. `hits30m.lock.json` & `hits30m.e3.lock.json`
- **Vai trò**: Tệp khóa toàn vẹn (Integrity Lock Manifest).
- **Nội dung**: Bảng ánh xạ mã băm SHA-256 của toàn bộ 30 tệp Parquet gốc tải về từ S3 và 30 tệp RowBinary tương ứng (44 byte/dòng), cố định thứ tự shard và tệp giữa các máy thực nghiệm.
- **Cơ chế xác thực**:
  ```bash
  python3 scripts/study.py dataset --shards 30 --lock manifests/hits30m.lock.json
  ```
  Script tự động đối chiếu mã băm từng tệp trên đĩa với tệp khóa. Nếu phát hiện bất kỳ sự sai khác nào, quy trình nạp sẽ bị dừng ngay lập tức.

### 2.2. `hits30m.profile.json` & `hits30m.e3.profile.json`
- **Vai trò**: Hồ sơ phân bố giá trị thống kê của tập 30M và đáp án đối chứng.
- **Nội dung**:
  - Phân bố chuỗi thời gian: Thống kê số lượng dòng theo từng ngày trong tháng 7/2013.
  - Phân bố tần suất `CounterID`: Xác định các website có mật độ truy cập cao (heavy-tailed) làm căn cứ lựa chọn tham số lọc cho các truy vấn $W1$ (`CounterID = 3258`).
  - Phân bố khu vực `RegionID`: Xác định mã vùng phổ biến làm biến kiểm soát tiêu cực $W4$ (`RegionID = 229`).

### 2.3. `hits30m.sampling-audit.json`
- **Vai trò**: Biên bản kiểm định tính toàn vẹn của phương pháp lấy mẫu hệ thống (Systematic Sampling Modulo 30).
- **Nội dung**: Kiểm tra và xác nhận tính lồng nhau nghiêm ngặt ($1M \subset 3M \subset 10M \subset 30M$) theo quy tắc `ordinal mod 30`, chứng minh không có bản ghi nào bị trùng lặp hoặc mất mát trên cả 30 shard.

### 2.4. `hits30m.schema-audit.json` & `hits30m.e3.schema-audit.json`
- **Vai trò**: Báo cáo thẩm định schema và kiểu dữ liệu.
- **Nội dung**: Xác nhận độ rộng vật lý của 12 cột số/ngày/giờ đạt đúng chuẩn 44 byte/hàng trong định dạng RowBinary, kiểm tra biên giá trị và fingerprint nguồn–đích, loại trừ hoàn toàn chi phí overhead của kiểu chuỗi (String) hoặc mảng mặt nạ Nullable.

### 2.5. `hits30m.sources.json`
- **Vai trò**: Danh mục nguồn gốc, URL, kích thước, số dòng và SHA-256 của 30 tệp Parquet gốc tải trực tiếp từ kho lưu trữ chính thức của ClickHouse (AWS Athena partitioned datasets).
