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

Chứng minh nói về thuật toán, còn thứ chạy trên máy là mã nguồn. Bộ kiểm thử có việc bảo đảm hai thứ ấy khớp nhau. Nó gồm #so(ca.compiled.passed) ca, đi qua #ca.core_branches.covered trên #ca.core_branches.branches nhánh rẽ của lõi, tức #phan-tram(ca.core_branches.covered / ca.core_branches.branches) (đề tài yêu cầu từ 85%). Các ca chia thành nhiều lớp, mỗi lớp bắt một loại lỗi mà các lớp khác bỏ lọt.

Lớp quan trọng nhất là đối chứng với vét cạn. Tệp `tests/oracle.py` trả lời mọi câu hỏi bằng cách quét toàn bộ văn bản, viết thẳng từ định nghĩa ở @mo-hinh và không dùng cấu trúc dữ liệu nào của lõi. Nó chậm nhưng ngắn, đọc là thấy đúng. Thư viện Hypothesis @hypothesis sinh ngẫu nhiên kho, truy vấn, thao tác thêm xóa rồi so hai bên. Khi có sai lệch, nó tự thu nhỏ thành ví dụ ngắn nhất.

Kho nhỏ do máy sinh không có những danh sách dài hàng chục nghìn phần tử, nên phép đối chứng được làm lại ở quy mô thật (N2). `run_correctness.py` đọc lại văn bản gốc của cả #so(dung.documents) tài liệu, không đụng tới chỉ mục, rồi so với câu trả lời của chương trình. Cả #so(dung.boolean.equal)/#so(dung.boolean.queries) truy vấn Boole cho đúng tập kết quả. Top-10 của WAND trùng vét cạn cả thứ tự lẫn từng bit của điểm ở #so(dung.ranked.bm25.wand_equals_exhaustive)/#so(dung.ranked.bm25.queries) truy vấn BM25 và #so(dung.ranked.tfidf.wand_equals_exhaustive)/#so(dung.ranked.tfidf.queries) truy vấn TF-IDF. Muốn thử một câu hỏi bất kỳ thì có `run_case.py`. Với `("toán học" OR "vật lý") AND nobel AND NOT "hóa học"`, chương trình trả về #so(mot-ca.visearch.found) tài liệu trong #so(mot-ca.visearch.ms, le: 1)~ms. Mở lần lượt từng tài liệu thì mất #so(mot-ca.reading_every_document.seconds, le: 0)~giây và cũng ra đúng #so(mot-ca.reading_every_document.found) tài liệu ấy.

Công cụ trong `tests/invariants.py` kiểm chính các chứng minh. Nó dừng chương trình đúng tại dòng `while`, lấy các biến thật và xem bất biến đã phát biểu ở @thuat-toan có đúng không. Ai sửa vòng lặp mà quên sửa chứng minh thì kiểm thử báo. @bang-thuoc-tinh nối từng định lý với thuộc tính được kiểm.

#let tong-db = db.values().map(h => h.mutants).sum()
#let bat-db = db.values().map(h => h.killed).sum()
Độ phủ cho biết dòng nào đã chạy, không cho biết kết quả của nó có được kiểm hay không. Muốn biết điều sau thì phải dùng _kiểm thử đột biến_. `mutation.py` cố ý làm sai từng chỗ nhỏ trong #db.len() mô-đun của lõi, như đổi `<` thành `<=`, cộng 1 vào hằng số hay bỏ một lệnh, rồi chạy lại kiểm thử. Bộ kiểm thử phát hiện #so(bat-db) trên #so(tong-db) đột biến, tức #phan-tram(bat-db / tong-db). Đọc từng đột biến còn sống thì thấy chúng chỉ làm tốn thêm việc hoặc không đổi gì.

Toàn bộ kiểm thử còn được chạy ở chế độ kiểm biên của Numba, vì mã máy đọc quá cuối mảng thường không báo lỗi. Giao diện được thử bằng #so(ca.compiled.browser_flows) luồng thao tác trong trình duyệt thật. Công cụ axe-core soi khả năng tiếp cận của mọi màn hình, sáng và tối, rộng và hẹp, theo WCAG 2.2 mức AA và không còn báo vi phạm nào. Bản trực tuyến nhận cùng một dãy yêu cầu với bản cài trên máy và phải trả lời giống hệt. GitHub Actions chạy tất cả, kèm kiểm kiểu, chứng minh Lean và Docker, trên Ubuntu và Windows ở mỗi lần cập nhật mã.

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

