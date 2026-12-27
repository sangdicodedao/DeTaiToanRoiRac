#let ca = ket-qua("tests")
#let db = ket-qua("mutation")
#let dung = ket-qua("correctness")
#let mot-ca = ket-qua("case")
#let ds = ket-qua("lists")
#let mo = ket-qua("fuzzy")
#let tre = ket-qua("latency")
#let tang = ket-qua("speedup")
#let lu = ket-qua("lucene")
#let cn = ket-qua("updates")
#let thu-tu = ket-qua("order")
#let ten-bai = ket-qua("title_bonus")
#let trung-tu = ten-bai.permuted_names
#let dang-dung = "đủ từ mới cộng, trùng khít thì hệ số 2.0"
#let biet = ket-qua("known_item")
#let goi-y = ket-qua("suggest")
#let ich = ket-qua("features")
#let gan = ket-qua("pool")
#let mau = ket-qua("wildcard")
#let hoi = ket-qua("questions")
#let vt = ket-qua("semantic")
/// Trung vị kèm khoảng tứ phân vị.
#let tv(x, le: 2) = [#so(x.median, le: le) (#so(x.q1, le: le)–#so(x.q3, le: le))]
#let may = lu.machine

= Kiểm thử và thực nghiệm <thuc-nghiem>

== Chiến lược kiểm thử <kiem-thu>

Chứng minh nói về thuật toán, còn thứ chạy trên máy là mã nguồn. Bộ kiểm thử bảo đảm hai thứ khớp nhau: #so(ca.compiled.passed) ca, đi qua #ca.core_branches.covered trên #ca.core_branches.branches nhánh rẽ của lõi, tức #phan-tram(ca.core_branches.covered / ca.core_branches.branches) (đề tài yêu cầu từ 85%). Mỗi lớp kiểm thử bắt một loại lỗi mà các lớp khác bỏ lọt.

*Đối chứng vét cạn.* Tệp `tests/oracle.py` trả lời mọi câu hỏi bằng cách quét toàn bộ văn bản, viết thẳng từ định nghĩa ở @mo-hinh và không dùng cấu trúc dữ liệu nào của lõi. Nó chậm nhưng ngắn, đọc là thấy đúng. Thư viện Hypothesis @hypothesis sinh ngẫu nhiên kho, truy vấn, thao tác thêm xóa rồi so hai bên; khi có sai lệch, nó tự thu nhỏ thành ví dụ ngắn nhất.

*Đối chứng ở quy mô thật (N2).* Kho nhỏ do máy sinh không có những danh sách dài hàng chục nghìn phần tử. Vì vậy `run_correctness.py` đọc lại văn bản gốc của cả #so(dung.documents) tài liệu, không đụng tới chỉ mục, rồi so với câu trả lời của chương trình. Cả #so(dung.boolean.equal)/#so(dung.boolean.queries) truy vấn Boole cho đúng tập kết quả; top-10 của WAND trùng vét cạn cả thứ tự lẫn từng bit của điểm ở #so(dung.ranked.bm25.wand_equals_exhaustive)/#so(dung.ranked.bm25.queries) truy vấn BM25 và #so(dung.ranked.tfidf.wand_equals_exhaustive)/#so(dung.ranked.tfidf.queries) truy vấn TF-IDF. `run_case.py` làm lại phép so này cho một câu hỏi bất kỳ: với `("toán học" OR "vật lý") AND nobel AND NOT "hóa học"`, chương trình trả về #so(mot-ca.visearch.found) tài liệu trong #so(mot-ca.visearch.ms, le: 1)~ms; mở lần lượt từng tài liệu mất #so(mot-ca.reading_every_document.seconds, le: 0)~giây và cho đúng #so(mot-ca.reading_every_document.found) tài liệu ấy.

*Bất biến kiểm ngay lúc chạy.* Công cụ trong `tests/invariants.py` dừng chương trình đúng tại dòng `while`, lấy các biến thật và kiểm đúng bất biến đã phát biểu ở @thuat-toan. Ai sửa vòng lặp mà quên sửa chứng minh thì kiểm thử báo. @bang-thuoc-tinh nối từng định lý với thuộc tính được kiểm.

#let tong-db = db.values().map(h => h.mutants).sum()
#let bat-db = db.values().map(h => h.killed).sum()
*Kiểm thử đột biến.* Độ phủ cho biết dòng nào đã chạy, không cho biết kết quả của nó có được kiểm hay không. `mutation.py` cố ý làm sai từng chỗ nhỏ trong #db.len() mô-đun của lõi (đổi `<` thành `<=`, cộng 1 vào hằng số, bỏ một lệnh) rồi chạy lại kiểm thử: #so(bat-db) trên #so(tong-db) đột biến bị phát hiện, tức #phan-tram(bat-db / tong-db). Các đột biến còn sống đã được đọc từng cái: chúng chỉ làm tốn thêm việc hoặc không đổi gì.

