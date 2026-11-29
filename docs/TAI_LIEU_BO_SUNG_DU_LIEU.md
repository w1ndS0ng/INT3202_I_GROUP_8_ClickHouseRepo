# TÀI LIỆU BỔ SUNG: DỮ LIỆU NGHIÊN CỨU VÀ QUẢN LÝ TẬP MẪU

> **Học phần**: Hệ quản trị Cơ sở dữ liệu (DBMS) — INT3202  
> **Đề tài**: Nghiên cứu MergeTree trong ClickHouse: Đánh giá tác động của Sorting Keys, Index Granularity, Background Merges và so sánh với PostgreSQL  
> **Nhóm thực hiện**: INT3202_I_GROUP_8 (Hà – Tuấn – Tài)  
> **Phiên bản tài liệu**: v1.0 (Đồng bộ Báo cáo Nghiên cứu `[dbms] final 5`)

---

## 1. NGUỒN GỐC VÀ BỐI CẢNH TẬP DỮ LIỆU

Để đánh giá trung thực và khách quan hiệu năng của động cơ lưu trữ **MergeTree** trong ClickHouse, nghiên cứu sử dụng tập dữ liệu thực tế từ bộ chuẩn công nghiệp nổi tiếng thế giới: **ClickBench (hits dataset)**.

- **Nguồn gốc**: Bộ chuẩn ClickBench được phát triển bởi đội ngũ sáng lập ClickHouse, trích xuất từ dữ liệu phân tích nhật ký truy cập web (web analytics logs) thực tế của hệ thống Yandex.Metrica.
- **Đặc trưng tải công việc**: Dữ liệu phản ánh chính xác hành vi người dùng trực tuyến theo thời gian thực (clickstream) với tính chất thêm liên tục (append-only), lưu lượng lớn, chứa đựng phân bố lệch mạnh (heavy-tailed / power-law distribution) về số lượng lượt xem giữa các website và khu vực địa lý.
- **Quy mô toàn phần**: Tập gốc ClickBench chứa 100 triệu dòng và 105 cột dữ liệu phong phú. Trong phạm vi đề tài này, nghiên cứu trích xuất một tập con có kiểm soát gồm **30 triệu bản ghi (30.000.000 rows)** trải rộng trên **30 phân đoạn (shards)** độc lập.

---

## 2. QUY CÁCH DỮ LIỆU 12 CỘT (DATA DICTIONARY)

Thay vì nạp toàn bộ 105 cột gây nhiễu và lãng phí bộ nhớ không cần thiết cho mục tiêu giải phẫu tầng lưu trữ, nghiên cứu chọn lọc có chủ đích **12 cột số, ngày và thời gian** có kiểu dữ liệu cố định.

### 2.1. Bảng đặc tả chi tiết 12 cột

| STT | Tên cột | Kiểu ClickHouse | Kiểu Parquet | C Struct Type | Độ rộng | Ý nghĩa nghiệp vụ trong Clickstream |
|:---:|:---|:---|:---|:---|:---:|:---|
| 1 | `EventTime` | `DateTime('UTC')` | `TIMESTAMP_MILLIS` | `uint32_t` | 4 bytes | Thời điểm chính xác phát sinh sự kiện (giây epoch UTC) |
| 2 | `EventDate` | `Date` | `DATE` | `uint16_t` | 2 bytes | Ngày phát sinh sự kiện (số ngày kể từ 1970-01-01) |
| 3 | `CounterID` | `Int32` | `INT32` | `int32_t` | 4 bytes | Mã định danh website/dịch vụ theo dõi (khóa phân tích chính) |
| 4 | `UserID` | `Int64` | `INT64` | `int64_t` | 8 bytes | Mã định danh duy nhất của người dùng |
| 5 | `ClientIP` | `Int32` | `INT32` | `int32_t` | 4 bytes | Địa chỉ IPv4 của máy trạm người dùng |
| 6 | `RegionID` | `Int32` | `INT32` | `int32_t` | 4 bytes | Mã định danh khu vực địa lý/quốc gia của người dùng |
| 7 | `JavaEnable` | `Int8` | `INT32` (ép kiểu) | `int8_t` | 1 byte | Trình duyệt có kích hoạt Java hay không (0 hoặc 1) |
| 8 | `GoodEvent` | `Int8` | `INT32` (ép kiểu) | `int8_t` | 1 byte | Cờ đánh dấu sự kiện hợp lệ (không phải bot độc hại) |
| 9 | `ResolutionWidth` | `Int16` | `INT32` (ép kiểu) | `int16_t` | 2 bytes | Độ phân giải chiều ngang màn hình thiết bị (pixel) |
| 10 | `ResolutionHeight`| `Int16` | `INT32` (ép kiểu) | `int16_t` | 2 bytes | Độ phân giải chiều dọc màn hình thiết bị (pixel) |
| 11 | `AdvEngineID` | `Int8` | `INT32` (ép kiểu) | `int8_t` | 1 byte | Mã mạng lưới quảng cáo chuyển hướng người dùng |
| 12 | `HitColor` | `Int8` | `INT32` (ép kiểu) | `int8_t` | 1 byte | Độ sâu màu sắc hiển thị của màn hình thiết bị |

