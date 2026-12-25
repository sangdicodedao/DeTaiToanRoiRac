#import "mau.typ": *

#counter(heading).update(0)
#set heading(numbering: "A.1", supplement: [phụ lục])
#show heading.where(level: 1): set heading(supplement: [phụ lục])

= Khai báo sử dụng công cụ AI <phu-luc-ai>

#text(fill: rgb("#b00020"))[\[Nhóm điền\]]

= Dữ liệu và phần mềm của bên thứ ba <phu-luc-du-lieu>

#bang(
  columns: (1.1fr, 1.5fr, auto), align: (left, left, left),
  dau: ([Tên], [Dùng để làm gì], [Giấy phép]),
  [Wikipedia tiếng Việt, bản 1/11/2023 @wikipedia, truy cập 23/12/2026], [Kho 100 000 văn bản. Tệp `train-00000-of-00004.parquet`, lấy theo thứ tự có sẵn], [CC BY-SA 3.0, GFDL],
  [NumPy, Numba], [Mảng số và biên dịch vòng lặp của lõi], [BSD],
  [FastAPI, Uvicorn, python-multipart], [Lớp REST], [MIT, BSD, Apache 2.0],
  [pypdf, python-docx, cryptography], [Đọc tệp PDF, DOCX và PDF mã hóa], [BSD, MIT, Apache 2.0],
  [Vue 3], [Giao diện], [MIT],
  [Be Vietnam Pro], [Phông chữ của giao diện], [SIL OFL 1.1],
  [Lucene, Pyserini, pyroaring], [Đối chứng khi đo, không có trong sản phẩm], [Apache 2.0, MIT],
  [pytest, Hypothesis, mypy, Ruff, Matplotlib, Typst], [Kiểm thử, kiểm mã, vẽ hình, dựng báo cáo], [MIT, MPL 2.0, PSF, Apache 2.0],
)

Các tài liệu trong `visearch/samples/` được soạn riêng cho dự án, nội dung hư cấu, không chép từ nguồn nào.

= Chạy lại thực nghiệm <phu-luc-chay-lai>

Cần Python 3.12 trở lên và khoảng 3 GB đĩa trống.

```
python run.py                                        # mở ứng dụng với kho trống
pip install -r requirements-dev.txt -c constraints.txt
pytest -n 2                                          # toàn bộ kiểm thử
python experiments/run_all.py                        # tải dữ liệu, chạy E1–E13, vẽ hình
python experiments/run_all.py --only lucene known_item --lucene-python … --lucene-index …
python lean/check.py                                 # dựng lại chứng minh Lean
python lean/compare.py                               # so mô hình Lean với mã Python
python docs/build.py                                 # dựng lại báo cáo này và slide
```

Cách dựng môi trường và chỉ mục Lucene nằm ở đầu tệp `experiments/lucene_baseline.py`. Các con số đếm được (độ đúng, dung lượng, số tài liệu phải chấm, chất lượng) phải trùng với báo cáo; thời gian phụ thuộc máy.

= Phân công công việc <phu-luc-phan-cong>

#bang(
  columns: (1fr, 1.6fr, auto, auto), align: (left, left, left, left),
  dau: ([Thành viên], [Phần việc], [Đóng góp], [Ký tên]),
  ..range(4).map(_ => (table.hline(stroke: 0.4pt + luma(170)), v(1.3em), [], [], [])).flatten().slice(1),
)