*Những lớp còn lại.* Toàn bộ kiểm thử còn được chạy ở chế độ kiểm biên của Numba, vì mã máy đọc quá cuối mảng thường không báo lỗi. Giao diện được thử bằng #so(ca.compiled.browser_flows) luồng thao tác trong trình duyệt thật; mọi màn hình, sáng và tối, rộng và hẹp, được axe-core soi khả năng tiếp cận theo WCAG 2.2 mức AA và không còn vi phạm nào mà công cụ này nhận ra. Bản trực tuyến được gửi cùng một dãy yêu cầu với bản cài trên máy và phải trả lời giống hệt. GitHub Actions chạy tất cả, kèm kiểm kiểu, chứng minh Lean và Docker, trên Ubuntu và Windows ở mỗi lần cập nhật mã.

#figure(
  caption: [Mỗi định lý ứng với ít nhất một thuộc tính được kiểm trên dữ liệu ngẫu nhiên.],
  bang(
    columns: (auto, 1fr, auto), align: (left, left, left),
    dau: ([Định lý], [Thuộc tính được kiểm], [Tệp kiểm thử]),
    [1.1–1.3], [Bất biến ở mọi vòng lặp; số vòng không quá $|A| + |B|$; kết quả bằng phép toán trên `set`], [`test_setops`],
    [1.4], [Bất biến của hai pha; số bước theo logarit], [`test_setops`],
    [2.1, 2.2], [Xâu bit bằng `set`; cụm từ bằng quét văn bản], [`test_bitset`, `test_index`],
    [3.1–3.5], [Kế hoạch giữ ngữ nghĩa, không còn NOT; thứ tự tham lam nằm trong hai cận đã chứng minh], [`test_optimizer`],
    [4.1–4.3], [Kích thước đúng công thức; tìm đúng như quét], [`test_elias_fano`, `test_vbyte`],
    [5.1–5.4], [Cận vẫn đúng khi độ dài trung bình đổi; WAND trùng vét cạn từng bit của điểm], [`test_ranking`, `test_titles`],
    [6.1, 6.2], [Ba tiên đề metric; cây BK đúng như phép quét], [`test_fuzzy`],
    [7.1, 7.2], [Số đoạn theo logarit; chỉ mục trùng bản dựng lại], [`test_index`],
    [8.1–8.4], [Khoảng hàng đúng ở mọi bước tìm lùi; dung lượng dưới cận entropy; tập từ khớp mẫu đúng như định nghĩa], [`test_fm_index`],
  ),
) <bang-thuoc-tinh>

== Thiết kế thực nghiệm

#figure(
  caption: [Các câu hỏi mà thực nghiệm phải trả lời.],
  bang(
    columns: (1fr, auto, auto), align: (left, left, left),
    dau: ([Câu hỏi], [Thí nghiệm], [Chỉ số]),
    [Cấu trúc dữ liệu có nhanh, gọn không?], [E1–E4, E15], [ms, bit mỗi phần tử],
    [Truy vấn có đủ nhanh không?], [E5, E6], [trung vị, tứ phân vị, p95],
    [Nghiệm có đúng, có gần tối ưu không?], [N2, E14], [tỷ lệ trùng, tỷ số chi phí],
    [So với bản đầu và với Lucene thì sao?], [E7, E8], [ms, số tài liệu chấm, MB],
    [Thêm, xóa một tài liệu tốn bao nhiêu?], [E9], [ms, số đoạn],
    [Kết quả có ích cho người tìm không?], [E10–E13, E16, E17, N4], [nDCG\@10, MRR\@10, kappa],
  ),
) <bang-cau-hoi>

*Dữ liệu.* 100.000 bài đầu tiên có từ 300 ký tự trở lên của Wikipedia tiếng Việt, bản kết xuất ngày 1/11/2023 @wikipedia: #so(cn.build.steps.last().tokens / 1e6, le: 1) triệu âm tiết, #so(ds.compression.all.lists) từ khác nhau, #so(ds.compression.all.postings / 1e6, le: 1) triệu cặp (từ, tài liệu). Truy vấn gồm 1.000 truy vấn xếp hạng, một nửa là tên bài, một nửa là đoạn 2 đến 6 âm tiết liền nhau trong thân bài, và 2.000 truy vấn Boole ngẫu nhiên có 2 đến 6 lá. Từ và cụm từ đều lấy từ văn bản thật nên tỷ lệ từ hiếm và từ phổ biến cũng thật.

*Cách đo.* Máy đo thời gian: #may.cpu.split(" @").first().replace("11th Gen Intel(R) Core(TM)", "Intel Core"), 4 nhân, #so(may.ram_gb, le: 1) GB bộ nhớ, Windows 10, Python #may.python, NumPy #may.numpy, Numba #may.numba. Riêng E15 tới E17 đo trên máy Linux có Intel Xeon 2,1 GHz, 4 nhân; N2 và E11 chạy lại trên máy này cho đúng các số đã có. Mỗi truy vấn được đo nhiều lượt và lấy trung vị; bộ nhớ đệm bị xóa trước từng truy vấn nên không truy vấn nào hưởng phần mà truy vấn trước đã tính. Bảng ghi trung vị, khoảng tứ phân vị trong ngoặc, và p95. Các số liệu được đọc tự động từ `experiments/results/`, và `run_all.py` chạy lại tất cả với hạt giống ngẫu nhiên cố định.

