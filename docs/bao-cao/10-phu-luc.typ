#let dung = ket-qua("correctness")
#let tre = ket-qua("latency")
#let lu = ket-qua("lucene")
#let ca = ket-qua("tests")
#let db = ket-qua("mutation")
#let hoi = ket-qua("questions").sets

= Hướng dẫn sử dụng <phu-luc-huong-dan>

*Dùng ngay trên web.* Mở #link("https://sangdicodedao.github.io/DeTaiToanRoiRac/"), không cần cài. Kho đã có sẵn 100.000 bài Wikipedia; tệp thêm vào chỉ nằm trong trình duyệt của người dùng.

*Cài trên máy.* Cần Python 3.12 trở lên. Lần đầu phải có Internet để tải các gói; các lần sau chạy ngay và tự mở trình duyệt.

```
git clone https://github.com/sangdicodedao/DeTaiToanRoiRac.git
cd DeTaiToanRoiRac
python run.py
```

Trên Windows có thể nhấp đúp `run.bat`. Người quen Docker thì chạy `docker compose up --build` rồi mở `http://localhost:8000`.

*Bốn trang.* _Tìm kiếm:_ gõ câu hỏi; bấm tên bài để đọc tại chỗ khớp, bấm "Vì sao" để xem cách tính điểm, mở "Ghép điều kiện" nếu không quen viết toán tử, mở "Tùy chọn" để chọn công thức điểm và mức chịu lỗi. _Tài liệu:_ kéo thả tệp PDF, DOCX, TXT để nạp; lọc, xem và xóa. _Đánh giá:_ thêm truy vấn, gán nhãn 0, 1, 2 cho từng tài liệu, xem các chỉ số. _Quản trị:_ xem dung lượng, thời gian truy vấn và gộp các đoạn chỉ mục.

#figure(
  caption: [Cách viết truy vấn.],
  bang(
    columns: (1fr, 1.2fr), align: (left, left),
    dau: ([Muốn tìm], [Gõ]),
    [Bài sát nhất với vài từ, có dấu hay không đều được], [`lịch sử việt nam` hoặc `lich su viet nam`],
    [Đúng một cụm từ], [`"phòng đọc"`],
    [Bài có cả hai từ], [`thư AND viện`],
    [Một trong hai từ, trừ một cụm từ], [`(sách OR báo) AND NOT "nghỉ lễ"`],
    [Từ không chắc chính tả, cho sai một hoặc hai chữ], [`kiễm~1`, `kiễm~2`],
    [Từ chỉ nhớ một phần, đứng riêng hay trong cụm từ], [`*egger`, `th*ng`, `"đại h* quốc gia"`],
  ),
) <bang-cu-phap>

= Phân công công việc <phu-luc-phan-cong>

#bang(
  columns: (auto, auto, 1fr, auto, auto), align: (left, left, left, left, left),
  dau: ([Thành viên], [Mã SV], [Phần việc được giao], [Đóng góp], [Ký tên]),
  ..nhom.thanh_vien.map(nguoi => (
    nguoi.ten, nguoi.ma_sinh_vien, if nguoi.phan_viec == "" { can-dien[nhóm điền] } else { nguoi.phan_viec },
    if nguoi.dong_gop == "" { can-dien[nhóm điền] } else { nguoi.dong_gop }, [],
  )).flatten(),
)

= Khai báo sử dụng công cụ trí tuệ nhân tạo <phu-luc-ai>

#if nhom.khai_bao == "" {
  can-dien[Nhóm tự khai theo quy định 1.8 của học phần: dùng công cụ nào, vào việc gì, và đã tự kiểm tra những phần nào.]
} else { nhom.khai_bao }

= Đối chiếu với yêu cầu của đề tài <doi-chieu>

