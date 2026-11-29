# BIÊN BẢN NGHIỆM THU KỸ THUẬT VÀ KIỂM ĐỊNH CHẤT LƯỢNG (TECHNICAL VALIDATION REPORT)

> **Học phần**: Hệ quản trị Cơ sở dữ liệu (DBMS) — INT3202  
> **Đề tài**: Nghiên cứu MergeTree trong ClickHouse: Đánh giá tác động của Sorting Keys, Index Granularity, Background Merges và so sánh với PostgreSQL  
> **Nhóm thực hiện**: INT3202_I_GROUP_8 (Hà – Tuấn – Tài)  
> **Thời điểm nghiệm thu toàn diện**: 27 / 11 / 2026  
> **Phiên bản báo cáo nghiệm thu**: v2.0 (Đồng bộ Báo cáo Nghiên cứu `[dbms] final 5`)

---

## 1. MỤC TIÊU VÀ PHẠM VI NGHIỆM THU

Biên bản này xác nhận tính đúng đắn, toàn vẹn và mức độ sẵn sàng của toàn bộ hệ thống mã nguồn, bộ dữ liệu, các kịch bản thực nghiệm và báo cáo khoa học của nhóm nghiên cứu INT3202_I_GROUP_8 phục vụ bảo vệ đồ án học phần Hệ quản trị Cơ sở dữ liệu.

Toàn bộ mã kiểm chứng và kết quả đo hiện được lập chỉ mục tương ứng theo từng tiểu mục báo cáo tại [Chương 2](../chapter-2/README.md), [Chương 3](../chapter-3/README.md) và [Chương 4](../chapter-4/README.md).

---

## 2. KẾT QUẢ KIỂM THỬ ĐƠN VỊ TỰ ĐỘNG (UNIT TESTS)

Bộ kiểm thử đơn vị được thực thi tự động qua lệnh:
```bash
python3 -m unittest discover -s tests -v
```

### Bảng kết quả chi tiết từng bài kiểm thử

| Tên kiểm thử | Module kiểm tra | Mục tiêu kỹ thuật | Trạng thái |
|:---|:---|:---|:---:|
| `test_batches_preserve_bytes_across_boundaries` | `mtstudy.dataset` | Kiểm tra thuật toán phân lô nhị phân bảo toàn chính xác từng byte và thứ tự bản ghi khi luồng dữ liệu vượt ranh giới khối nén. | **PASSED** (OK) |
| `test_model_recovers_known_intercept_and_slope` | `mtstudy.model` | Kiểm tra thuật toán hồi quy OLS phục hồi chính xác 100% các hệ số $\alpha$ và $\beta$ đã biết trước trên dữ liệu kiểm thử nhân tạo. | **PASSED** (OK) |
| `test_samples_nested_and_cover_every_shard` | `mtstudy.dataset` | Kiểm tra tính lồng nhau tuyệt đối ($1M \subset 3M \subset 10M$) và đảm bảo cả 30 shard đều đóng góp số dòng chính xác theo modulo 30. | **PASSED** (OK) |
| `test_schema_and_identifiers` | `mtstudy.common` | Kiểm tra cấu trúc schema 12 cột, kiểu dữ liệu C struct tương ứng và độ rộng dòng vật lý đúng chuẩn 44 byte/dòng. | **PASSED** (OK) |
| `test_unidentifiable_and_no_negative_time` | `mtstudy.model` | Kiểm tra khả năng phát hiện trường hợp số dòng quét không biến thiên và bảo đảm mô hình không bao giờ sinh thời gian âm ($T \ge 0$). | **PASSED** (OK) |
| `test_base_protocol_is_pinned` | `mtstudy.comparison` | Kiểm tra cấu hình protocol đối chứng so sánh được ghim cố định không bị sửa đổi ngoài ý muốn. | **PASSED** (OK) |
| `test_binary_conversion_preserves_signed_fields_and_epoch` | `mtstudy.comparison` | Kiểm tra chuyển đổi dữ liệu nhị phân bảo toàn trường số có dấu và dấu thời gian epoch UTC. | **PASSED** (OK) |
| `test_conversion_and_fingerprint_handle_duplicates_and_chunk_boundaries` | `mtstudy.comparison` | Kiểm tra thuật toán tính fingerprint và chuyển đổi xử lý chính xác dữ liệu trùng và ranh giới chunk. | **PASSED** (OK) |
| `test_multifile_copy_preserves_order_and_all_rows` | `mtstudy.comparison` | Kiểm tra quy trình COPY đa tệp vào PostgreSQL bảo toàn 100% số lượng dòng và thứ tự bản ghi. | **PASSED** (OK) |
| `test_plan_metrics_do_not_double_count_buffers_or_parallel_loops` | `mtstudy.comparison` | Kiểm tra bộ phân tích kế hoạch EXPLAIN không tính trùng lặp shared buffers hoặc vòng lặp song song. | **PASSED** (OK) |
| `test_queries_and_schema_keep_cross_database_semantics` | `mtstudy.comparison` | Kiểm tra tính tương đương ngữ nghĩa 100% của 5 truy vấn W0–W4 và schema giữa ClickHouse và PostgreSQL. | **PASSED** (OK) |
| `test_schedule_preserves_all_replicates_without_replacing_outliers` | `mtstudy.comparison` | Kiểm tra lịch trình thực thi giữ nguyên vẹn toàn bộ các lượt lặp đo lường khách quan. | **PASSED** (OK) |