== Cấu trúc dữ liệu

#hinh("giao-danh-sach", [E1. Giao trộn và giao nhảy. Bên phải: dải màu là khoảng tứ phân vị trên 30 cặp từ thật.]) <hinh-e1>

#let lech(k) = ds.intersection.real.find(h => h.ratio == k).speedup
*E1. Trộn hay nhảy.* Khi $B$ dài hơn $A$ nhiều lần, thời gian trộn chững lại vì luôn phải đọc hết $B$, còn thời gian nhảy tiếp tục giảm (@hinh-e1), đúng như Định lý 1.1 và 1.4. Trên các cặp từ thật, nhảy chậm hơn trộn khi hai danh sách dài gần nhau, ngang nhau khi lệch 8 lần, và nhanh gấp #so(lech(16).median, le: 1) lần khi lệch 16 lần. Chương trình chuyển sang nhảy từ tỷ lệ 16: ở tỷ lệ 8, một phần tư số cặp còn bị thiệt.

#let xau-bit = ds.compression.all.lists * cn.build.steps.last().documents / 8
*E2. Danh sách hay xâu bit.* Thời gian của xâu bit không phụ thuộc mật độ (Mệnh đề 2.1), còn thời gian của danh sách tỷ lệ với số phần tử (@hinh-e2). Nếu đã có sẵn hai xâu bit thì phép giao trên chúng thắng từ mật độ khoảng $1\/512$, phép hợp và phép hiệu từ khoảng $1\/256$. Nhưng chỉ mục không thể giữ sẵn: mỗi xâu dài $N$ bit, nên #so(ds.compression.all.lists) từ cần #so(xau-bit / 1e9, le: 1) GB, gấp #so(xau-bit / lu.bytes.ViSearch, le: 0) lần cả chỉ mục nén. Vì vậy xâu bit chỉ dùng cho tập tài liệu còn sống, phép bù, và phép hợp từ ba danh sách trở lên.

#hinh("mat-do", [E2. Giao hai tập ngẫu nhiên cùng mật độ trong tập nền 100.000 phần tử.]) <hinh-e2>

#let b = ds.compression.all.bits_per_posting
#let dong-nen(ten, h) = (ten, so(h.lists), ..("elias_fano", "vbyte", "roaring", "entropy").map(k => so(h.bits_per_posting.at(k), le: 2)))
*E3. Nén.* Elias–Fano gọn nhất ở mọi độ dài (@bang-e3). Trên cả chỉ mục, nó chỉ vượt cận dưới $log_2 binom(u, n)\/n$ một khoảng #so(b.elias_fano - b.entropy) bit, trong khi Mệnh đề 4.4 bảo đảm không quá 3. VByte luôn tốn ít nhất 8 bit. Roaring @roaring thua ở danh sách ngắn vì phần đầu cố định; #phan-tram(ds.compression.groups.first().lists / ds.compression.all.lists, le: 0) số từ chỉ có ở một tài liệu.

