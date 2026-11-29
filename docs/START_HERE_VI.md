# HƯỚNG DẪN KHỞI ĐỘNG VÀ TÁI LẬP TOÀN BỘ NGHIÊN CỨU

> **Học phần**: Hệ quản trị Cơ sở dữ liệu (DBMS) — INT3202  
> **Đề tài**: Nghiên cứu MergeTree trong ClickHouse: Đánh giá tác động của Sorting Keys, Index Granularity, Background Merges và so sánh với PostgreSQL  
> **Nhóm thực hiện**: INT3202_I_GROUP_8 (Hà – Tuấn – Tài)  
> **Phiên bản tài liệu**: v1.0 (Đồng bộ Báo cáo Nghiên cứu `[dbms] final 5`)

---

## 1. LỘ TRÌNH KHỞI ĐỘNG CHUẨN XÁC

Để tái lập toàn bộ quy trình nghiên cứu hoặc kiểm tra nhanh hệ thống, vui lòng thực hiện tuần tự theo các bước chuẩn hóa dưới đây:

```mermaid
flowchart LR
    A[Bước 1: Cấu hình client.xml & Môi trường] --> B[Bước 2: Chạy Unit Tests & Smoke Test]
    B --> C[Bước 3: Thẩm định 30 Shard Dữ liệu]
    C --> D[Bước 4: Tái lập Thực nghiệm E1-E3]
    D --> E[Bước 5: Chạy Thực nghiệm Mở rộng]
    E --> F[Bước 6: Khám phá Báo cáo & Demo]
```

---

## 2. BƯỚC 1: CẤU HÌNH KẾT NỐI VÀ MÔI TRƯỜNG PYTHON

### 2.1. Cấu hình xác thực an toàn `client.xml`
Tạo tệp XML cấu hình riêng tư bên ngoài repository để không làm lộ thông tin mật khẩu:
```bash
mkdir -p ~/.config/mergetree-study
cat << 'EOF' > ~/.config/mergetree-study/client.xml
<config>
    <host>127.0.0.1</host>
    <user>default</user>
    <password>YOUR_LOCAL_PASSWORD</password>
</config>
EOF
chmod 600 ~/.config/mergetree-study/client.xml

# Khai báo các biến môi trường
export CH_CONFIG="$HOME/.config/mergetree-study/client.xml"
export CH_HOST=127.0.0.1
export CH_HTTP_PORT=8123
```

### 2.2. Kích hoạt môi trường Python và cài đặt thư viện
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install duckdb numpy matplotlib
```

### 2.3. Kiểm tra kết nối tới ClickHouse Server
```bash
python3 scripts/study.py status
```
*Yêu cầu*: Lệnh trả về JSON chứa thông tin chi tiết phiên bản ClickHouse (`26.10.x`), CPU, bộ nhớ RAM và không có lỗi kết nối.

---

## 3. BƯỚC 2: CHẠY BỘ KIỂM THỬ ĐƠN VỊ VÀ SMOKE TEST

Trước khi tiến hành đo đạc với tập dữ liệu lớn, kiểm tra tính toàn vẹn của logic chương trình:

```bash
# 1. Chạy bộ Unit Tests toàn diện (12/12 tests: 5 test lõi + 7 test đối chứng PostgreSQL)
python3 -m unittest discover -s tests -v

# 2. Chạy Smoke Test tích hợp trên dữ liệu giả lập (30.000 dòng)
python3 scripts/smoke_test.py
```
*Kết quả*: Bộ unit test kiểm tra việc chia batch bảo toàn byte, kiểm tra tính lồng nhau của mẫu modulo 30, tính toàn vẹn 44 byte/dòng của schema và tính hội tụ của mô hình chi phí toán học.

---

## 4. BƯỚC 3: THẨM ĐỊNH 30 SHARD DỮ LIỆU BẰNG MANIFEST LOCK

Dữ liệu thực nghiệm 30 triệu dòng ClickBench được xác thực mã băm SHA-256 qua tệp khóa `manifests/hits30m.lock.json`:

```bash
# Kiểm tra toàn bộ 30 shard Parquet và RowBinary
python3 scripts/study.py dataset --shards 30 --lock manifests/hits30m.lock.json
```
Lệnh này đối chiếu mã băm của từng tệp dữ liệu vật lý với tệp khóa đã chốt của nhóm, đảm bảo không có hiện tượng sai lệch hoặc sửa đổi dữ liệu ngoài ý muốn.

---

## 5. BƯỚC 4: TÁI LẬP CÁC THỰC NGHIỆM CHÍNH (E1 – E2 – E3)

### 5.1. Tái lập Thực nghiệm E1 (Sorting Keys — Thành viên Hà)
```bash
# Khởi tạo run
python3 scripts/study.py init --member ha --machine laptop1 --run main01

# Xây dựng bảng trên tập 30M
python3 scripts/study.py build --member ha --machine laptop1 --run main01 --experiment keys --scale 30m

# Đo đạc truy vấn W0 đến W4
python3 scripts/study.py queries --member ha --machine laptop1 --run main01 --experiment keys --scale 30m

