= Khai báo sử dụng công cụ trí tuệ nhân tạo <phu-luc-ai>

#if nhom.khai_bao == "" {
  can-dien[Nhóm tự khai theo quy định 1.8 của học phần: dùng công cụ nào, vào việc gì, và đã tự kiểm tra những phần nào.]
} else { nhom.khai_bao }

= Dữ liệu và phần mềm của bên thứ ba <phu-luc-du-lieu>

#bang(
  columns: (1.1fr, 1.5fr, auto), align: (left, left, left),
  dau: ([Tên], [Dùng để làm gì], [Giấy phép]),
  [Wikipedia tiếng Việt, bản 1/11/2023 @wikipedia, truy cập 23/12/2026], [Kho 100.000 văn bản. Tệp `train-00000-of-00004.parquet`, lấy theo thứ tự có sẵn], [CC BY-SA 3.0, GFDL],
  [NumPy, Numba], [Mảng số và biên dịch vòng lặp của lõi], [BSD],
  [FastAPI, Uvicorn, python-multipart], [Lớp REST], [MIT, BSD, Apache 2.0],
  [pypdf, python-docx, cryptography], [Đọc tệp PDF, DOCX và PDF mã hóa], [BSD, MIT, Apache 2.0],
  [Vue 3], [Giao diện], [MIT],
  [Be Vietnam Pro], [Phông chữ của giao diện], [SIL OFL 1.1],
  [Lucene, Pyserini, pyroaring], [Đối chứng khi đo, không có trong sản phẩm], [Apache 2.0, MIT],
  [pytest, Hypothesis, mypy, Ruff, Matplotlib], [Kiểm thử, kiểm mã, vẽ hình], [MIT, MPL 2.0, PSF],
  [pandoc, Pillow], [Dựng báo cáo], [GPL 2.0, MIT-CMU],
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
python experiments/run_case.py "sách AND NOT báo"    # đối chứng một câu hỏi bất kỳ trên cả kho
python lean/check.py                                 # dựng lại chứng minh Lean
python lean/compare.py                               # so mô hình Lean với mã Python
python docs/build.py                                 # dựng lại báo cáo
```

Cách dựng môi trường và chỉ mục Lucene nằm ở đầu tệp `experiments/lucene_baseline.py`. Các con số đếm được (độ đúng, dung lượng, số tài liệu phải chấm, chất lượng) phải trùng với báo cáo; thời gian phụ thuộc máy.

= Phân công công việc <phu-luc-phan-cong>

#bang(
  columns: (auto, auto, 1fr, auto, auto), align: (left, left, left, left, left),
  dau: ([Thành viên], [Mã sinh viên], [Phần việc được giao], [Đóng góp], [Ký tên]),
  ..nhom.thanh_vien.map(nguoi => (
    nguoi.ten, nguoi.ma_sinh_vien, if nguoi.phan_viec == "" { can-dien[nhóm điền] } else { nguoi.phan_viec },
    if nguoi.dong_gop == "" { can-dien[nhóm điền] } else { nguoi.dong_gop }, [],
  )).flatten(),
)