#figure(
  caption: [E3. Số bit cho mỗi phần tử của danh sách tài liệu, trên toàn bộ chỉ mục.],
  bang(
    columns: (1fr, auto, auto, auto, auto, auto), align: (left, ..(right,) * 5),
    dau: ([Số tài liệu chứa từ], [Số từ], [Elias–Fano], [VByte], [Roaring], [Cận dưới]),
    ..ds.compression.groups.map(h => dong-nen(
      if h.from == h.to { so(h.from) } else if h == ds.compression.groups.last() { [từ #so(h.from) trở lên] } else { [#so(h.from) đến #so(h.to)] }, h,
    )).flatten(),
    ..dong-nen(vach[*Cả chỉ mục*], ds.compression.all),
  ),
) <bang-e3>

#let tra(d) = mo.lookup.at("delta " + str(d))
*E4. Cây BK.* Tra 300 từ gõ sai với hai bán kính, cây luôn trả về đúng tập từ của phép quét. Với $delta = 1$, nó chỉ xét #phan-tram(tra(1).visited_share.median) từ điển và mất trung vị #so(tra(1).tree_ms.median) ms, trong khi quét hết mất #so(tra(1).scan_ms.median, le: 0) ms; với $delta = 2$ là #phan-tram(tra(2).visited_share.median) và #so(tra(2).tree_ms.median) ms, vì bán kính càng lớn thì bất đẳng thức tam giác càng ít tác dụng. Xếp lại các nút trong bộ nhớ theo thứ tự duyệt, không đổi hình dạng cây, đã giảm trung vị ở $delta = 1$ từ #so(mo.before_reordering.at("delta 1").tree_ms.median) xuống #so(tra(1).tree_ms.median) ms: số phép tính y hệt, chỉ bớt lần chờ bộ nhớ.

#let dang-mau = ("đầu*", "*đuôi", "đầu*đuôi", "*giữa*", "đầu*giữa*đuôi")
#figure(
  caption: [E15. Tìm mọi từ khớp mẫu trong từ điển #so(mau.index.words) từ (ms), 300 mẫu mỗi dạng, cắt ngẫu nhiên từ các từ có thật.],
  bang(
    columns: (1fr, auto, auto, auto, auto, auto), align: (left, right, right, right, right, right),
    dau: ([Dạng mẫu], [Số từ khớp], [Đếm], [Tìm, trung vị (tứ phân vị)], [Tìm, p95], [Quét hết]),
    ..dang-mau.map(d => {
      let h = mau.patterns.at(d)
      (raw(d), so(h.matches.median, le: 0), so(h.count_ms.median, le: 3), tv(h.index_ms), so(h.index_ms.p95, le: 1), so(h.scan_ms.median, le: 1))
    }).flatten(),
  ),
) <bang-e15>

#let mot-mau = mau.queries.at("một mẫu")
#let cum-mau = mau.queries.at("mẫu trong cụm từ")
*E15. Tìm theo mẫu.* Chỉ mục FM dựng trong #so(mau.index.seconds, le: 1) giây và chiếm #so(mau.index.bytes.index / 1e6, le: 1) MB, nhỏ hơn cả danh sách từ viết liền nhau (#so(mau.index.bytes.dictionary / 1e6, le: 1) MB). Mỗi ký hiệu tốn #so(mau.index.bits_per_symbol) bit, dưới cận #so(mau.index.entropy + 3) của Mệnh đề 8.2. Cả 1.500 mẫu cho cùng tập từ với một automat hữu hạn viết thẳng từ định nghĩa. Đếm mất chừng 0,02 ms ở mọi dạng; phần còn lại là liệt kê và lọc (@bang-e15), nên mẫu `*giữa*` ngắn, khớp hàng nghìn từ, không nhanh hơn quét là bao. Một truy vấn trọn vẹn có mẫu mất trung vị #so(mot-mau.ms.median, le: 0) ms (p95 #so(mot-mau.ms.p95, le: 0)), mẫu nằm trong cụm từ #so(cum-mau.ms.median, le: 0) ms; cả 600 truy vấn thử trùng vét cạn trên #so(mau.queries.documents_checked) văn bản đọc lại từ bản gốc.

== Thời gian truy vấn

#let cach-tim = (
  ("Boole, 10 kết quả đầu", "trung vị < 10"),
  ("xếp hạng BM25", "trung vị < 30, p95 < 200"),
  ("xếp hạng BM25, gõ không dấu", "trung vị < 30, p95 < 200"),
  ("xếp hạng TF-IDF", ""),
  ("xếp hạng BM25, chịu lỗi 1", ""),
  ("xếp hạng BM25, chịu lỗi 2", ""),
)
#let ngan(ten) = ten.replace("xếp hạng ", "")
#let cach-tim-rest = ("Boole", "xếp hạng BM25", "xếp hạng BM25, gõ không dấu")
#figure(
  caption: [E6. Thời gian một truy vấn trên 100.000 văn bản (ms). Ba dòng cuối là cả lượt trả lời của máy chủ, gồm đọc kho, đoạn trích, giải thích điểm và JSON.],
  bang(
    columns: (1fr, auto, auto, auto, auto), align: (left, right, right, right, left),
    dau: ([Cách tìm], [Trung vị (tứ phân vị)], [p95], [Lớn nhất], [Đề tài yêu cầu]),
    ..cach-tim.map(((ten, yeu-cau)) => {
      let h = tre.library.at(ten)
      (ngan(ten), tv(h), so(h.p95), so(h.max, le: 0), yeu-cau)
    }).flatten(),
    ..cach-tim-rest.enumerate().map(((i, ten)) => {
      let h = tre.rest.at(ten)
      let ten = "REST: " + ngan(ten)
      (if i == 0 { vach(ten) } else { ten }, tv(h), so(h.p95), so(h.max, le: 0), "")
    }).flatten(),
  ),
) <bang-e6>

#let cham = tre.optimizer.at("mọi truy vấn")
*E5. Bộ tối ưu Boole.* Cùng 1.000 truy vấn được tính theo hai cách: đi thẳng theo cây người dùng viết, và theo kế hoạch đã tối ưu. Với truy vấn có NOT, kế hoạch tối ưu nhanh gấp #so(tre.optimizer.at("có NOT").speedup.median, le: 1) lần (trung vị) và #so(tre.optimizer.at("có NOT").speedup.p95, le: 1) lần (p95). Ở #phan-tram(cham.slower_share) truy vấn, kế hoạch chậm hơn trên 10%, nhưng mất thêm không quá #so(cham.slower_loss_ms.max, le: 1) ms.

*E6. Thời gian trả lời.* Cả hai chỉ tiêu N3 đều đạt (@bang-e6\; @hinh-e6, trái). Truy vấn Boole chậm hơn xếp hạng vì phải tính trọn tập kết quả rồi chấm điểm mọi tài liệu trong đó, còn WAND bỏ qua phần lớn tài liệu. Gõ không dấu chậm hơn gõ đủ dấu vì phải gộp danh sách của mọi dạng có dấu. Tìm chịu lỗi với $delta = 2$ chậm nhất vì mỗi từ ngắn có hàng nghìn biến thể. Bước nhận ra tên bài trùng khít được thêm sau lần đo này; so hai bản mã trên máy Linux, nó tốn thêm khoảng 0,06 ms mỗi truy vấn.