### 2.2. Tính toán độ rộng dòng vật lý (RowBinary Format)
Khi tuần tự hóa luồng dữ liệu sang định dạng nhị phân nguyên bản `RowBinary` của ClickHouse:
$$\text{Độ rộng 1 dòng} = 4 + 2 + 4 + 8 + 4 + 4 + 1 + 1 + 2 + 2 + 1 + 1 = 44\text{ bytes}$$

Đặc điểm kỹ thuật quan trọng:
- Toàn bộ 12 cột đều là kiểu dữ liệu có độ rộng cố định (Fixed-width primitives), hoàn toàn **không có cột chuỗi biến thiên (String) hay Nullable**, loại bỏ hoàn toàn chi phí lưu trữ mảng byte offset hoặc mảng mặt nạ null.
- Kích thước này được kiểm chứng nghiêm ngặt qua unit test `test_schema_and_identifiers` trong `tests/test_core.py`.
- Tổng dung lượng nhị phân thô chưa nén của 30 triệu dòng là:
  $$30.000.000 \times 44\text{ bytes} = 1.320.000.000\text{ bytes} \approx 1.229,33\text{ MiB}$$

---

## 3. CẤU TRÚC 30 PHÂN ĐOẠN (SHARDS)

Bộ dữ liệu 30 triệu dòng được chia thành 30 phân đoạn độc lập (mỗi phân đoạn tương ứng đúng **1.000.000 dòng**):
- Tên tệp phân đoạn Parquet: `hits_<k>.parquet` ($k \in \{0, 1, 2, 10, 11, 12, \dots, 90, 91, 92\}$).
- Tên tệp phân đoạn RowBinary: `hits_<k>.rowbinary` ($k \in \{0, 1, 2, 10, 11, 12, \dots, 90, 91, 92\}$).

### 3.1. Quy luật chọn shard đại diện
Tập 30 phân đoạn được chọn theo phân bố modulo 10:
- **10 phân đoạn nhóm dư 0**: `hits_0`, `hits_10`, `hits_20`, `hits_30`, `hits_40`, `hits_50`, `hits_60`, `hits_70`, `hits_80`, `hits_90` (chính là tập 10M shard của các nghiên cứu tiền trạm).
- **10 phân đoạn nhóm dư 1**: `hits_1`, `hits_11`, `hits_21`, `hits_31`, `hits_41`, `hits_51`, `hits_61`, `hits_71`, `hits_81`, `hits_91`.
- **10 phân đoạn nhóm dư 2**: `hits_2`, `hits_12`, `hits_22`, `hits_32`, `hits_42`, `hits_52`, `hits_62`, `hits_72`, `hits_82`, `hits_92`.

### 3.2. Dung lượng lưu trữ của các shard