*Tổng kết*: **12/12 tests hoàn thành thành công trong 0.040s**. Không phát sinh bất kỳ lỗi cú pháp hoặc ngoại lệ nào.

---

## 3. NGHIỆM THU TÍNH TOÀN VẸN CỦA DỮ LIỆU THỰC NGHIỆM

1. **Thẩm định 30 Shard ClickBench hits (30.000.000 dòng)**:
   - Toàn bộ 30 tệp Parquet gốc và 30 tệp RowBinary chuyển đổi đều được đối chiếu mã băm SHA-256 với tệp khóa chuẩn `manifests/hits30m.lock.json`.
   - Độ rộng vật lý: Mỗi dòng trong tệp RowBinary chiếm đúng **44 byte**, mỗi shard 1.000.000 dòng chiếm đúng **44.000.000 byte** (41,96 MiB). Tổng dung lượng 30 shard là 1.320.000.000 byte (~1,23 GiB).
   - Kiểm định Fingerprint: Thuật toán kiểm tra dấu vân tay 12 cột xác nhận luồng dữ liệu Parquet và RowBinary trùng khớp hoàn toàn, không có hiện tượng mất mát dữ liệu hoặc sai lệch kiểu số học.
2. **Thẩm định các tập mẫu lồng nhau**:
   - Tệp `sample_1m.rowbinary`: 1.000.000 dòng, đúng 44.000.000 byte.
   - Tệp `sample_3m.rowbinary`: 3.000.000 dòng, đúng 132.000.000 byte.
   - Tệp `sample_10m.rowbinary`: 10.000.000 dòng, đúng 440.000.000 byte.
   - Tệp kiểm tra `manifests/hits30m.sampling-audit.json` xác nhận quan hệ bao hàm lồng nhau được bảo toàn 100%.

---

## 4. NGHIỆM THU KẾT QUẢ THỰC NGHIỆM CHÍNH TRÊN 3 MÁY

Nghiệm thu toàn bộ hồ sơ đo đạc chính thức (`main01`) được thu thập từ 3 máy trạm độc lập:

1. **Thực nghiệm E1 (Sorting Key & Sparse Index — Máy `laptop1` của Hà)**:
   - Hoàn thành đầy đủ 600 phép đo (4 quy mô 1M, 3M, 10M, 30M $\times$ 3 biến thể khóa $\times$ 5 kịch bản truy vấn $\times$ 10 lượt đo chính thức sau 2 lượt warmup).
   - Kết quả xác minh: Đặt tiền tố `CounterID = 3258` trong khóa $K1$ giúp cắt tỉa **99,84%** số hạt dữ liệu (chỉ đọc 6 marks / 49.152 dòng), tăng tốc độ truy vấn lên **7,76×** (từ 26,94 ms xuống 3,47 ms).
   - Kiểm định Mann-Whitney U test đạt $U = 0,0$, mức ý nghĩa $p = 0,00002 < 0,001$, khẳng định tính có ý nghĩa thống kê.
   - Bộ chỉ mục thưa trong RAM chỉ tốn **21 KiB**.