#hai-hinh("do-tre", "lucene", [Trái (E6): phân bố thời gian truy vấn; hai đường đứt là trung vị tối đa mà đề tài cho phép với Boole và với xếp hạng. Phải (E8): thời gian trung vị theo số âm tiết của truy vấn, so với Lucene.]) <hinh-e6>

*Bản trực tuyến* được chạy thử tự động ngày 26/12/2026 trên link công khai bằng Chrome và Firefox trên Linux, Safari trên macOS và hai iPhone giả lập; mọi thao tác đều đạt. Trong 76 phiên mở mới bằng ba trình duyệt đầu, từ các máy đặt tại Mỹ, kho 100.000 bài mở xong sau 3,0 đến 5,3 giây; iPhone giả lập mất chừng 8 giây. Mỗi truy vấn phải tải phần chỉ mục của nó qua mạng, mất trung vị 0,22 giây, p95 1,2 giây.

== Chất lượng nghiệm (M4)

*Tìm $k$ kết quả tốt nhất* được giải chính xác (Định lý 5.2). Phép đối chứng N2 xác nhận sai lệch so với nghiệm tối ưu bằng 0 ở mọi truy vấn, với cả hai công thức điểm.

*Chọn thứ tự giao* thì khó về mặt lý thuyết (Mệnh đề 3.4), nên chương trình dùng quy tắc tham lam: danh sách ngắn trước. E14 đo khoảng cách tới tối ưu trên #so(thu-tu.queries) truy vấn AND của 3 đến #thu-tu.longest từ thật sự đi cùng nhau: mọi kết quả trung gian được giao thật để biết cỡ, rồi quy hoạch động trên các tập con cho chi phí nhỏ nhất trong mọi thứ tự. Phép đo đếm số bước nên không phụ thuộc máy.

#let hang-e14(mo-hinh, ten, nhan) = {
  let h = thu-tu.ratio_to_best.at(mo-hinh).at(ten)
  (nhan, ten, so(h.mean, le: 3), so(h.p95), so(h.max), phan-tram(h.optimal_share))
}
#figure(
  caption: [E14. Chi phí của thứ tự giao chia cho chi phí của thứ tự tốt nhất.],
  bang(
    columns: (1fr, auto, auto, auto, auto, auto), align: (left, left, right, right, right, right),
    dau: ([Cách tính chi phí], [Thứ tự], [Trung bình], [p95], [Lớn nhất], [Đúng tối ưu]),
    ..hang-e14("trộn", "tham lam", [Luôn trộn: $n + m$]),
    ..hang-e14("trộn", "như đã gõ", []),
    ..hang-e14("trộn hoặc nhảy", "tham lam", [Trộn hoặc nhảy]),
    ..hang-e14("trộn hoặc nhảy", "như đã gõ", []),
  ),
) <bang-e14>

Với chi phí trộn, thứ tự tham lam chỉ tốn hơn tối ưu #phan-tram(thu-tu.ratio_to_best.trộn.at("tham lam").mean - 1) tính trung bình và #phan-tram(thu-tu.ratio_to_best.trộn.at("tham lam").max - 1) trong trường hợp tệ nhất (@bang-e14), thấp hơn nhiều so với cận hai lần của Mệnh đề 3.5. Khi được phép nhảy, như chương trình thật sự làm, giao theo thứ tự người dùng gõ có lúc tốn gấp gần hai nghìn lần, còn tham lam trung bình chỉ tốn hơn #phan-tram(thu-tu.ratio_to_best.at("trộn hoặc nhảy").at("tham lam").mean - 1)\; cận hai lần không áp dụng cho cách tính này, và trường hợp tệ nhất đo được là #so(thu-tu.ratio_to_best.at("trộn hoặc nhảy").at("tham lam").max) lần.

== Tối ưu hiệu năng và đối sánh với Lucene (R8)

#figure(
  caption: [E7. Các vòng tối ưu tìm top-10 trên 1.000 truy vấn (Python thuần: 5). Cột cuối: trung bình.],
  bang(
    columns: (1fr, auto, auto, auto, auto), align: (left, right, right, right, right),
    dau: ([Bản], [Trung vị (ms)], [Trung bình (ms)], [p95 (ms)], [Tài liệu phải chấm]),
    ..("Python thuần", "có biên dịch", "bỏ đếm tham chiếu", "cận theo cửa sổ").map(ten => {
      let h = tang.stages.at(ten)
      (ten, ..(h.median, h.mean, h.p95).map(x => so(x, le: if x >= 100 { 0 } else { 3 })), so(h.scored.mean, le: 0))
    }).flatten(),
  ),
) <bang-e7>

#let ho-so = tang.stages.at("bỏ đếm tham chiếu").profile
*E7. Hai vòng tối ưu.* Vòng thứ nhất giảm hằng số: bỏ nhánh rẽ và bộ đếm tham chiếu trong vòng lặp nóng (@cai-dat). Sau vòng này, cProfile cho thấy #phan-tram(ho-so.first().share, le: 0) thời gian nằm trong hàm #raw(ho-so.first().function.split(" ").first()), nên vòng thứ hai nhắm vào số tài liệu phải chấm: thay một cận cho cả kho bằng cận cho từng cửa sổ 16 tài liệu và xét cửa sổ hứa hẹn trước (T5). Cỡ 16 có thời gian trung bình thấp nhất khi thử từ 8 tới 256.