Mười bảy thí nghiệm E1–E17 cùng hai phép kiểm N2, N4 trả lời sáu câu hỏi trong @bang-cau-hoi.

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

_p95_ là mức mà 95% số lần đo không vượt quá. MRR\@10 là trung bình của nghịch đảo thứ hạng của kết quả đúng đầu tiên, nên bằng 1 khi kết quả đúng luôn đứng đầu. nDCG\@10 @jarvelin xét cả mười kết quả, kết quả đúng càng đứng trên càng được nhiều điểm, và cũng cao nhất là 1. Kappa @cohen đo mức đồng thuận của hai người gán nhãn sau khi đã trừ phần trùng nhau do ngẫu nhiên.

Kho thử là 100.000 bài đầu tiên có từ 300 ký tự trở lên của Wikipedia tiếng Việt, bản kết xuất ngày 1/11/2023 @wikipedia. Nó có #so(cn.build.steps.last().tokens / 1e6, le: 1) triệu âm tiết, #so(ds.compression.all.lists) từ khác nhau và #so(ds.compression.all.postings / 1e6, le: 1) triệu cặp (từ, tài liệu). Truy vấn gồm 1.000 truy vấn xếp hạng, một nửa là tên bài, một nửa là đoạn 2 đến 6 âm tiết liền nhau trong thân bài, và 2.000 truy vấn Boole ngẫu nhiên có 2 đến 6 lá. Từ và cụm từ đều lấy từ văn bản thật nên tỷ lệ từ hiếm và từ phổ biến cũng thật.

Thời gian được đo trên máy #may.cpu.split(" @").first().replace("11th Gen Intel(R) Core(TM)", "Intel Core"), 4 nhân, #so(may.ram_gb, le: 1) GB bộ nhớ, Windows 10, Python #may.python, NumPy #may.numpy, Numba #may.numba. Riêng E15 tới E17 đo trên máy Linux có Intel Xeon 2,1 GHz, 4 nhân. N2 và E11 cũng được chạy lại trên máy này và cho đúng các số đã có. Mỗi truy vấn được đo nhiều lượt rồi lấy trung vị. Trước từng truy vấn, bộ nhớ đệm bị xóa để không truy vấn nào hưởng phần mà truy vấn trước đã tính. Báo cáo đọc số liệu tự động từ `experiments/results/`, và `run_all.py` chạy lại tất cả với hạt giống ngẫu nhiên cố định.

== Cấu trúc dữ liệu

#hinh("giao-danh-sach", [E1. Giao trộn và giao nhảy. Bên phải: dải màu là khoảng tứ phân vị trên 30 cặp từ thật.]) <hinh-e1>

#let lech(k) = ds.intersection.real.find(h => h.ratio == k).speedup
Trong E1, khi $B$ dài hơn $A$ nhiều lần, thời gian trộn chững lại vì phải đọc hết $B$, còn thời gian nhảy tiếp tục giảm (@hinh-e1), như Định lý 1.1 và 1.4. Trên các cặp từ thật, nhảy chậm hơn trộn khi hai danh sách dài gần nhau, ngang nhau khi lệch 8 lần, và nhanh gấp #so(lech(16).median, le: 1) lần khi lệch 16 lần. Chương trình chuyển sang nhảy từ tỷ lệ 16 chứ không phải 8, vì ở tỷ lệ 8 còn một phần tư số cặp bị thiệt.

