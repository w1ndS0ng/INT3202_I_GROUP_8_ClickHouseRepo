# Báo cáo cuối kỳ INT3202_I của Nhóm 8

[Đọc bản nộp PDF](main.pdf) · [Mã nguồn XeLaTeX](main.tex) · [Slide](../slides/presentation.pptx) · [Kết quả thực nghiệm](../artifacts/addons/README.md)

Bản nộp gồm 58 trang, 38 bảng, 17 hình và 48 tài liệu tham khảo. Thư mục này có 16 ảnh minh họa, logo UET và một sơ đồ vẽ trực tiếp bằng TikZ trong `main.tex`. Danh mục tài liệu tham khảo được khai báo trong tệp TeX. `references.bib` và `tables/` phục vụ quy trình cũ.

## Xem và biên dịch

Trên GitHub, mở [main.pdf](main.pdf). Sau khi tải repository, có thể mở [preview.html](preview.html) để xem cùng tệp PDF trong trình duyệt. Hai tệp phải nằm cạnh nhau.

Dùng XeLaTeX với bộ gói tiếng Việt, TikZ và các gói khai báo ở đầu `main.tex`. Bản nộp dùng Times New Roman và Consolas. Máy thiếu các phông này sẽ dùng TeX Gyre Termes và TeX Gyre Cursor nên vị trí ngắt trang có thể khác.

Chạy từ thư mục gốc trên Linux hoặc WSL2. Lệnh dưới đây ghi bản dựng vào thư mục riêng để giữ nguyên PDF đã đối chiếu.

```bash
mkdir -p results/latex
cd report
for i in 1 2 3; do
  xelatex -no-shell-escape -interaction=nonstopmode -halt-on-error -file-line-error -output-directory=../results/latex main.tex || exit 1
done
```

Trên Overleaf, tải lên `main.tex` và các ảnh PNG ở cùng cấp, chọn XeLaTeX rồi biên dịch. Không cần BibTeX.

## Phiên bản

- [Bản xem trước GitHub](https://github.com/w1ndS0ng/INT3202_I_GROUP_8_ClickHouseRepo/blob/pdf-preview/main.pdf) do workflow [Build LaTeX Report](../.github/workflows/build-latex.yml) cập nhật sau khi kiểm tra biên dịch. Khi thay cả nguồn và bản nộp trong cùng commit, workflow ưu tiên PDF đã đối chiếu để giữ đúng phông chữ và ngắt trang.
- [Bản lưu 55 trang](archive/report-55p.pdf) dành cho việc đối chiếu lịch sử.
- [Bộ slide](../slides/presentation.pptx) gồm 24 trang chiếu từ bản xuất Canva tháng 11. Phép đo tải định kỳ và CDC ngày 14/12/2026 nằm ở mục 5.4 của báo cáo.
