# Tái lập phép đo bổ sung của Nhóm 8

[Nhật ký gốc](../artifacts/addons/README.md) · [Báo cáo](../report/main.pdf) · [Quy trình E1–E3](START_HERE_VI.md)

Các lệnh chạy từ thư mục gốc trên Linux hoặc WSL2 bằng người dùng thường. Máy tham chiếu dùng Python 3.14.4, tám CPU logic, ClickHouse 26.10.3.7 và giới hạn 4 GB cho máy chủ ClickHouse tạm. Cần có `clickhouse` và `clickhouse-local` trên PATH. Mỗi script tự tạo dịch vụ cục bộ, sử dụng thư mục tạm và từ chối ghi đè tệp kết quả.

## Chuẩn bị môi trường riêng

```bash
python3 -m venv .venv-supplement
source .venv-supplement/bin/activate
python -m pip install -r requirements-supplement.txt
mkdir -p results
OUT=$(mktemp -d results/uet.XXXXXX)
echo "$OUT"
```

Tệp [requirements-supplement.txt](../requirements-supplement.txt) khóa các gói Python của đợt đo. Chạy các lệnh trong cùng phiên shell để giữ biến `OUT`. Các chế độ `columns`, `stream`, `windows` và `paced` sinh dữ liệu tại chỗ và chỉ cần Python cùng ClickHouse. Chạy tuần tự để hạn chế cạnh tranh tài nguyên.

## Dữ liệu mô phỏng và tải đọc

```bash
python scripts/exp_uet_supplement.py columns "$OUT/columns.json"
python scripts/exp_uet_supplement.py stream  "$OUT/stream.json"
python scripts/exp_uet_supplement.py windows "$OUT/windows.json"
python scripts/exp_uet_supplement.py paced   "$OUT/paced.json"
```

[Script đo](../scripts/exp_uet_supplement.py) tạo 15 triệu lượt xem lịch sử cho mỗi cửa sổ tải. Có 16 kết nối và 30 lô ghi trong 15 giây. Với `windows`, mỗi kết nối gửi yêu cầu mới ngay khi nhận phản hồi. Với `paced`, các kết nối đồng loạt gửi sau 125 ms, rồi lặp lại mỗi 250 ms. Mức 64 QPS chỉ áp dụng cho chế độ định kỳ.

## Dữ liệu ClickBench và DuckDB

Chỉ chế độ `core` cần DuckDB và 30 tệp RowBinary. Nếu đã có dữ liệu tại `~/mergetree-study-data/`, có thể bỏ qua bước chuẩn bị. Nếu thiếu, lệnh đầu sẽ tải các tệp Parquet công khai và kiểm tra mã băm theo [manifest](../chapter-3/3.2.1/results/ver1_shared_manifest/hits30m.lock_ver1.json). Cần đủ dung lượng cho dữ liệu tải về và các bảng tạm.

```bash
python scripts/study.py dataset --shards 30 --data "$HOME/mergetree-study-data" \
  --lock chapter-3/3.2.1/results/ver1_shared_manifest/hits30m.lock_ver1.json
python scripts/exp_uet_supplement.py core "$OUT/core.json"
```

Kiểm tra 12 lần dựng bảng đều có 30 triệu dòng và hai tổng kiểm tra giống nhau. Với phép đo spill, mã 241 biểu thị trường hợp truy vấn vượt giới hạn bộ nhớ. Đối chiếu từng lượt trong `spill` trước khi tổng hợp.

## Từ giao dịch PostgreSQL đến Chrome

[Script CDC](../scripts/exp_uet_cdc.py) dùng PostgreSQL 18.3 với `test_decoding`, Apache Kafka 4.2.2, Java 25 và Chrome 155 ở `/usr/bin/google-chrome`. Cài các chương trình này riêng với gói Python. Đặt `KAFKA_HOME` trỏ tới thư mục Kafka đã giải nén có `libs/`. Đưa `java`, `initdb` và `pg_ctl` vào PATH.

```bash
test -d "$KAFKA_HOME/libs" && test -x /usr/bin/google-chrome
command -v java initdb pg_ctl clickhouse
python scripts/exp_uet_cdc.py "$OUT/cdc.json"
```

Script đọc WAL bằng logical decoding, gửi mỗi lô qua một broker Kafka và đợi Chrome xác nhận cập nhật trang. Đợt tham chiếu ghi nhận 30 lô, 150.000 giao dịch và tổng ròng 13.200.000 đơn vị tiền. Đây là phép đo với một trình duyệt headless trên cùng máy. Debezium thuộc kiến trúc đề xuất.

## Đọc kết quả

So sánh tệp trong `$OUT` với [sáu tệp đã công bố](../artifacts/addons/README.md). Ưu tiên kiểm tra số dòng, tổng kiểm tra, số lô, phạm vi thời gian và chế độ tải. Độ trễ thay đổi theo CPU, bộ nhớ, tải nền và phiên bản phần mềm.