#let xau-bit = ds.compression.all.lists * cn.build.steps.last().documents / 8
E2 thử lưu tập bằng xâu bit. Thời gian của xâu bit không phụ thuộc mật độ (Mệnh đề 2.1), còn thời gian của danh sách tỷ lệ với số phần tử (@hinh-e2). Nếu đã có sẵn hai xâu bit thì phép giao trên chúng thắng từ mật độ khoảng $1\/512$, phép hợp và phép hiệu từ khoảng $1\/256$. Nhưng chỉ mục không giữ sẵn được. Mỗi xâu dài $N$ bit, nên #so(ds.compression.all.lists) từ cần #so(xau-bit / 1e9, le: 1) GB, gấp #so(xau-bit / lu.bytes.ViSearch, le: 0) lần cả chỉ mục nén. Xâu bit vì vậy chỉ dùng cho tập tài liệu còn dùng, phép bù, và phép hợp từ ba danh sách trở lên.

#hinh("mat-do", [E2. Giao hai tập ngẫu nhiên cùng mật độ trong tập nền 100.000 phần tử.]) <hinh-e2>

#let b = ds.compression.all.bits_per_posting
#let dong-nen(ten, h) = (ten, so(h.lists), ..("elias_fano", "vbyte", "roaring", "entropy").map(k => so(h.bits_per_posting.at(k), le: 2)))
Về dung lượng (E3), Elias–Fano gọn nhất ở mọi độ dài (@bang-e3). Trên cả chỉ mục, nó hơn cận dưới $log_2 binom(u, n)\/n$ có #so(b.elias_fano - b.entropy) bit, trong khi Mệnh đề 4.4 bảo đảm không quá 3. VByte luôn tốn ít nhất 8 bit. Roaring @roaring thua ở danh sách ngắn vì phần đầu cố định, mà #phan-tram(ds.compression.groups.first().lists / ds.compression.all.lists, le: 0) số từ chỉ có ở một tài liệu.

#let tra(d) = mo.lookup.at("delta " + str(d))
E4 đem 300 từ gõ sai đi tra trên cây BK với hai bán kính, và cây luôn trả về đúng tập từ của phép quét. Với $delta = 1$, nó chỉ xét #phan-tram(tra(1).visited_share.median) từ điển và mất trung vị #so(tra(1).tree_ms.median) ms, trong khi quét hết mất #so(tra(1).scan_ms.median, le: 0) ms. Với $delta = 2$, phần phải xét lên #phan-tram(tra(2).visited_share.median) và thời gian lên #so(tra(2).tree_ms.median) ms, vì bán kính càng lớn thì bất đẳng thức tam giác càng ít tác dụng. Riêng việc xếp lại các nút trong bộ nhớ theo thứ tự duyệt đã giảm trung vị ở $delta = 1$ từ #so(mo.before_reordering.at("delta 1").tree_ms.median) xuống #so(tra(1).tree_ms.median) ms. Hình dạng cây và số phép tính không đổi, chỉ bớt lần chờ bộ nhớ.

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

#let dang-mau = ("đầu*", "*đuôi", "đầu*đuôi", "*giữa*", "đầu*giữa*đuôi")
#let mot-mau = mau.queries.at("một mẫu")
#let cum-mau = mau.queries.at("mẫu trong cụm từ")
E15 đo phần mở rộng tìm theo mẫu. Chỉ mục FM dựng trong #so(mau.index.seconds, le: 1) giây và chiếm #so(mau.index.bytes.index / 1e6, le: 1) MB, nhỏ hơn cả danh sách từ viết liền nhau (#so(mau.index.bytes.dictionary / 1e6, le: 1) MB). Mỗi ký hiệu tốn #so(mau.index.bits_per_symbol) bit, dưới cận #so(mau.index.entropy + 3) của Mệnh đề 8.2. Cả 1.500 mẫu cho cùng tập từ với một automat hữu hạn viết thẳng từ định nghĩa.

#figure(
  caption: [E15. Tìm từ khớp mẫu trong từ điển #so(mau.index.words) từ (ms), mỗi dạng 300 mẫu cắt từ các từ thật.],
  bang(
    columns: (1fr, auto, auto, auto, auto, auto), align: (left, right, right, right, right, right),
    dau: ([Dạng mẫu], [Số từ khớp], [Đếm], [Tìm, trung vị (tứ phân vị)], [Tìm, p95], [Quét hết]),
    ..dang-mau.map(d => {
      let h = mau.patterns.at(d)
      (raw(d), so(h.matches.median, le: 0), so(h.count_ms.median, le: 3), tv(h.index_ms), so(h.index_ms.p95, le: 1), so(h.scan_ms.median, le: 1))
    }).flatten(),
  ),
) <bang-e15>