```
Tệp RowBinary (chưa nén):
- Mỗi shard: Đúng 44.000.000 bytes (41,96 MiB).
- Tổng 30 shard: 1.320.000.000 bytes (~1,23 GiB).

Tệp Parquet (nén ZSTD gốc):
- Dao động từ 85.766.533 bytes (~81,79 MiB cho hits_20) đến 230.595.491 bytes (~219,91 MiB cho hits_2).
- Tổng dung lượng 30 tệp Parquet tải về: ~4,2 GiB.
```

---

## 4. PHƯƠNG PHÁP LẤY MẪU HỆ THỐNG XÁC ĐỊNH (SYSTEMATIC SAMPLING)

Để phục vụ các pha hiệu chỉnh mô hình (Calibration) và kiểm thử nhanh, nghiên cứu cần các tập dữ liệu nhỏ hơn ở các quy mô **1 triệu dòng (1M)**, **3 triệu dòng (3M)** và **10 triệu dòng (10M)**.

```mermaid
flowchart TD
    ALL[Toàn bộ 30 Shard: 30.000.000 dòng]
    ALL -->|modulo 30 < 10| S10M[Tập 10M: 10.000.000 dòng]
    S10M -->|modulo 30 < 3| S3M[Tập 3M: 3.000.000 dòng]
    S3M -->|modulo 30 < 1| S1M[Tập 1M: 1.000.000 dòng]
```

### 4.1. Tại sao không dùng lấy mẫu ngẫu nhiên (Random Sampling)?
1. **Mất tính tất định (Non-deterministic)**: Lấy mẫu ngẫu nhiên qua hàm `rand()` hay bộ sinh số ngẫu nhiên dễ tạo ra các tập mẫu khác nhau giữa ba máy tính của ba thành viên, phá vỡ tính tái lập của nghiên cứu.
2. **Làm méo mó phân bố chuỗi thời gian**: Nếu chỉ lấy ngẫu nhiên một vài shard đầu tiên (ví dụ shard `hits_0`), tập mẫu sẽ bị thiên lệch cực lớn do shard 0 chỉ chứa dữ liệu của ngày đầu tiên trong tháng 7 và thiếu vắng hoàn toàn các website phổ biến xuất hiện ở các shard sau.

### 4.2. Công thức lấy mẫu hệ thống lồng nhau
Nghiên cứu áp dụng phương pháp lấy mẫu hệ thống xác định dựa trên chỉ số dòng toàn cục ($i \in [0, 29.999.999]$):
- **Tập mẫu 1M** (`sample_1m.rowbinary`): Lấy các dòng thỏa mãn:
  $$i \pmod{30} < 1 \iff i \pmod{30} = 0$$
  Tương ứng với mỗi shard đóng góp đúng **33.333 hoặc 33.334 dòng** rải đều từ đầu đến cuối tệp. Dung lượng tệp: đúng `44.000.000 bytes`.
- **Tập mẫu 3M** (`sample_3m.rowbinary`): Lấy các dòng thỏa mãn:
  $$i \pmod{30} < 3$$
  Tương ứng với mỗi shard đóng góp đúng **100.000 dòng**. Dung lượng tệp: đúng `132.000.000 bytes`.
- **Tập mẫu 10M** (`sample_10m.rowbinary`): Lấy các dòng thỏa mãn:
  $$i \pmod{30} < 10$$
  Tương ứng với mỗi shard đóng góp đúng **333.333 hoặc 333.334 dòng**. Dung lượng tệp: đúng `440.000.000 bytes`.

### 4.3. Đảm bảo quan hệ bao hàm lồng nhau (Strict Nesting Property)
Nhờ thiết kế điều kiện lọc dạng ngưỡng ($< 1, < 3, < 10$), quan hệ bao hàm lồng nhau được thỏa mãn tuyệt đối:
$$\text{Tập 1M} \subset \text{Tập 3M} \subset \text{Tập 10M} \subset \text{Tập 30M}$$
Mọi bản ghi xuất hiện trong tập 1M đều xuất hiện trong tập 3M; mọi bản ghi trong 3M đều nằm trong 10M. Điều này đảm bảo rằng sự thay đổi độ trễ giữa các quy mô chỉ bắt nguồn từ sự mở rộng kích thước dữ liệu, chứ không bị nhiễu bởi các phần tử ngẫu nhiên mới lạ.