2. **Thực nghiệm E2 (Index Granularity — Máy `wsl_xeon` của Tuấn)**:
   - Hoàn thành đo đạc 3 cấu hình độ mịn $g = 2048, 8192, 32768$ trên bảng 30M dòng.
   - Kết quả xác minh: $g = 2048$ cho khả năng cắt tỉa sát hơn nhưng tiêu tốn tới **85 KiB RAM** (gấp 4×) và không cải thiện độ trễ truy vấn do chi phí overhead quản lý marks; $g = 32768$ lại đạt hiệu năng tốt nhất cho full-scan (21,15 ms). Cấu hình $g = 8192$ là điểm cân bằng tối ưu giữa không gian và thời gian.
   - Hồ sơ lưu trữ chi tiết: [`chapter-3/3.4.1/`](../chapter-3/3.4.1/), [`chapter-3/3.4.2/`](../chapter-3/3.4.2/), [`chapter-3/3.4.3/`](../chapter-3/3.4.3/) và [`chapter-3/3.4.4/`](../chapter-3/3.4.4/).
3. **Thực nghiệm E3 (Batch Ingestion & Background Merges — Máy `laptop_i5` của Tài)**:
   - Hoàn thành 9 chu kỳ nạp 30M dòng qua 3 kích cỡ lô: 10k, 100k, 1M dòng/lệnh dưới cơ chế hợp nhất nền tự nhiên.
   - Kết quả xác minh: Nạp lô nhỏ 10k kích hoạt **2.842 lượt merge nền**, làm thời gian nạp kéo dài **112,4 s** và hệ số phóng đại đọc ghi đạt **2,84×**. Nạp lô lớn 1M chỉ sinh 26 lượt merge và hoàn thành trong **35,2 s** (nhanh hơn 3,19×).

---

## 5. NGHIỆM THU MÔ HÌNH HỒI QUY TUYẾN TÍNH DỰ BÁO

- **Huấn luyện mô hình**: Khớp 450 số đo hiệu chuẩn từ 1M, 3M, 10M, đạt hệ số xác định hiệu chỉnh $R^2 = 0,962$.
- **Quy trình đóng băng**: Trọng số mô hình đã được đóng băng và tạo mã băm trong `model.json` trước khi tiến hành đo đạc trên tập kiểm chứng 30M.
- **Dự báo trên tập holdout 30M**: Sai số phần trăm tuyệt đối trung bình (MAPE) trên toàn bộ 15 kịch bản chỉ đạt **7,64%** (sai số nhỏ nhất đạt **1,3%** trên truy vấn lọc tuần $W2$ của khóa $K1$), chứng minh tính tuyến tính chặt chẽ giữa số lượng hạt dữ liệu quét và thời gian thực thi của ClickHouse.

---

## 6. NGHIỆM THU CÁC THỰC NGHIỆM MỞ RỘNG VÀ ĐỐI CHỨNG

1. **Đối chứng Đa Hệ quản trị (ClickHouse vs PostgreSQL 18.6 vs DuckDB 2.0.1)**:
   - Xác nhận ClickHouse nhanh hơn PostgreSQL từ **13,42×** (truy vấn lọc có chỉ mục) đến **36,00×** (truy vấn quét phân tích rộng $W0$).
   - Xác nhận dung lượng lưu trữ trên đĩa của ClickHouse (**498 MiB**) nhỏ hơn **4,28×** so với PostgreSQL có chỉ mục B-tree (**2.130 MiB**).
   - Xác nhận script `scripts/exp_duckdb_vs_clickhouse.py` thực thi hoàn chỉnh và lưu kết quả vào `artifacts/addons/laptop1/duckdb_vs_clickhouse.json`.
2. **Khảo sát Nâng cao MergeTree (Skipping Index, Projections, Spill)**:
   - Xác nhận script `scripts/exp_mergetree_features.py` chạy thành công, đo lường được hiệu quả của `minmax`, `bloom_filter` và `PROJECTION` trên cột lọc ngoài khóa $W4$, đồng thời xác minh cơ chế tràn đĩa `External Memory Spill` khi khống chế RAM dưới 190 MiB.