Đếm từ khớp mất chừng 0,02 ms ở mọi dạng, còn lại là liệt kê và lọc (@bang-e15). Dạng `*giữa*` khớp hàng nghìn từ nên không nhanh hơn quét là bao. Tính trọn truy vấn có mẫu mất trung vị #so(mot-mau.ms.median, le: 0) ms (p95 #so(mot-mau.ms.p95, le: 0)), trong cụm từ thì #so(cum-mau.ms.median, le: 0) ms. Cả 600 truy vấn thử trùng vét cạn trên #so(mau.queries.documents_checked) văn bản gốc.

== Thời gian truy vấn

#let cham = tre.optimizer.at("mọi truy vấn")
E5 đo riêng tác dụng của bộ tối ưu Boole. Cùng 1.000 truy vấn được tính theo hai cách, một lần đi thẳng theo cây người dùng viết, một lần theo kế hoạch đã tối ưu. Với truy vấn có NOT, kế hoạch tối ưu nhanh gấp #so(tre.optimizer.at("có NOT").speedup.median, le: 1) lần (trung vị) và #so(tre.optimizer.at("có NOT").speedup.p95, le: 1) lần (p95). Chỉ một số ít truy vấn được lợi nhiều. Ngược lại, ở #phan-tram(cham.slower_share) truy vấn thì kế hoạch chậm hơn trên 10%, nhưng mất thêm không quá #so(cham.slower_loss_ms.max, le: 1) ms.

Cả hai chỉ tiêu thời gian của N3 đều đạt (E6, @bang-e6 và @hinh-e6, trái). Truy vấn Boole chậm hơn xếp hạng vì phải tính trọn tập kết quả rồi chấm điểm mọi tài liệu trong đó, còn WAND bỏ qua phần lớn tài liệu. Gõ không dấu chậm hơn gõ đủ dấu vì phải gộp danh sách của mọi dạng có dấu. Chậm nhất là tìm chịu lỗi với $delta = 2$, bởi mỗi từ ngắn có hàng nghìn biến thể. Bước nhận ra tên bài trùng khít được thêm sau lần đo này. So hai bản mã trên máy Linux, nó tốn thêm khoảng 0,06 ms mỗi truy vấn.

Bản trực tuyến được chạy thử tự động ngày 26/12/2026 trên link công khai, bằng Chrome và Firefox trên Linux, Safari trên macOS và hai iPhone giả lập. Mọi thao tác đều đạt. Trong 76 phiên mở mới bằng ba trình duyệt đầu, từ các máy đặt tại Mỹ, kho 100.000 bài mở xong sau 3,0 đến 5,3 giây, còn iPhone giả lập mất chừng 8 giây. Mỗi truy vấn phải tải phần chỉ mục của nó qua mạng nên chậm hơn hẳn bản cài trên máy, trung vị 0,22 giây, p95 1,2 giây.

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

#hai-hinh("do-tre", "lucene", [Trái (E6): phân bố thời gian truy vấn; hai đường đứt là trung vị tối đa mà đề tài cho phép với Boole và với xếp hạng. Phải (E8): thời gian trung vị theo số âm tiết của truy vấn, so với Lucene.]) <hinh-e6>

== Chất lượng nghiệm (M4)

Bài toán tìm $k$ kết quả tốt nhất được giải chính xác (Định lý 5.2). Phép đối chứng N2 xác nhận sai lệch so với nghiệm tối ưu bằng 0 ở mọi truy vấn, với cả hai công thức điểm.

Chọn thứ tự giao thì khó về mặt lý thuyết (Mệnh đề 3.4), nên chương trình dùng quy tắc tham lam là danh sách ngắn trước. E14 đo xem quy tắc ấy cách tối ưu bao xa, trên #so(thu-tu.queries) truy vấn AND của 3 đến #thu-tu.longest từ thật sự đi cùng nhau. Mọi kết quả trung gian được giao thật để biết cỡ, rồi quy hoạch động trên các tập con cho chi phí nhỏ nhất trong mọi thứ tự. Phép đo đếm số bước nên không phụ thuộc máy.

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

