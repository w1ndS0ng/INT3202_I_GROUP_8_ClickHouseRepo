# HƯỚNG DẪN KHỞI ĐỘNG VÀ TÁI LẬP TOÀN BỘ NGHIÊN CỨU

> **Học phần**: Hệ quản trị Cơ sở dữ liệu (DBMS) — INT3202  
> **Đề tài**: Nghiên cứu MergeTree trong ClickHouse: Đánh giá tác động của Sorting Keys, Index Granularity, Background Merges và so sánh với PostgreSQL  
> **Nhóm thực hiện**: INT3202_I_GROUP_8 (Hà – Tuấn – Tài)  
> **Phiên bản tài liệu**: v1.0 · [Báo cáo](../report/main.pdf) · [Thực nghiệm bổ sung](THUC_NGHIEM_BO_SUNG.md)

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
# Gồm DuckDB 2.0.1, NumPy và Matplotlib
python3 -m pip install -r requirements.txt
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
# 1. Chạy bộ Unit Tests toàn diện
python3 -m unittest discover -s tests -v

# 2. Chạy Smoke Test tích hợp trên dữ liệu giả lập (30.000 dòng)
# Dùng --member ha trên máy E1 và --member tai trên máy E3
python3 scripts/smoke_test.py --member tuan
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

Dùng ClickHouse `26.10.4.207` cho E1. Cấu hình `ha` chọn phiên bản này khi khởi tạo. Chạy trên máy đã chuẩn bị đủ 30 shard, với mã phiên mới cho mỗi lần đo.

```bash
export E1_RUN=main01
bash scripts/run_member.sh ha laptop1 "$E1_RUN"
python3 scripts/study.py plot --member ha --machine laptop1 --run "$E1_RUN"
```

Script dựng bảng và đo W0–W4 lần lượt trên 1M, 3M và 10M dòng. Sau bước `fit`, script dựng bảng 30M, chạy `forecast` để lưu dự báo rồi mới đo `queries` trên 30M. Hai bước cuối là `compare` và `summarize`.

### 5.2. Tái lập Thực nghiệm E2 (Index Granularity — Thành viên Tuấn)
Dùng ClickHouse `26.10.3.7` với giao thức mặc định trong `configs/protocol.json`.

```bash
python3 scripts/study.py init --member tuan --machine wsl_xeon --run main01
python3 scripts/study.py build --member tuan --machine wsl_xeon --run main01 --experiment granularity --scale 30m
python3 scripts/study.py queries --member tuan --machine wsl_xeon --run main01 --experiment granularity --scale 30m
python3 scripts/study.py summarize --member tuan --machine wsl_xeon --run main01
```

### 5.3. Tái lập Thực nghiệm E3 (Batch Ingestion — Thành viên Tài)

Dùng ClickHouse `26.10.3.7` và bật `system.part_log`. Mỗi lần gọi `scripts/run_member.sh tai` thực thi **1 đợt gồm 9 lượt nạp** (3 cỡ lô × 3 vòng xoay Latin). Để tái lập đầy đủ **3 đợt × 9 lượt = 27 lượt** như Bảng 3.9 trong báo cáo, chạy tuần tự 3 mã phiên độc lập rồi tổng hợp kết quả trên máy đã chuẩn bị dữ liệu trong `data/`:

```bash
# 1. Chạy đủ 3 đợt độc lập (tổng 27 lượt nạp 30M dòng) và hậu kiểm từng đợt
for r in main01 main02 main03; do
  bash scripts/run_member.sh tai laptop_i5 "$r"
  python3 scripts/e3_check_results.py --machine laptop_i5 --run "$r" --scale 30m
done

# 2. Tổng hợp 27 lượt (trung bình chung, SD giữa 3 đợt, trung vị và IQR theo Bảng 3.9)
python3 scripts/aggregate_e3_runs.py --machine laptop_i5 --runs main01 main02 main03 --scale 30m
```

Ở mỗi đợt, `run_member.sh` chạy `python3 scripts/audit_e3_sources.py` trước `init` để đối chiếu Parquet với RowBinary, kiểm tra dấu vân tay 30 triệu dòng và ghi `fingerprints` vào `data/manifest.json`. Sau đó `init` tự chọn `configs/protocol.e3.v2.json`, lưu bản sao manifest riêng cho đợt, rồi chạy `ingest` (9 lượt) và `summarize`. Cuối cùng, `scripts/aggregate_e3_runs.py` kiểm tra tính nhất quán giao thức, manifest và UUID bảng giữa 3 đợt, đồng thời xuất `all_27_cases.csv`, `per_run_summary.csv`, `aggregate_summary.csv` và `verification.json` vào một thư mục riêng trong `results/tai/laptop_i5/`. Nếu đã khởi tạo phiên thiếu `fingerprints`, hãy dùng mã phiên mới.

---

## 6. BƯỚC 5: CHẠY CÁC THỰC NGHIỆM CHUYÊN SÂU MỞ RỘNG

Hai script DuckDB và MergeTree dùng bảng 10M hoặc 30M của E1 trên máy `laptop1`. Biến `E1_RUN` mặc định là `main01` và phải khớp phiên E1 đã đo. Ba script đo mở rộng lưu kết quả mới vào các thư mục riêng trong `results/addons/`. Script tạo database tạm sẽ chỉ dọn database do chính lần chạy đó tạo.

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
   Sau khi tải repository, mở [report/preview.html](../report/preview.html) trong trình duyệt có hỗ trợ PDF.
2. **Xem Báo cáo Khoa học Chính thức (PDF)**:
   Đọc [report/main.pdf](../report/main.pdf) hoặc tải [slide thuyết trình](../slides/presentation.pptx).
3. **Mã nguồn LaTeX Báo cáo**:
   Mở tệp [report/main.tex](../report/main.tex) để biên dịch bằng XeLaTeX hoặc nén đưa lên Overleaf.
4. **Thực hành Kịch bản Demo Trực tiếp**:
   Thực hiện theo từng màn của [Tài liệu Bổ sung: Kịch bản Demo](TAI_LIEU_BO_SUNG_KICH_BAN_DEMO.md).

---

## 8. HỆ THỐNG TÀI LIỆU LIÊN KẾT

- [Tài liệu Bổ sung Mã nguồn](TAI_LIEU_BO_SUNG_MA_NGUON.md)
- [Tài liệu Bổ sung Dữ liệu](TAI_LIEU_BO_SUNG_DU_LIEU.md)
- [Tài liệu Bổ sung Kịch bản Demo](TAI_LIEU_BO_SUNG_KICH_BAN_DEMO.md)
- [Tài liệu Bổ sung Kết quả Thực nghiệm](TAI_LIEU_BO_SUNG_KET_QUA_THUC_NGHIEM.md)
- [Biên bản Nghiệm thu Kỹ thuật](VALIDATION.md)
- [Giao thức Thực nghiệm Chuẩn](PROTOCOL_VI.md)