# Khớp mô hình hồi quy tuyến tính và dự báo
python3 scripts/study.py fit --member ha --machine laptop1 --run main01
python3 scripts/study.py forecast --member ha --machine laptop1 --run main01

# Tổng hợp số liệu và vẽ biểu đồ
python3 scripts/study.py summarize --member ha --machine laptop1 --run main01
python3 scripts/study.py plot --member ha --machine laptop1 --run main01
```

### 5.2. Tái lập Thực nghiệm E2 (Index Granularity — Thành viên Tuấn)
```bash
python3 scripts/study.py init --member tuan --machine wsl_xeon --run main01
python3 scripts/study.py build --member tuan --machine wsl_xeon --run main01 --experiment granularity --scale 30m
python3 scripts/study.py queries --member tuan --machine wsl_xeon --run main01 --experiment granularity --scale 30m
python3 scripts/study.py summarize --member tuan --machine wsl_xeon --run main01
```

### 5.3. Tái lập Thực nghiệm E3 (Batch Ingestion — Thành viên Tài)
```bash
python3 scripts/study.py init --member tai --machine laptop_i5 --run main01
python3 scripts/study.py ingest --member tai --machine laptop_i5 --run main01 --scale 30m
python3 scripts/study.py summarize --member tai --machine laptop_i5 --run main01
```

---

## 6. BƯỚC 5: CHẠY CÁC THỰC NGHIỆM CHUYÊN SÂU MỞ RỘNG

```bash
# 1. Đối chứng đa hệ quản trị: DuckDB 2.0.1 vs ClickHouse MergeTree (kèm Mann-Whitney U test)
python3 scripts/exp_duckdb_vs_clickhouse.py

# 2. Khảo sát tính năng nâng cao MergeTree: Skipping Index, Projections và External Spill
python3 scripts/exp_mergetree_features.py

# 3. Khảo sát PoC Chương 5: Streaming Micro-batch 500 ms và đo lường ReplacingMergeTree FINAL
python3 scripts/exp_ch5_compact_wide_and_final.py
```

---

## 7. BƯỚC 6: XEM BÁO CÁO VÀ CHUẨN BỊ DEMO

1. **Xem Báo cáo Trực quan (HTML Preview)**:
   Mở tệp [report/preview.html](file:///D:/demo/clickhouse-mergetree-study/report/preview.html) trực tiếp trên trình duyệt để theo dõi đầy đủ nội dung báo cáo với giao diện chuẩn mực, công thức toán học và 14 hình ảnh biểu đồ.
2. **Xem Báo cáo Khoa học Chính thức (PDF)**:
   Mở tệp [report/Nhom8_nghien cuu mergetree trong clickhouse, danh gia tac dong cua sorting keys, indexgranularity, background merges va so sanh voi posgresql_BaoCao.pdf](file:///D:/demo/clickhouse-mergetree-study/report/Nhom8_nghien%20cuu%20mergetree%20trong%20clickhouse,%20danh%20gia%20tac%20dong%20cua%20sorting%20keys,%20indexgranularity,%20background%20merges%20va%20so%20sanh%20voi%20posgresql_BaoCao.pdf) (phiên bản bảo vệ chính thức 54 trang chuẩn UET).
3. **Mã nguồn LaTeX Báo cáo**:
   Mở tệp [report/main.tex](file:///D:/demo/clickhouse-mergetree-study/report/main.tex) để biên dịch bằng XeLaTeX hoặc nén đưa lên Overleaf.
4. **Thực hành Kịch bản Demo Trực tiếp**:
   Thực hiện theo từng màn của [Tài liệu Bổ sung: Kịch bản Demo](file:///D:/demo/clickhouse-mergetree-study/docs/TAI_LIEU_BO_SUNG_KICH_BAN_DEMO.md).

---

## 8. HỆ THỐNG TÀI LIỆU LIÊN KẾT

- [Tài liệu Bổ sung Mã nguồn](file:///D:/demo/clickhouse-mergetree-study/docs/TAI_LIEU_BO_SUNG_MA_NGUON.md)
- [Tài liệu Bổ sung Dữ liệu](file:///D:/demo/clickhouse-mergetree-study/docs/TAI_LIEU_BO_SUNG_DU_LIEU.md)
- [Tài liệu Bổ sung Kịch bản Demo](file:///D:/demo/clickhouse-mergetree-study/docs/TAI_LIEU_BO_SUNG_KICH_BAN_DEMO.md)
- [Tài liệu Bổ sung Kết quả Thực nghiệm](file:///D:/demo/clickhouse-mergetree-study/docs/TAI_LIEU_BO_SUNG_KET_QUA_THUC_NGHIEM.md)
- [Biên bản Nghiệm thu Kỹ thuật](file:///D:/demo/clickhouse-mergetree-study/docs/VALIDATION.md)
- [Giao thức Thực nghiệm Chuẩn](file:///D:/demo/clickhouse-mergetree-study/docs/PROTOCOL_VI.md)