Với chi phí trộn, thứ tự tham lam chỉ tốn hơn tối ưu #phan-tram(thu-tu.ratio_to_best.trộn.at("tham lam").mean - 1) tính trung bình và #phan-tram(thu-tu.ratio_to_best.trộn.at("tham lam").max - 1) trong trường hợp tệ nhất (@bang-e14), thấp hơn nhiều so với cận hai lần của Mệnh đề 3.5. Chương trình thật thì được phép nhảy, và khi đó thứ tự quan trọng hơn hẳn. Giao theo thứ tự người dùng gõ có lúc tốn gấp gần hai nghìn lần, còn tham lam trung bình chỉ tốn hơn #phan-tram(thu-tu.ratio_to_best.at("trộn hoặc nhảy").at("tham lam").mean - 1). Cận hai lần không áp dụng cho cách tính này, và trường hợp tệ nhất đo được là #so(thu-tu.ratio_to_best.at("trộn hoặc nhảy").at("tham lam").max) lần.

== Tối ưu hiệu năng và đối sánh với Lucene (R8)

#let ho-so = tang.stages.at("bỏ đếm tham chiếu").profile
#let cham-tb(ten) = so(tang.stages.at(ten).scored.mean, le: 0)
Chỉ dịch sang mã máy thì phép tìm top-10 đã nhanh hơn Python thuần hàng trăm lần. E7 ghi lại hai vòng tối ưu tiếp theo (@bang-e7). Vòng thứ nhất giảm hằng số bằng cách bỏ nhánh rẽ và bộ đếm tham chiếu trong vòng lặp đọc dữ liệu nén (@cai-dat). Sau vòng này, cProfile cho thấy #phan-tram(ho-so.first().share, le: 0) thời gian nằm trong hàm #raw(ho-so.first().function.split(" ").first()), nên vòng thứ hai nhắm vào số tài liệu phải chấm. Nó thay một cận cho cả kho bằng cận cho từng cửa sổ 16 tài liệu, và xét trước những cửa sổ có cận cao nhất (T5). Số tài liệu phải chấm giảm từ #cham-tb("bỏ đếm tham chiếu") xuống #cham-tb("cận theo cửa sổ"). Cỡ cửa sổ 16 có thời gian trung bình thấp nhất khi thử từ 8 tới 256.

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

#let ty = (toc: lu.slower_than_pyserini, jvm: lu.slower_than_jvm, lon: lu.size_ratio)
Ở E8, đối thủ là Lucene gọi qua Pyserini @pyserini như đề tài nêu. Nó nhận thẳng dãy âm tiết do ViSearch tách. Trước khi đo, tập lệnh đối chiếu từng âm tiết ở từng vị trí để chắc rằng hai chỉ mục giống nhau.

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

Trung vị của ViSearch bằng #so(ty.toc) lần Lucene qua Pyserini và #so(ty.jvm) lần Lucene tính riêng trong máy ảo Java (@bang-e8), trong khi đề tài cho phép tới 5 lần. Ở p95 thì ViSearch chậm hơn cả hai. Lucene ổn định hơn trên những truy vấn khó. Nó cũng nhanh hơn hẳn khi truy vấn chỉ có một âm tiết, còn từ hai âm tiết trở lên thì ViSearch nằm giữa hai cách đo Lucene (@hinh-e6, phải). Về dung lượng, chỉ tính những tệp cùng vai trò, chỉ mục của ViSearch bằng #so(ty.lon) lần của Lucene (cho phép 1,5).

== Cập nhật tăng dần

