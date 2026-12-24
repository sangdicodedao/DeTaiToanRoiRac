#import "mau.typ": *

#let dung = ket-qua("correctness")
#let tre = ket-qua("latency")
#let lu = ket-qua("lucene")
#let ca = ket-qua("tests")
#let db = ket-qua("mutation")
#let ds = ket-qua("lists")

= Đối chiếu với yêu cầu đề tài <doi-chieu>

@bang-doi-chieu tóm tắt từng yêu cầu, kết quả đạt được và nơi kiểm chứng. Những mục chưa xong được ghi rõ là chưa xong.

#show figure.where(kind: table): set block(breakable: true)
#figure(
  caption: [Đối chiếu từng yêu cầu.],
  bang(
    columns: (auto, 1.35fr, 1.2fr), align: (left, left, left),
    dau: ([Mã], [Kết quả], [Bằng chứng]),
    [F1–F6], [Đủ sáu chức năng], [@san-pham; kiểm thử API và trình duyệt],
    [T1–T6], [Đủ sáu bài toán, mỗi bài có chứng minh và độ phức tạp], [@thuat-toan],
    [N1], [#so(dung.documents) văn bản Wikipedia thật, có giấy phép], [`prepare_corpus.py`, @phu-luc-du-lieu],
    [N2], [Boole #so(dung.boolean.equal)/#so(dung.boolean.queries)\; WAND #so(dung.ranked.bm25.wand_equals_exhaustive)/#so(dung.ranked.bm25.queries) trùng vét cạn], [`correctness.json`],
    [N3], [Trung vị Boole #so(tre.library.at("Boole, 10 kết quả đầu").median) ms; top-10 #so(tre.library.at("xếp hạng BM25").median) ms, p95 #so(tre.library.at("xếp hạng BM25").p95) ms. So với Lucene: #so(lu.slower_than_pyserini) lần về thời gian, #so(lu.size_ratio) lần về dung lượng. Có số bit mỗi phần tử của ba mã nén], [E3, E6, E8],
    [N4], [*Chưa xong.* 60 truy vấn, danh sách tài liệu cần gán và công cụ tính đã sẵn sàng; còn chờ hai người gán nhãn độc lập], [@chat-luong],
    [M1–M3], [Phát biểu hình thức, tính đúng, thời gian và bộ nhớ trong trường hợp xấu nhất], [@mo-hinh, @thuat-toan, @bang-do-phuc-tap],
    [M4, M7], [Top-$k$ giải chính xác; chọn kế hoạch truy vấn là co-NP-khó nên dùng quy tắc tham lam; cận dưới cho giao, nén, khoảng cách], [Mệnh đề 1.5, 3.3, 3.4, 4.4],
    [M5], [Phân loại khẳng định thành ba mức], [@bang-m5],
    [M6], [13 định lý trong Lean 4, không `sorry`, có kiểm tiên đề], [@lean],
    [R1, R2], [Lõi chỉ dùng NumPy và Numba; ba lớp tách rời], [`test_layers.py`, @kien-truc],
    [R3], [Phủ #phan-tram(ca.core_branches.covered / ca.core_branches.branches) nhánh của lõi; kiểm thử thuộc tính cho mọi bất biến; đột biến trên #db.len() mô-đun], [@kiem-thu],
    [R4, R7], [Chạy bằng một lệnh; phụ thuộc cố định phiên bản; một tập lệnh chạy lại mọi thí nghiệm. Có Dockerfile nhưng chưa dựng thử vì máy phát triển không có Docker], [`README.md`, `run.py`, `run_all.py`],
    [R5], [Nguồn, giấy phép, ngày truy cập], [@phu-luc-du-lieu],
    [R6], [Mỗi kết quả kèm lời giải thích; tệp hỏng được báo riêng, không làm hỏng lượt nạp], [@san-pham],
    [R8], [Đo lặp, trung vị và tứ phân vị, cấu hình máy, profiler, hai vòng tối ưu có số trước và sau], [E7],
    [R9], [Tệp cấu hình GitHub Actions đã có; chưa chạy trên GitHub vì nhóm chưa đẩy mã lên], [`.github/workflows/ci.yml`],
    [Mở rộng], [Không làm (tìm theo vectơ, chỉ mục FM)], [],
  ),
) <bang-doi-chieu>

= Hạn chế và hướng phát triển <han-che>

- *Tìm theo âm tiết, không theo nghĩa.* Truy vấn "xe hơi" không ra bài chỉ viết "ô tô". Cần từ điển đồng nghĩa hoặc tìm theo vectơ.
- *Bỏ dấu làm tăng nhầm lẫn.* Truy vấn không dấu ngắn khớp nhiều chữ khác nghĩa. Xếp hạng giảm bớt nhưng không khử hết; gõ có dấu luôn chính xác hơn.
- *PDF quét ảnh không đọc được.* Ứng dụng báo rõ điều này thay vì im lặng.
- *Tìm chịu lỗi $delta = 2$ với từ ngắn* trả về hàng nghìn biến thể, nên vừa chậm vừa nhiễu. Xếp hạng chỉ dùng 64 biến thể gần nhất, và giao diện nói rõ điều đó.
- *Điểm thưởng tên bài* được chọn trên truy vấn tự sinh từ Wikipedia. Kho có tên tệp vô nghĩa ("scan0012.pdf") sẽ không được lợi.
- *Một máy, một người quản lý.* Chưa có đăng nhập, phân quyền hay chia chỉ mục ra nhiều máy.
- *Thời gian đo trên một máy.* Các ngưỡng 16 (nhảy), $2^4$ (cửa sổ) và 32 (số cửa sổ xét trước) được chọn trên máy này; trên máy khác nên quét lại bằng tập lệnh kèm theo.