---

## 5. TOÀN VẸN DỮ LIỆU VÀ KHÓA MANIFEST (DATA INTEGRITY)

Để đảm bảo tính xác thực và chống giả mạo số liệu, toàn bộ dữ liệu được quản trị thông qua cơ chế khóa manifest tại `manifests/hits30m.lock.json`.

### 5.1. Bảng mã băm SHA-256 các tệp mẫu nạp chính

| Tệp dữ liệu | Số dòng | Kích thước byte | Mã băm SHA-256 xác thực |
|:---|:---:|:---:|:---|
| `sample_1m.rowbinary` | 1.000.000 | 44.000.000 | Được khóa trong `hits30m.lock.json` |
| `sample_3m.rowbinary` | 3.000.000 | 132.000.000 | Được khóa trong `hits30m.lock.json` |
| `sample_10m.rowbinary` | 10.000.000 | 440.000.000 | Được khóa trong `hits30m.lock.json` |
| `hits_0.rowbinary` | 1.000.000 | 44.000.000 | `e5bb5fc03bf6f80928a6fcfce31ee69efdb3874384b655da03b41dff722da51d` |
| `hits_1.rowbinary` | 1.000.000 | 44.000.000 | `f87ef9386c1ee0c776c123ea3900caebc3c3a4f664a78cb4be3a30a84e311a2f` |
| `hits_2.rowbinary` | 1.000.000 | 44.000.000 | `64e3be0a4f5fba5fa30a7d206f7bbab3ea0ee7bf9ff3702a0a3fe627df2fbc53` |

### 5.2. Thuật toán kiểm tra Fingerprint nhị phân
Quy trình chuyển đổi từ Parquet sang RowBinary sử dụng thuật toán kiểm định dấu vân tay dữ liệu (Fingerprinting):
1. Đọc từng khối dòng từ tệp Parquet qua engine `pyarrow`.
2. Tuần tự tuần tự hóa từng trường theo đúng thứ tự 12 cột.
3. Đồng thời tính mã băm MD5/SHA-256 tuần tự trên các cột giá trị số nguyên.
4. Đối chiếu dấu vân tay này với kết quả nạp trực tiếp qua `clickhouse-local`, khẳng định dữ liệu không bị sai lệch kiểu (type casting error) hay mất mát dữ liệu do ranh giới đệm.

---

## 6. PHÂN BỐ DỮ LIỆU VÀ CÁC THAM SỐ TRUY VẤN ĐẠI DIỆN

Dựa trên phân tích phân bố tại `manifests/hits30m.profile.json`, các giá trị lọc (literals) trong các kịch bản truy vấn $W0..W4$ được xác định cụ thể như sau:

### 6.1. Phân bố cột thời gian (`EventDate`)
- Toàn bộ dữ liệu nằm trong khoảng thời gian từ **2013-07-01 đến 2013-07-31**.
- Khoảng lọc của truy vấn $W2$ và $W3$:
  $$\text{EventDate} \in [2013-07-15, 2013-07-23)$$
- Tỷ lệ dữ liệu rơi vào khoảng 8 ngày này chiếm khoảng **47,9%** tổng số bản ghi của toàn tập dữ liệu.

### 6.2. Phân bố cột định danh website (`CounterID`)
- Cột `CounterID` có tính chất phân bố Pareto cực mạnh: một số ít website lớn chiếm phần lớn lưu lượng truy cập.
- `CounterID = 3258` được lựa chọn làm tham số lọc cho truy vấn $W1$ và $W3$:
  - Trong tập 1M: Chiếm khoảng 1.638 bản ghi (~0,16%).
  - Trong tập 30M: Chiếm đúng **49.152 bản ghi** (~0,164%).
- Độ chọn lọc cao (Selectivity = 0,16%) biến `CounterID = 3258` thành điều kiện kiểm tra lý tưởng cho khả năng cắt tỉa của chỉ mục thưa (Sparse Index).