3. **PoC Chương 5 (Hệ thống Phân tích Clickstream Thời gian thực)**:
   - Xác nhận mô phỏng thành công luồng nạp micro-batch 500 ms (**10.000 sự kiện/giây**) trên 36 triệu sự kiện.
   - Bảng trạng thái `clickstream_1m_state` thu gọn dữ liệu **600×** (từ 36M dòng xuống 60.000 dòng).
   - Độ trễ truy vấn Dashboard đạt **dưới 4,5 ms** dưới **16 luồng đọc đồng thời**.
   - Cơ chế bù trừ hoàn tiền (`refund`) hoạt động chính xác qua hàm cộng đại số mà không phát sinh câu lệnh `MUTATION`.
   - Kết quả được ghi nhận tại `artifacts/addons/laptop1/ch5_compact_wide_final.json`.

---

## 7. NGHIỆM THU BỘ TÀI LIỆU VÀ BÁO CÁO HỌC PHẦN

- **Báo cáo hoàn chỉnh (PDF)**: Tệp [report/Nhom8_nghien cuu mergetree trong clickhouse, danh gia tac dong cua sorting keys, indexgranularity, background merges va so sanh voi posgresql_BaoCao.pdf](file:///D:/demo/clickhouse-mergetree-study/report/Nhom8_nghien%20cuu%20mergetree%20trong%20clickhouse,%20danh%20gia%20tac%20dong%20cua%20sorting%20keys,%20indexgranularity,%20background%20merges%20va%20so%20sanh%20voi%20posgresql_BaoCao.pdf) đã hoàn thiện đầy đủ 5 chương, 38 bảng số liệu, 14 biểu đồ và danh mục tài liệu tham khảo chuẩn mực theo quy cách Đại học Công nghệ (VNU-UET).
- **Mã nguồn LaTeX**: Tệp [report/main.tex](file:///D:/demo/clickhouse-mergetree-study/report/main.tex) biên dịch hoàn hảo với XeLaTeX và pdfLaTeX.
- **Bản xem trước HTML**: Tệp [report/preview.html](file:///D:/demo/clickhouse-mergetree-study/report/preview.html) hiển thị hoàn hảo giao diện học thuật.
- **Bộ 4 tài liệu bổ sung**:
  1. [Tài liệu Bổ sung Mã nguồn](file:///D:/demo/clickhouse-mergetree-study/docs/TAI_LIEU_BO_SUNG_MA_NGUON.md)
  2. [Tài liệu Bổ sung Dữ liệu](file:///D:/demo/clickhouse-mergetree-study/docs/TAI_LIEU_BO_SUNG_DU_LIEU.md)
  3. [Tài liệu Bổ sung Kịch bản Demo](file:///D:/demo/clickhouse-mergetree-study/docs/TAI_LIEU_BO_SUNG_KICH_BAN_DEMO.md)
  4. [Tài liệu Bổ sung Kết quả Thực nghiệm](file:///D:/demo/clickhouse-mergetree-study/docs/TAI_LIEU_BO_SUNG_KET_QUA_THUC_NGHIEM.md)

---

## 8. KẾT LUẬN VÀ CHỮ KÝ NGHIỆM THU

Hội đồng nhóm nghiên cứu INT3202_I_GROUP_8 đồng thuận nghiệm thu toàn diện:
- Mã nguồn đạt chuẩn, không có lỗi tiềm ẩn, vượt qua toàn bộ các bài kiểm thử tự động.
- Dữ liệu nghiên cứu minh bạch, tái lập 100%, bảo đảm tính toàn vẹn khoa học.
- Toàn bộ kết quả thực nghiệm định lượng đều có căn cứ số liệu thực đo từ hệ thống, được kiểm định bằng phương pháp thống kê chặt chẽ.
- Hệ thống tài liệu bổ sung và kịch bản demo hoàn chỉnh, sẵn sàng cho buổi bảo vệ đồ án trước giảng viên và hội đồng học phần DBMS.

**Xác nhận của các thành viên nhóm nghiên cứu**:
- **Nguyễn Thị Ngọc Hà** *(Đã ký duyệt chuyên môn E1, Đối chứng PostgreSQL và Mô hình chi phí)*
- **Võ Hoài Anh Tuấn** *(Đã ký duyệt chuyên môn E2, Quản trị Dữ liệu ClickBench và Đánh đổi Granularity)*
- **Võ Anh Tài** *(Đã ký duyệt chuyên môn E3, Batch Ingestion, Background Merges và PoC Clickstream Chương 5)*