#let truoc = cn.changes.states.at("trước khi đổi")
#let sau = cn.changes.states.at("sau khi xóa thêm " + str(cn.changes.changes) + " tài liệu")
Nạp cả kho mất #so(cn.build.steps.last().seconds, le: 0) giây (E9), kể cả tách từ và mọi lần gộp dọc đường. Thời gian tăng gần tuyến tính theo số âm tiết, khớp với Mệnh đề 7.1. Trên chỉ mục 100.000 tài liệu, thêm một tài liệu mất trung vị #so(cn.changes.add_ms.median, le: 1) ms (p95 #so(cn.changes.add_ms.p95, le: 1)), ghi xuống đĩa thêm #so(cn.changes.write_ms.median, le: 1) ms, xóa mất #so(cn.changes.delete_ms.median, le: 1) ms. Thêm #cn.changes.changes rồi xóa #cn.changes.changes tài liệu, chỉ mục gồm #sau.segments đoạn. Truy vấn khi ấy có trung vị #so(sau.query_ms.median, le: 2) ms so với #so(truoc.query_ms.median, le: 2) ms lúc đầu, vì phải đọc nhiều đoạn.

== Chất lượng kết quả tìm kiếm <chat-luong>

#let hieu = biet.ndcg_minus_lucene
#let khong-cong = hieu.at("ViSearch BM25, không cộng điểm tên bài")
#let chung(ten) = so(biet.systems.at(ten).ndcg10, le: 3)
Phép thử đầu tiên không cần người gán nhãn. Lấy một bài ngẫu nhiên, tạo truy vấn từ chính bài đó theo năm kiểu mô phỏng cách người ta nhớ về một bài, rồi xem bài ấy đứng thứ mấy. E10 dùng phép thử này để chọn công thức cộng điểm tên bài. Công thức được chọn trên một nửa số bài, và trên nửa còn lại nó nâng MRR\@10 từ #so(ten-bai.halves.kiểm.at("không cộng").mean_mrr10, le: 3) lên #so(ten-bai.halves.kiểm.at(dang-dung).mean_mrr10, le: 3). Mẫu ngẫu nhiên hầu như không gặp hai tên bài chỉ khác nhau thứ tự từ, nên cả #trung-tu.queries bài có tên như vậy trong kho được thử riêng. Gõ đúng tên thì bài đứng đầu ở #phan-tram(trung-tu.first.at("đủ từ mới cộng, hệ số 1.0")) trường hợp nếu chỉ cộng $S'$ một lần, và ở #phan-tram(trung-tu.first.at(dang-dung), le: 0) khi cộng hai lần cho tên trùng khít.

E11 so với Lucene trên #so(biet.queries) truy vấn cùng kiểu. Chưa cộng điểm tên bài, nDCG\@10 của ViSearch là #chung("ViSearch BM25, không cộng điểm tên bài"), của Lucene là #chung("Lucene BM25"). Hiệu là #so(khong-cong.mean, le: 4), khoảng tin cậy 95% từ #so(khong-cong.low, le: 4) tới #so(khong-cong.high, le: 4), như phải có khi cùng công thức. Cộng điểm tên bài thì lên #chung("ViSearch BM25"), hoàn toàn nhờ truy vấn dựng từ tên bài.

#let he = ("ViSearch BM25", "Lucene BM25", "ViSearch BM25, câu hỏi gõ không dấu", "ViSearch TF-IDF")
#let bo = ("XQuAD", "MKQA").map(ten => hoi.sets.at(ten))
#let hon = bo.map(b => b.ndcg_minus_lucene.at("ViSearch BM25"))
Truy vấn máy tạo ra chưa phải câu hỏi của người. E16 vì vậy dùng hai bộ câu hỏi công khai có đáp án, do người dịch sang tiếng Việt. XQuAD @xquad có #so(bo.first().questions) câu viết cho từng đoạn trong 240 đoạn văn. Các đoạn được thả vào kho, và chỉ đoạn của câu hỏi mới là đúng. MKQA @mkqa có #so(bo.last().questions) câu người dùng Google đã gõ, kèm đáp án ngắn. Bài nào chứa đáp án thì tính là đúng, nên đây là nhãn yếu.

#figure(
  caption: [E16. Tỷ lệ trả lời đúng ở hạng 1, ở top 10, và nDCG\@10. Trái: XQuAD, phải: MKQA.],
  bang(
    columns: (1fr, ..(auto,) * 6), align: (left, ..(right,) * 6),
    dau: ([Hệ thống], ..([Hạng 1], [Top 10], [nDCG\@10]) * 2),
    ..he.map(ten => (
      ten.replace("câu hỏi gõ", "gõ"), ..bo.map(b => {
        let h = b.systems.at(ten)
        (phan-tram(h.first), phan-tram(h.found10), so(h.ndcg10, le: 3))
      }).flatten(),
    )).flatten(),
  ),
) <bang-e16>

