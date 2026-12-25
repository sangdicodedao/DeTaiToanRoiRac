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
    [F1–F6], [Đủ sáu chức năng, có đo ích lợi của từng tính năng], [@san-pham, E13; kiểm thử API và trình duyệt],
    [T1–T6], [Đủ sáu bài toán, mỗi bài có chứng minh và độ phức tạp], [@thuat-toan],
    [N1], [#so(dung.documents) văn bản Wikipedia thật, có giấy phép], [`prepare_corpus.py`, @phu-luc-du-lieu],
    [N2], [Boole #so(dung.boolean.equal)/#so(dung.boolean.queries)\; WAND #so(dung.ranked.bm25.wand_equals_exhaustive)/#so(dung.ranked.bm25.queries) trùng vét cạn], [`correctness.json`],
    [N3], [Trung vị Boole #so(tre.library.at("Boole, 10 kết quả đầu").median) ms; top-10 #so(tre.library.at("xếp hạng BM25").median) ms, p95 #so(tre.library.at("xếp hạng BM25").p95) ms; gõ không dấu #so(tre.library.at("xếp hạng BM25, gõ không dấu").median) và #so(tre.library.at("xếp hạng BM25, gõ không dấu").p95) ms. So với Lucene: #so(lu.slower_than_pyserini) lần về thời gian, #so(lu.size_ratio) lần về dung lượng. Có số bit mỗi phần tử của ba mã nén], [E3, E6, E8],
    [N4], if co-nhan {
      let cl = ket-qua("quality")
      [#so(cl.n_topics) truy vấn có nhãn của hai người, kappa #so(cl.agreement.first().kappa)\; nDCG\@10 trừ của Lucene: #so(cl.ndcg_minus_lucene.mean, le: 3)]
    } else [*Chưa xong.* #so(ket-qua("pool").topics) truy vấn, danh sách tài liệu cần gán và công cụ tính đã sẵn sàng; còn chờ hai người gán nhãn độc lập], [@chat-luong],
    [M1–M3], [Phát biểu hình thức, tính đúng, thời gian và bộ nhớ trong trường hợp xấu nhất], [@mo-hinh, @thuat-toan, @bang-do-phuc-tap],
    [M4, M7], [Top-$k$ giải chính xác; chọn kế hoạch truy vấn là co-NP-khó nên dùng quy tắc tham lam; cận dưới cho giao, nén, khoảng cách], [Mệnh đề 1.5, 3.3, 3.4, 4.4],
    [M5], [Phân loại khẳng định thành ba mức], [@bang-m5],
    [M6], [13 định lý trong Lean 4, không `sorry`, có kiểm tiên đề], [@lean],
    [R1, R2], [Lõi chỉ dùng NumPy và Numba; ba lớp tách rời], [`test_layers.py`, @kien-truc],
    [R3], [Phủ #phan-tram(ca.core_branches.covered / ca.core_branches.branches) nhánh của lõi; kiểm thử thuộc tính cho mọi bất biến; đột biến trên #db.len() mô-đun], [@kiem-thu],
    [R4, R7], [Chạy bằng một lệnh, đã thử từ bản sao sạch trên Windows, Ubuntu và trong Docker; phụ thuộc cố định phiên bản; một tập lệnh chạy lại mọi thí nghiệm], [`README.md`, `run.py`, `Dockerfile`, `run_all.py`],
    [R5], [Nguồn, giấy phép, ngày truy cập], [@phu-luc-du-lieu],
    [R6], [Mỗi kết quả kèm lời giải thích; tệp hỏng được báo riêng, không làm hỏng lượt nạp], [@dau-vao-sai],
    [R8], [Đo lặp, trung vị và tứ phân vị, cấu hình máy, profiler, hai vòng tối ưu có số trước và sau], [E7],
    [R9], [GitHub Actions chạy kiểm thử trên Ubuntu và Windows, độ phủ, kiểm kiểu, Lean và Docker; lượt đầu tiên, ngày 25/12/2026, đạt cả tám việc. *Chưa có* pull request nào được thành viên khác duyệt], [`.github/workflows/ci.yml`, trang Actions của kho mã],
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
- *Chưa thử trên mọi môi trường.* Giao diện được kiểm trên Chrome và Edge, chưa thử Firefox, Safari hay phần mềm đọc màn hình. Tệp thử phần lớn do chương trình tạo ra, chưa có nhiều tệp thật từ Word và máy quét.
- *Thời gian đo trên một máy.* Các ngưỡng 16 (nhảy), $2^4$ (cửa sổ) và 32 (số cửa sổ xét trước) được chọn trên máy này; trên máy khác nên quét lại bằng tập lệnh kèm theo.