#let ty = (toc: lu.slower_than_pyserini, jvm: lu.slower_than_jvm, lon: lu.size_ratio)
#figure(
  caption: [E8. So với Lucene #lu.versions.at("lucene", default: ""): cùng bộ tách từ, cùng $k_1$, $b$, một luồng, 10 kết quả đầu, 1.000 truy vấn.],
  bang(
    columns: (1fr, auto, auto, auto), align: (left, right, right, right),
    dau: ([Hệ thống], [Trung vị (ms)], [p95 (ms)], [Chỉ mục (MB)]),
    [ViSearch], tv(lu.systems.ViSearch, le: 3), so(lu.systems.ViSearch.p95), so(lu.bytes.ViSearch / 1e6, le: 1),
    [Lucene gọi qua Pyserini], tv(lu.systems.at("Lucene qua Pyserini"), le: 3), so(lu.systems.at("Lucene qua Pyserini").p95), table.cell(rowspan: 2, align: horizon, so(lu.bytes.Lucene.comparable / 1e6, le: 1)),
    [Lucene, chỉ tính trong máy ảo Java], tv(lu.systems.at("Lucene trong JVM"), le: 3), so(lu.systems.at("Lucene trong JVM").p95),
  ),
) <bang-e8>

*E8. So với Lucene.* Lucene được gọi qua Pyserini @pyserini như đề tài nêu, và nhận thẳng dãy âm tiết do ViSearch tách. Trước khi đo, tập lệnh đối chiếu từng âm tiết ở từng vị trí của hai chỉ mục để chắc rằng hai bên lập chỉ mục cùng một thứ. Trung vị của ViSearch bằng #so(ty.toc) lần Lucene qua Pyserini và #so(ty.jvm) lần Lucene tính riêng trong máy ảo Java; đề tài cho phép tới 5 lần. Ở p95 thì ViSearch chậm hơn cả hai: Lucene ổn định hơn trên những truy vấn khó. Chỉ mục bằng #so(ty.lon) lần (cho phép 1,5), chỉ tính những tệp cùng vai trò. Lucene nhanh hơn hẳn khi truy vấn chỉ có một âm tiết; từ hai âm tiết trở lên, ViSearch nằm giữa hai cách đo Lucene (@hinh-e6, phải).

== Cập nhật tăng dần

#let truoc = cn.changes.states.at("trước khi đổi")
#let sau = cn.changes.states.at("sau khi xóa thêm " + str(cn.changes.changes) + " tài liệu")
*E9.* Nạp cả kho mất #so(cn.build.steps.last().seconds, le: 0) giây, kể cả đọc văn bản, tách từ và mọi lần gộp dọc đường. Thời gian tăng gần như tuyến tính theo số âm tiết, phù hợp với chi phí khấu hao của Mệnh đề 7.1. Trên chỉ mục đã có 100.000 tài liệu, thêm một tài liệu mất trung vị #so(cn.changes.add_ms.median, le: 1) ms (p95 #so(cn.changes.add_ms.p95, le: 1)), ghi xuống đĩa thêm #so(cn.changes.write_ms.median, le: 1) ms, xóa một tài liệu mất #so(cn.changes.delete_ms.median, le: 1) ms. Sau khi thêm rồi xóa mỗi thứ #cn.changes.changes tài liệu, chỉ mục gồm #sau.segments đoạn và truy vấn có trung vị #so(sau.query_ms.median, le: 2) ms, so với #so(truoc.query_ms.median, le: 2) ms lúc đầu.

== Chất lượng kết quả tìm kiếm <chat-luong>

#let hieu = biet.ndcg_minus_lucene
#let khong-cong = hieu.at("ViSearch BM25, không cộng điểm tên bài")
#let chung(ten) = so(biet.systems.at(ten).ndcg10, le: 3)
*E10, E11. Tìm lại bài đã biết.* Phép thử này không cần người gán nhãn: lấy một bài ngẫu nhiên, tạo truy vấn từ chính bài đó theo năm kiểu mô phỏng cách người ta nhớ về một bài, rồi xem bài đứng thứ mấy. Công thức cộng điểm tên bài được chọn trên một nửa số bài; trên nửa còn lại, nó nâng MRR\@10, tức trung bình của nghịch đảo thứ hạng, từ #so(ten-bai.halves.kiểm.at("không cộng").mean_mrr10, le: 3) lên #so(ten-bai.halves.kiểm.at(dang-dung).mean_mrr10, le: 3) (E10). Mẫu ngẫu nhiên hầu như không gặp hai tên bài chỉ khác nhau thứ tự từ, nên cả #trung-tu.queries bài có tên như vậy trong kho được thử riêng: gõ đúng tên thì bài ấy đứng đầu ở #phan-tram(trung-tu.first.at("đủ từ mới cộng, hệ số 1.0")) trường hợp nếu chỉ cộng $S'$ một lần, và ở #phan-tram(trung-tu.first.at(dang-dung), le: 0) trường hợp khi cộng hai lần cho tên trùng khít. Trên #so(biet.queries) truy vấn của E11, nDCG\@10 @jarvelin là #chung("ViSearch BM25, không cộng điểm tên bài") khi không cộng điểm tên bài và #chung("Lucene BM25") với Lucene: hiệu #so(khong-cong.mean, le: 4), khoảng tin cậy 95% từ #so(khong-cong.low, le: 4) tới #so(khong-cong.high, le: 4), đúng như phải có khi hai bên cùng công thức. Cộng điểm tên bài thì lên #chung("ViSearch BM25"), nhưng phần hơn này đến hoàn toàn từ các truy vấn dựng từ tên bài.