Hiệu nDCG\@10 giữa ViSearch và Lucene là #so(hon.last().mean, le: 4) trên MKQA (khoảng tin cậy 95% từ #so(hon.last().low, le: 4) tới #so(hon.last().high, le: 4)) và #so(hon.first().mean, le: 4) trên XQuAD (từ #so(hon.first().low, le: 4) tới #so(hon.first().high, le: 4)). Cùng công thức mà vẫn lệch vì Lucene nén độ dài tài liệu vào một byte, chẳng hạn 155 thành 152. Khi ViSearch cũng làm tròn như vậy, *cả #so(bo.map(b => b.rounded_equals_lucene).sum()) câu hỏi cho đúng dãy mười kết quả của Lucene*. Đó cũng là một đối chứng độc lập cho cả phần xếp hạng. TF-IDF thua xa (@bang-e16). Nó không xét độ dài nên đoạn văn ngắn bị bài dài lấn át.

#let lai = ("XQuAD", "MKQA").map(ten => vt.sets.at(ten))
E17 thử phần mở rộng còn lại, xếp hạng lai với vectơ. Phân tích ngữ nghĩa ẩn @lsa đổi mỗi tài liệu thành vectơ #vt.dimensions chiều, rồi 100 bài đầu của BM25 được xếp lại theo điểm trộn, với hệ số chọn trên nửa số câu hỏi. Trên nửa còn lại, nDCG\@10 tăng #so(lai.first().gain.mean, le: 3) ở XQuAD (từ #so(lai.first().gain.low, le: 3) tới #so(lai.first().gain.high, le: 3)) nhưng giảm #so(calc.abs(lai.last().gain.mean), le: 3) ở MKQA (từ #so(calc.abs(lai.last().gain.high), le: 3) tới #so(calc.abs(lai.last().gain.low), le: 3)). Lợi cho kiểu câu hỏi này, hại cho kiểu kia, nên cách này không có trong sản phẩm. Quét #so(vt.documents) vectơ chỉ mất #so(vt.scan_ms.median) ms, nên kho cỡ này chưa cần đồ thị HNSW.

#let day-du = goi-y.collections.full
#let loi-go = (
  "quên bật bộ gõ", "thừa một chữ", "đảo hai chữ", "nhầm một chữ",
  "sai dấu thanh", "quên bật bộ gõ và sót một dấu thanh", "thiếu một chữ", "mất dấu và nhầm một chữ",
)
E12 chấm câu gợi ý chính tả. Nguyên tắc là thà im lặng còn hơn sửa oan. Trên kho 100.000 bài, chỉ #phan-tram(day-du.wrongly_corrected.native) câu tiếng Việt và #phan-tram(day-du.wrongly_corrected.foreign) câu có chữ nước ngoài bị sửa oan. Với câu gõ sai, kết quả tùy loại lỗi (@bang-e12). Câu quên bật bộ gõ gần như sửa được hết. Yếu nhất là câu vừa mất dấu vừa nhầm một chữ, sửa sai còn nhiều hơn sửa đúng. Trên kho nhỏ thì sửa được ít hơn, nhưng sửa oan vẫn dưới 2%.

#figure(
  caption: [E12. Tỷ lệ câu gõ sai được gợi ý đúng, hoặc bị gợi ý một câu khác. Số còn lại không có gợi ý.],
  bang(
    columns: (1.25fr, auto, auto, 1.5fr, auto, auto), align: (left, right, right, left, right, right),
    dau: ([Loại lỗi], [Đúng], [Câu khác], [Loại lỗi], [Đúng], [Câu khác]),
    ..range(4).map(i => (loi-go.at(i), loi-go.at(i + 4)).map(ten => {
      let h = day-du.typos.at(ten)
      (ten.replace("quên bật bộ gõ và sót một dấu thanh", "quên bộ gõ, sót dấu thanh"), phan-tram(h.right, le: 0), phan-tram(h.other, le: 0))
    }).flatten()).flatten(),
  ),
) <bang-e12>