#figure(
  caption: [Từng yêu cầu, kết quả và nơi kiểm chứng. Mục chưa xong được ghi rõ.],
  bang(
    columns: (auto, 2fr, 1fr), align: (left, left, left),
    dau: ([Mã], [Kết quả], [Bằng chứng]),
    [F1–F6], [Đủ sáu chức năng, có đo ích lợi của từng tính năng], [@giao-dien, E13],
    [T1–T6], [Đủ sáu bài toán, mỗi bài có chứng minh và độ phức tạp], [@thuat-toan],
    [N1], [#so(dung.documents) văn bản Wikipedia thật, có giấy phép], [@phu-luc-du-lieu],
    [N2], [Boole #so(dung.boolean.equal)/#so(dung.boolean.queries)\; WAND #so(dung.ranked.bm25.wand_equals_exhaustive)/#so(dung.ranked.bm25.queries) trùng vét cạn], [`correctness.json`],
    [N3], [Trung vị Boole #so(tre.library.at("Boole, 10 kết quả đầu").median) ms; top-10 #so(tre.library.at("xếp hạng BM25").median) ms, p95 #so(tre.library.at("xếp hạng BM25").p95) ms. So với Lucene: #so(lu.slower_than_pyserini) lần về thời gian, #so(lu.size_ratio) lần về dung lượng], [E3, E6, E8],
    [N4], if co-nhan {
      let cl = ket-qua("quality")
      [#so(cl.n_topics) truy vấn có nhãn của hai người, kappa #kappa-nguoi(cl)\; nDCG\@10 trừ của Lucene: #so(cl.ndcg_minus_lucene.mean, le: 3)]
    } else [*Chưa xong:* #so(ket-qua("pool").topics) truy vấn, danh sách tài liệu và công cụ tính đã sẵn sàng, còn chờ hai người gán nhãn. Trên #so(hoi.XQuAD.questions + hoi.MKQA.questions) câu hỏi có sẵn đáp án thì không kém Lucene], [@chat-luong, E16],
    [M1–M3], [Phát biểu hình thức, tính đúng, thời gian và bộ nhớ trong trường hợp xấu nhất], [@mo-hinh, @thuat-toan],
    [M4, M5, M7], [Top-$k$ chính xác; thứ tự giao tham lam cách tối ưu trung bình #phan-tram(ket-qua("order").ratio_to_best.trộn.at("tham lam").mean - 1)\; ba loại khẳng định; cận dưới và độ khó], [E14, @bang-m5, Mệnh đề 1.5, 3.4, 4.4],
    [M6], [43 định lý trong Lean 4, phủ cả T1–T6, không `sorry`, có kiểm tiên đề], [@lean],
    [R1, R2], [Lõi chỉ dùng NumPy và Numba; ba lớp tách rời], [@kien-truc],
    [R3], [Phủ #phan-tram(ca.core_branches.covered / ca.core_branches.branches) nhánh của lõi; kiểm thử thuộc tính và đột biến], [@kiem-thu],
    [R4, R7], [Chạy bằng một lệnh, có Docker và bản trực tuyến; một tập lệnh chạy lại mọi thí nghiệm], [`README.md`, @phu-luc-chay-lai],
    [R5, R6], [Ghi nguồn, giấy phép, ngày truy cập; dữ liệu sai được báo riêng, kết quả kèm lời giải thích], [@phu-luc-du-lieu, @bang-dau-vao-sai],
    [R8], [Đo lặp, tứ phân vị, cấu hình máy, profiler, hai vòng tối ưu có số trước và sau], [E7],
    [Mở rộng], [Chỉ mục FM: chứng minh, cài đặt, đo và đưa vào ứng dụng. Xếp hạng lai với vectơ: đã thử và đo, không dùng], [@mau-fm, E15, E17],
    [R9], [GitHub Actions đạt cả tám việc. *Chưa có* pull request nào được thành viên khác duyệt], [`ci.yml`, trang Actions],
  ),
) <bang-doi-chieu>

= Dữ liệu và phần mềm của bên thứ ba <phu-luc-du-lieu>

#bang(
  columns: (1fr, 1.45fr, auto), align: (left, left, left),
  dau: ([Tên], [Dùng để làm gì], [Giấy phép]),
  [Wikipedia tiếng Việt @wikipedia, bản 1/11/2023], [Kho 100.000 văn bản, theo thứ tự trong tệp `train-00000-of-00004.parquet`; truy cập 23/12/2026], [CC BY-SA 3.0, GFDL],
  [XQuAD @xquad, phần tiếng Việt], [Câu hỏi và đoạn văn cho E16, E17; truy cập 26/12/2026], [CC BY-SA 4.0],
  [MKQA @mkqa, phần tiếng Việt], [Câu hỏi kèm đáp án cho E16, E17; truy cập 26/12/2026], [CC BY-SA 3.0],
  [NumPy, Numba], [Mảng số và biên dịch vòng lặp của lõi], [BSD],
  [FastAPI, Uvicorn, python-multipart], [Lớp REST], [MIT, BSD, Apache 2.0],
  [pypdf, python-docx, cryptography], [Đọc tệp PDF, DOCX và PDF mã hóa], [BSD, MIT, Apache 2.0],
  [Vue 3, Be Vietnam Pro], [Giao diện, phông chữ], [MIT, SIL OFL 1.1],
  [Pyodide], [Chạy Python trong trình duyệt ở bản trực tuyến], [MPL 2.0],
  [Lucene, Pyserini, pyroaring], [Đối chứng khi đo, không có trong sản phẩm], [Apache 2.0, MIT],
  [pytest, Hypothesis, axe-core, mypy, Ruff, Matplotlib], [Kiểm thử, kiểm mã, vẽ hình], [MIT, MPL 2.0, PSF],
  [pandoc, Pillow], [Dựng báo cáo], [GPL 2.0, MIT-CMU],
)

Các tài liệu mẫu trong `visearch/samples/` được soạn riêng cho đề tài, nội dung hư cấu, không chép từ nguồn nào.

= Chạy lại thực nghiệm <phu-luc-chay-lai>

Cần khoảng 3 GB đĩa trống. Các con số đếm được (độ đúng, dung lượng, số tài liệu phải chấm, chất lượng) phải trùng với báo cáo; thời gian phụ thuộc máy. Cách dựng môi trường Lucene nằm ở đầu tệp `experiments/lucene_baseline.py`.

```
pip install -r requirements-dev.txt -c constraints.txt
pytest -n 2                                          # toàn bộ kiểm thử
python experiments/run_all.py                        # tải dữ liệu, chạy E1–E17, vẽ hình
python experiments/run_case.py "sách AND NOT báo"    # đối chứng một câu hỏi trên cả kho
python lean/check.py                                 # dựng lại chứng minh Lean
python lean/compare.py                               # so mô hình Lean với mã Python
python docs/build.py                                 # dựng lại báo cáo
```
