# Hướng dẫn Biên dịch Báo cáo LaTeX

Thư mục này chứa toàn bộ tài liệu báo cáo nghiên cứu học thuật của nhóm, bao gồm mã nguồn LaTeX `main.tex`, bản xem trước HTML `preview.html` và bản báo cáo PDF chính thức:
- **Tệp báo cáo chính thức**: `Nhom8_nghien cuu mergetree trong clickhouse, danh gia tac dong cua sorting keys, indexgranularity, background merges va so sanh voi posgresql_BaoCao.pdf` (55 trang, 35 bảng số liệu, 15 hình và biểu đồ khoa học).
- **Định dạng chuẩn UET**: Khổ A4 (Trái 30mm, Phải 20mm, Trên 20mm, Dưới 20mm), giãn dòng 1.15.
- **Cấu trúc nội dung**: 5 chương toàn diện (Chương 1: Giới thiệu & Bối cảnh Clickstream; Chương 2: Giải phẫu Kiến trúc MergeTree; Chương 3: Thiết kế Thực nghiệm & Kết quả Đo lường ClickHouse E1–E3; Chương 4: Đánh giá Đối chứng Đa Hệ quản trị PostgreSQL & DuckDB; Chương 5: Case Study & Khuyến nghị Kiến trúc PoC 10.000 eps).

## 1. Xem trực tiếp PDF chuẩn xác trên GitHub (Tự động)

Mỗi khi push thay đổi trong `report/` lên nhánh `main` (hoặc chạy thủ công workflow **Build LaTeX Report** trong tab **Actions**), GitHub Actions sẽ tự động biên dịch `main.tex` bằng **XeLaTeX** và cập nhật file `main.pdf` lên nhánh `pdf-preview`:
- **Xem trực tiếp trên GitHub**: [`main.pdf` (nhánh `pdf-preview`)](https://github.com/w1ndS0ng/INT3202_I_GROUP_8_ClickHouseRepo/blob/pdf-preview/main.pdf)
- Đồng thời tải được file PDF từ mục **Artifacts** của từng lần chạy trong tab **Actions**.

## 2. Biên dịch trên máy cục bộ (Windows / Linux / macOS)

Yêu cầu đã cài đặt **TeX Live** hoặc **MiKTeX**. Nên sử dụng **XeLaTeX** để hiển thị đúng font Times New Roman và tiếng Việt.

Chạy các lệnh sau trong terminal tại thư mục `report/`:

```bash
xelatex main.tex
bibtex main
xelatex main.tex
xelatex main.tex
```

File PDF đầu ra là `main.pdf`.

## 3. Biên dịch trên Overleaf

1. Nén toàn bộ thư mục `report/` thành file ZIP.
2. Truy cập [Overleaf](https://www.overleaf.com) > **New Project** > **Upload Project** và tải file ZIP lên.
3. Trong menu Overleaf góc trái trên: **Menu > Compiler**, chọn **XeLaTeX**.
4. Nhấn **Recompile** để xem trước và tải PDF.

## 4. Tự động xuất số liệu từ Python vào Báo cáo

Trước khi biên dịch báo cáo, bạn có thể chạy lệnh sau để tự động trích xuất các bảng thực nghiệm (`.tex`) từ dữ liệu benchmark:

```bash
python scripts/study.py export-latex --member ha --machine laptop1 --run main01
```

Lệnh trên sẽ tự động cập nhật các bảng số liệu trong `report/tables/`, giúp số liệu trong báo cáo luôn đồng bộ tuyệt đối với kết quả thực nghiệm.