#let dong(go, ten) = ich.rows.find(h => h.typed == go and h.feature == ten)
#let khong-dau = dong("không dấu", "tìm cả từ có dấu")
#let thua = dong("đủ dấu", "chịu lỗi gõ, sai 1 chữ")
E13 tắt rồi bật từng tính năng để xem cái nào đáng giữ (@bang-e13). Người gõ không dấu chỉ thiệt chút ít, tìm được bài trong top 10 ở #phan-tram(khong-dau.on.found10) truy vấn, so với #phan-tram(thua.off.found10) khi gõ đủ dấu. BM25 hơn hẳn TF-IDF nên là mặc định. Chịu lỗi có hai mặt. Nó giúp truy vấn gõ sai nhưng làm truy vấn gõ đúng kém đi, vì từ gần giống chen vào, nên được tắt sẵn. Câu gợi ý giúp ngang thế mà gần như vô hại, nên luôn bật.

#figure(
  caption: [E13. Tắt và bật từng tính năng trên #so(ich.queries) truy vấn: tỷ lệ tìm được trong top 10, và MRR\@10.],
  bang(
    columns: (auto, 1fr, auto, auto, auto, auto), align: (left, left, right, right, right, right),
    dau: ([Truy vấn gõ], [Tính năng], [Top 10, tắt], [Top 10, bật], [MRR, tắt], [MRR, bật]),
    ..ich.rows.map(h => (
      h.typed, h.feature, phan-tram(h.off.found10), phan-tram(h.on.found10), so(h.off.mrr10, le: 3), so(h.on.mrr10, le: 3),
    )).flatten(),
  ),
) <bang-e13>

Cuối cùng là N4, phần đánh giá cần nhãn của người. Có #so(gan.topics) truy vấn, mỗi truy vấn kèm một câu mô tả điều cần tìm, để hai người gán độc lập theo ba mức 0, 1, 2. Danh sách cần gán được lập theo cách gộp (_pooling_) @manning, tức là lấy mười kết quả đầu của ViSearch, khi có và khi không cộng điểm tên bài, và của Lucene, cả thảy #so(gan.judgments_per_person) tài liệu. TF-IDF đã được so ở E13 và E16 nên không gộp vào. Thêm nó thì số nhãn phải gán tăng gần gấp đôi.
#if co-nhan [
  #let cl = ket-qua("quality")
  #let hieu = cl.ndcg_minus_lucene
  #cl.agreement.map(h => [#h.a và #h.b gán cùng #so(h.count) tài liệu, kappa bằng #so(h.kappa)]).join([; ]). Trên #so(cl.n_topics) truy vấn có ít nhất một tài liệu liên quan (@bang-n4), nDCG\@10 của ViSearch trừ đi của Lucene là #so(hieu.mean, le: 3), khoảng tin cậy 95% từ #so(hieu.low, le: 3) tới #so(hieu.high, le: 3), còn đề tài yêu cầu không thấp hơn #so(-0.02).

  #figure(
    caption: [N4. Chất lượng trên #so(cl.n_topics) truy vấn có nhãn của hai người, mức liên quan lấy trung bình. Cột cuối: phần top 10 đã gán.],
    bang(
      columns: (1fr, auto, auto, auto, auto), align: (left, right, right, right, right),
      dau: ([Hệ thống], [Precision\@10], [MAP], [nDCG\@10], [Có nhãn]),
      ..cl.systems.map(h => (h.system, so(h.precision, le: 3), so(h.map, le: 3), so(h.ndcg, le: 3), phan-tram(h.judged_ratio, le: 0))).flatten(),
    ),
  ) <bang-n4>
] else [
  *Hai người chưa gán nhãn*, nên báo cáo này chưa có kappa và nDCG\@10 trên nhãn của người. E16 không thay được phần này, vì đề tài đòi nhãn do hai người gán độc lập, và báo cáo cũng không thay bằng nhãn do máy sinh. Cách gán và cách tính nằm trong `docs/huong-dan-gan-nhan.md`.
]