#let he = ("ViSearch BM25", "Lucene BM25", "ViSearch BM25, câu hỏi gõ không dấu", "ViSearch TF-IDF")
#let bo = ("XQuAD", "MKQA").map(ten => hoi.sets.at(ten))
#figure(
  caption: [E16. Chất lượng trên câu hỏi do người viết. Ba cột đầu: XQuAD, #so(bo.first().questions) câu; ba cột sau: MKQA, #so(bo.last().questions) câu. "Đầu", "Top 10": tỷ lệ câu có kết quả đúng ở vị trí đầu, trong mười vị trí đầu.],
  bang(
    columns: (1fr, ..(auto,) * 6), align: (left, ..(right,) * 6),
    dau: ([Hệ thống], ..([Đầu], [Top 10], [nDCG\@10]) * 2),
    ..he.map(ten => (
      ten.replace("câu hỏi gõ", "gõ"), ..bo.map(b => {
        let h = b.systems.at(ten)
        (phan-tram(h.first), phan-tram(h.found10), so(h.ndcg10, le: 3))
      }).flatten(),
    )).flatten(),
  ),
) <bang-e16>

#let hon = bo.map(b => b.ndcg_minus_lucene.at("ViSearch BM25"))
*E16. Câu hỏi do người viết.* Hai bộ dữ liệu công khai có câu hỏi kèm đáp án, đã được người dịch sang tiếng Việt. XQuAD @xquad có câu hỏi viết cho từng đoạn trong 240 đoạn văn; các đoạn được thả vào kho, và chỉ đoạn của câu hỏi được tính là đúng. MKQA @mkqa có câu hỏi thật mà người dùng gõ vào Google, kèm đáp án ngắn; bài nào chứa đáp án thì được tính là đúng, nên đây là nhãn yếu. Hiệu nDCG\@10 giữa ViSearch và Lucene là #so(hon.last().mean, le: 4) trên MKQA (khoảng tin cậy 95% từ #so(hon.last().low, le: 4) tới #so(hon.last().high, le: 4)) và #so(hon.first().mean, le: 4) trên XQuAD (từ #so(hon.first().low, le: 4) tới #so(hon.first().high, le: 4)). Cùng công thức mà vẫn lệch thì phải có lý do: Lucene nén độ dài tài liệu vào một byte, chẳng hạn 155 thành 152. Khi ViSearch cũng làm tròn như vậy, *cả #so(bo.map(b => b.rounded_equals_lucene).sum()) câu hỏi cho đúng dãy mười kết quả của Lucene*. Phép so này vì thế cũng là một đối chứng độc lập cho toàn bộ phần xếp hạng. TF-IDF không xét độ dài nên không bao giờ đưa được một đoạn văn ngắn lên trên các bài dài.

#let lai = ("XQuAD", "MKQA").map(ten => vt.sets.at(ten))
*E17. Thử trộn với vectơ.* Phần mở rộng còn lại của đề tài là xếp hạng lai. Mỗi tài liệu được đổi thành vectơ #vt.dimensions chiều bằng phân tích ngữ nghĩa ẩn @lsa ngay trên chỉ mục, rồi 100 bài đầu của BM25 được xếp lại theo điểm trộn, với hệ số chọn trên nửa số câu hỏi. Trên nửa còn lại, nDCG\@10 tăng #so(lai.first().gain.mean, le: 3) ở XQuAD (từ #so(lai.first().gain.low, le: 3) tới #so(lai.first().gain.high, le: 3)) nhưng giảm #so(calc.abs(lai.last().gain.mean), le: 3) ở MKQA (từ #so(calc.abs(lai.last().gain.high), le: 3) tới #so(calc.abs(lai.last().gain.low), le: 3)). Lợi cho kiểu câu hỏi này, hại cho kiểu kia, nên cách xếp hạng này không được đưa vào sản phẩm. Quét hết #so(vt.documents) vectơ chỉ mất #so(vt.scan_ms.median) ms, nên ở cỡ kho này cũng chưa cần tới đồ thị HNSW.