### 6.3. Phân bố cột khu vực địa lý (`RegionID`)
- `RegionID = 225` được chọn làm tham số lọc cho truy vấn $W4$:
  - Chiếm khoảng 338.210 dòng trong tập 30M (~1,13%).
  - Do `RegionID` hoàn toàn **không nằm trong bất kỳ khóa sắp xếp nào** ($K0, K1, K2$), nó đóng vai trò biến kiểm soát độc lập (negative control) để đo lường chi phí quét đầy đủ trên bộ lọc ngoài khóa.

---

## 7. BỘ DỮ LIỆU MÔ PHỎNG CLICKSTREAM THỜI GIAN THỰC (PO CHƯƠNG 5)

Để kiểm chứng kiến trúc PoC phân tích Clickstream thời gian thực trong Chương 5, nghiên cứu xây dựng một bộ phát luồng sự kiện thương mại điện tử với các đặc tả kỹ thuật:

- **Quy mô**: **36.000.000 sự kiện**.
- **Cường độ nạp mô phỏng**: **10.000 sự kiện/giây** chia thành các micro-batch phát mỗi **500 ms** (5.000 sự kiện/lô).
- **Cấu trúc bản ghi JSONEachRow**:
  ```json
  {
    "event_time": "2026-11-26 14:30:15",
    "event_type": "view",
    "user_id": 1048576,
    "page_id": 42,
    "revenue": 0.00
  }
  ```
- **Phân loại 4 hành vi sự kiện (`event_type`)**:
  1. `view`: Xem trang sản phẩm (chiếm ~80% lưu lượng).
  2. `add_to_cart`: Thêm hàng vào giỏ (chiếm ~12% lưu lượng).
  3. `checkout`: Thanh toán đơn hàng thành công (chiếm ~6% lưu lượng, phát sinh doanh thu dương).
  4. `refund`: Hoàn trả đơn hàng / Hủy thanh toán (chiếm ~2% lưu lượng, phát sinh khoản bù trừ âm).
- **Bảng trạng thái đích**: Thu gọn 36 triệu sự kiện thô thành **60.000 bản ghi trạng thái** trong bảng `clickstream_1m_state` sử dụng động cơ `AggregatingMergeTree`, đạt tỷ lệ nén thu gọn dòng lên tới **600×**.

---

## 8. KẾT LUẬN VÀ LIÊN HỆ TÀI LIỆU

Tập dữ liệu chuẩn ClickBench 30 triệu dòng và luồng Clickstream mô phỏng 36 triệu sự kiện cung cấp một nền tảng thực nghiệm vững chắc, hoàn toàn khách quan và có thể kiểm chứng độc lập.

Để tiếp tục theo dõi quy trình thực thi và các kết quả thu được, vui lòng xem:
- [Tài liệu Bổ sung Mã nguồn](file:///D:/demo/clickhouse-mergetree-study/docs/TAI_LIEU_BO_SUNG_MA_NGUON.md)
- [Tài liệu Bổ sung Kịch bản Demo](file:///D:/demo/clickhouse-mergetree-study/docs/TAI_LIEU_BO_SUNG_KICH_BAN_DEMO.md)
- [Tài liệu Bổ sung Kết quả Thực nghiệm](file:///D:/demo/clickhouse-mergetree-study/docs/TAI_LIEU_BO_SUNG_KET_QUA_THUC_NGHIEM.md)
- [Biên bản Nghiệm thu Kỹ thuật & Kiểm định Chất lượng](file:///D:/demo/clickhouse-mergetree-study/docs/VALIDATION.md)
- [Quy chuẩn Giao thức Thực nghiệm Chuẩn hóa](file:///D:/demo/clickhouse-mergetree-study/docs/PROTOCOL_VI.md)
- [Hướng dẫn Khởi động và Tái lập Toàn bộ Nghiên cứu](file:///D:/demo/clickhouse-mergetree-study/docs/START_HERE_VI.md)