#let day-du = goi-y.collections.full
#let dung-loi(ten) = phan-tram(day-du.typos.at(ten).right, le: 0)
*E12. Gợi ý chính tả.* Thà im lặng còn hơn sửa oan. Trên kho 100.000 bài, chỉ #phan-tram(day-du.wrongly_corrected.native) câu tiếng Việt và #phan-tram(day-du.wrongly_corrected.foreign) câu có chữ nước ngoài bị sửa oan. Câu gõ sai được sửa đúng ở #dung-loi("sai dấu thanh") trường hợp sai dấu thanh, #dung-loi("thiếu một chữ") khi thiếu, #dung-loi("thừa một chữ") khi thừa, #dung-loi("nhầm một chữ") khi nhầm một chữ, #dung-loi("đảo hai chữ") khi đảo hai chữ và #dung-loi("quên bật bộ gõ") khi quên bật bộ gõ. Quên bật bộ gõ mà còn sót một phím dấu thanh thì #dung-loi("quên bật bộ gõ và sót một dấu thanh") câu được sửa đúng. Kho nhỏ hơn thì có ít ngữ cảnh làm bằng chứng nên sửa được ít hơn, nhưng tỷ lệ sửa oan vẫn dưới 2%.

#let dong(go, ten) = ich.rows.find(h => h.typed == go and h.feature == ten)
#let khong-dau = dong("không dấu", "tìm cả từ có dấu")
#let thua = dong("đủ dấu", "chịu lỗi gõ, sai 1 chữ")
#figure(
  caption: [E13. Tắt và bật từng tính năng trên cùng #so(ich.queries) truy vấn: tỷ lệ truy vấn có bài cần tìm trong mười kết quả đầu, và MRR\@10.],
  bang(
    columns: (auto, 1fr, auto, auto, auto, auto), align: (left, left, right, right, right, right),
    dau: ([Truy vấn gõ], [Tính năng], [Top 10, tắt], [Top 10, bật], [MRR, tắt], [MRR, bật]),
    ..ich.rows.map(h => (
      h.typed, h.feature, phan-tram(h.off.found10), phan-tram(h.on.found10), so(h.off.mrr10, le: 3), so(h.on.mrr10, le: 3),
    )).flatten(),
  ),
) <bang-e13>

*E13. Mỗi tính năng giúp được bao nhiêu.* Người gõ không dấu chỉ thiệt chút ít: #phan-tram(khong-dau.on.found10) so với #phan-tram(thua.off.found10) khi gõ đủ dấu (@bang-e13). BM25 hơn hẳn TF-IDF, vì TF-IDF không xét độ dài nên thiên về bài dài; do đó BM25 là mặc định. Chịu lỗi giúp truy vấn gõ sai nhưng làm truy vấn gõ đúng kém đi, vì những từ gần giống chen vào, nên được tắt sẵn. Câu gợi ý giúp ngang thế mà hầu như không gây hại, nên luôn bật.

*N4. Nhãn của người.* #so(gan.topics) truy vấn, mỗi truy vấn kèm một câu mô tả điều cần tìm, được chuẩn bị cho hai người gán độc lập theo ba mức 0, 1, 2. Danh sách cần gán được lập theo cách gộp (_pooling_) @manning: lấy mười kết quả đầu của ViSearch, khi có và khi không cộng điểm tên bài, và của Lucene, cả thảy #so(gan.judgments_per_person) tài liệu. TF-IDF không được gộp vào: nó đã được so ở E13 và E16, còn thêm nó thì số nhãn phải gán gần gấp đôi. Mức đồng thuận đo bằng hệ số kappa @cohen.
#if co-nhan [
  #let cl = ket-qua("quality")
  #let hieu = cl.ndcg_minus_lucene
  #cl.agreement.map(h => [#h.a và #h.b gán cùng #so(h.count) tài liệu, kappa bằng #so(h.kappa)]).join([; ]). Trên #so(cl.n_topics) truy vấn có ít nhất một tài liệu liên quan (@bang-n4), nDCG\@10 của ViSearch trừ đi của Lucene là #so(hieu.mean, le: 3), khoảng tin cậy 95% từ #so(hieu.low, le: 3) tới #so(hieu.high, le: 3)\; đề tài yêu cầu không thấp hơn #so(-0.02).

  #figure(
    caption: [N4. Chất lượng trên #so(cl.n_topics) truy vấn có nhãn của hai người, mức liên quan lấy trung bình.],
    bang(
      columns: (1fr, auto, auto, auto, auto), align: (left, right, right, right, right),
      dau: ([Hệ thống], [Precision\@10], [MAP], [nDCG\@10], [Top 10 đã có nhãn]),
      ..cl.systems.map(h => (h.system, so(h.precision, le: 3), so(h.map, le: 3), so(h.ndcg, le: 3), phan-tram(h.judged_ratio, le: 0))).flatten(),
    ),
  ) <bang-n4>
] else [
  E16 không thay được phần này, vì đề tài đòi nhãn do hai người gán độc lập. *Hai người chưa gán nhãn*, nên báo cáo này chưa có kappa và nDCG\@10 trên nhãn của người, và không thay bằng nhãn do máy sinh. Gán xong, `quality.py report` tính các số đó kèm khoảng tin cậy, và dựng lại báo cáo thì chúng tự hiện ở đây. Các bước nằm trong `docs/huong-dan-gan-nhan.md`.
]
