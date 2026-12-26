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
#let biet = ket-qua("known_item")
#let goi-y = ket-qua("suggest")
#let ich = ket-qua("features")
#let gan = ket-qua("pool")
/// Trung vị kèm khoảng tứ phân vị.
#let tv(x, le: 2) = [#so(x.median, le: le) (#so(x.q1, le: le)–#so(x.q3, le: le))]
#let may = lu.machine

= Kiểm thử và thực nghiệm <thuc-nghiem>

== Chiến lược kiểm thử <kiem-thu>

Chứng minh nói về thuật toán, còn thứ chạy trên máy là mã nguồn. Bộ kiểm thử có nhiệm vụ bảo đảm hai thứ khớp nhau, gồm #so(ca.compiled.passed) ca và đi qua #ca.core_branches.covered trên #ca.core_branches.branches nhánh rẽ của lõi, tức #phan-tram(ca.core_branches.covered / ca.core_branches.branches) (đề tài yêu cầu từ 85%). Mỗi lớp kiểm thử bắt một loại lỗi mà các lớp khác bỏ lọt.

*Đối chứng vét cạn.* Tệp `tests/oracle.py` trả lời mọi câu hỏi bằng cách quét toàn bộ văn bản, viết thẳng từ định nghĩa ở @mo-hinh và không dùng cấu trúc dữ liệu nào của lõi. Nó chậm nhưng ngắn, đọc là thấy đúng. Thư viện Hypothesis @hypothesis sinh ngẫu nhiên kho, truy vấn, thao tác thêm xóa rồi so hai bên; khi có sai lệch, nó tự thu nhỏ thành ví dụ ngắn nhất.

*Đối chứng ở quy mô thật (N2).* Kho nhỏ do máy sinh không có những danh sách dài hàng chục nghìn phần tử. Vì vậy `run_correctness.py` đọc lại văn bản gốc của cả #so(dung.documents) tài liệu, không đụng tới chỉ mục, rồi so với câu trả lời của chương trình. Cả #so(dung.boolean.equal)/#so(dung.boolean.queries) truy vấn Boole cho đúng tập kết quả. Top-10 của WAND trùng vét cạn cả thứ tự lẫn từng bit của điểm ở #so(dung.ranked.bm25.wand_equals_exhaustive)/#so(dung.ranked.bm25.queries) truy vấn BM25 và #so(dung.ranked.tfidf.wand_equals_exhaustive)/#so(dung.ranked.tfidf.queries) truy vấn TF-IDF. Ai cũng làm lại được phép so này cho một câu hỏi bất kỳ bằng `run_case.py`: với `("toán học" OR "vật lý") AND nobel AND NOT "hóa học"`, chương trình trả về #so(mot-ca.visearch.found) tài liệu trong #so(mot-ca.visearch.ms, le: 1)~ms; mở lần lượt từng tài liệu mất #so(mot-ca.reading_every_document.seconds, le: 0)~giây và cho đúng #so(mot-ca.reading_every_document.found) tài liệu ấy.

*Bất biến kiểm ngay lúc chạy.* Công cụ trong `tests/invariants.py` dừng chương trình đúng tại dòng `while`, lấy các biến thật và kiểm đúng bất biến đã phát biểu ở @thuat-toan. Ai sửa vòng lặp mà quên sửa chứng minh thì kiểm thử báo. @bang-thuoc-tinh nối từng định lý với thuộc tính được kiểm.

#let tong-db = db.values().map(h => h.mutants).sum()
#let bat-db = db.values().map(h => h.killed).sum()
*Kiểm thử đột biến.* Độ phủ cho biết dòng nào đã chạy, không cho biết kết quả của nó có được kiểm hay không. Tập lệnh `mutation.py` cố ý làm sai từng chỗ nhỏ trong bảy mô-đun của lõi (đổi `<` thành `<=`, cộng 1 vào hằng số, bỏ một lệnh) rồi chạy lại kiểm thử: #so(bat-db) trên #so(tong-db) đột biến bị phát hiện, tức #phan-tram(bat-db / tong-db). Các đột biến còn sống đã được đọc từng cái; chúng chỉ làm chương trình tốn thêm việc hoặc không đổi gì, ví dụ `a[i] < b[j]` thành `<=` sau khi trường hợp bằng nhau đã được xét.

*Những lớp còn lại.* Toàn bộ kiểm thử còn được chạy ở chế độ kiểm biên của Numba, vì mã máy đọc quá cuối mảng thường không báo lỗi. Giao diện được thử bằng 39 luồng thao tác trong trình duyệt thật. Bản trực tuyến được gửi cùng một dãy yêu cầu với bản cài trên máy và phải trả lời giống hệt. GitHub Actions chạy tất cả, kèm kiểm kiểu, chứng minh Lean và Docker, trên Ubuntu và Windows ở mỗi lần cập nhật mã.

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
  ),
) <bang-thuoc-tinh>

== Thiết kế thực nghiệm

#figure(
  caption: [Các câu hỏi mà thực nghiệm phải trả lời.],
  bang(
    columns: (1.5fr, auto, 1.1fr), align: (left, left, left),
    dau: ([Câu hỏi], [Thí nghiệm], [Chỉ số]),
    [Cấu trúc dữ liệu có nhanh và gọn như chứng minh nói không?], [E1–E4], [nano giây và bit mỗi phần tử, phần từ điển phải xét],
    [Truy vấn có đủ nhanh ở quy mô thật không?], [E5, E6], [trung vị, tứ phân vị, p95 (ms)],
    [Nghiệm có đúng, có gần tối ưu không?], [N2, E14], [tỷ lệ trùng vét cạn, tỷ số với chi phí tối ưu],
    [Tối ưu mã giúp được bao nhiêu, so với Lucene thì sao?], [E7, E8], [thời gian, số tài liệu phải chấm, MB],
    [Thêm, xóa một tài liệu tốn bao nhiêu?], [E9], [ms mỗi tài liệu, số đoạn],
    [Kết quả có ích cho người tìm không?], [E10–E13, N4], [nDCG\@10, MRR\@10, MAP, tỷ lệ sửa oan],
  ),
) <bang-cau-hoi>

*Dữ liệu.* 100.000 bài đầu tiên có từ 300 ký tự trở lên của Wikipedia tiếng Việt, bản kết xuất ngày 1/11/2023 @wikipedia: #so(cn.build.steps.last().tokens / 1e6, le: 1) triệu âm tiết, #so(ds.compression.all.lists) từ khác nhau, #so(ds.compression.all.postings / 1e6, le: 1) triệu cặp (từ, tài liệu). Truy vấn gồm 1.000 truy vấn xếp hạng, một nửa là tên bài, một nửa là đoạn 2 đến 6 âm tiết liền nhau trong thân bài, và 2.000 truy vấn Boole ngẫu nhiên có 2 đến 6 lá. Từ và cụm từ đều lấy từ văn bản thật nên tỷ lệ từ hiếm và từ phổ biến cũng thật.

*Cách đo.* Máy đo thời gian: #may.cpu.split(" @").first().replace("11th Gen Intel(R) Core(TM)", "Intel Core"), 4 nhân, #so(may.ram_gb, le: 1) GB bộ nhớ, Windows 10, Python #may.python, NumPy #may.numpy, Numba #may.numba. Mỗi truy vấn được đo nhiều lượt và lấy trung vị; bộ nhớ đệm bị xóa trước từng truy vấn nên không truy vấn nào hưởng phần mà truy vấn trước đã tính. Bảng ghi trung vị, khoảng tứ phân vị trong ngoặc, và p95. Các số liệu được đọc tự động từ `experiments/results/`, và `run_all.py` chạy lại tất cả với hạt giống ngẫu nhiên cố định.

== Cấu trúc dữ liệu

#hinh("giao-danh-sach", [E1. Giao trộn và giao nhảy. Bên phải: dải màu là khoảng tứ phân vị trên 30 cặp từ thật.]) <hinh-e1>

#let lech(k) = ds.intersection.real.find(h => h.ratio == k).speedup
*E1. Trộn hay nhảy.* Khi $B$ dài hơn $A$ nhiều lần, thời gian trộn chững lại vì luôn phải đọc hết $B$, còn thời gian nhảy tiếp tục giảm (@hinh-e1), đúng như Định lý 1.1 và 1.4. Trên các cặp từ thật, nhảy chậm hơn trộn khi hai danh sách dài gần nhau, ngang nhau khi lệch 8 lần, và nhanh gấp #so(lech(16).median, le: 1) lần khi lệch 16 lần. Chương trình chuyển sang nhảy từ tỷ lệ 16: ở tỷ lệ 8, một phần tư số cặp còn bị thiệt.

#let xau-bit = ds.compression.all.lists * cn.build.steps.last().documents / 8
#hinh("mat-do", [E2. Giao hai tập ngẫu nhiên cùng mật độ trong tập nền 100.000 phần tử.]) <hinh-e2>

*E2. Danh sách hay xâu bit.* Thời gian của xâu bit không phụ thuộc mật độ (Mệnh đề 2.1), còn thời gian của danh sách tỷ lệ với số phần tử (@hinh-e2). Nếu đã có sẵn hai xâu bit thì chúng thắng từ mật độ khoảng $1\/256$. Nhưng chỉ mục không thể giữ sẵn: mỗi xâu dài $N$ bit, nên #so(ds.compression.all.lists) từ cần #so(xau-bit / 1e9, le: 1) GB, gấp #so(xau-bit / lu.bytes.ViSearch, le: 0) lần cả chỉ mục nén. Vì vậy xâu bit chỉ dùng cho tập tài liệu còn sống, phép bù, và phép hợp từ ba danh sách trở lên.

#let b = ds.compression.all.bits_per_posting
#let dong-nen(ten, h) = (ten, so(h.lists), ..("elias_fano", "vbyte", "roaring", "entropy").map(k => so(h.bits_per_posting.at(k), le: 2)))
*E3. Nén.* Elias–Fano gọn nhất ở mọi độ dài (@bang-e3). Trên cả chỉ mục, nó chỉ vượt cận dưới $log_2 binom(u, n)\/n$ một khoảng #so(b.elias_fano - b.entropy) bit, trong khi Mệnh đề 4.4 bảo đảm không quá 3. VByte không thể xuống dưới 8 bit. Roaring @roaring thua ở danh sách ngắn vì phần đầu cố định, mà #phan-tram(ds.compression.groups.first().lists / ds.compression.all.lists, le: 0) số từ chỉ có trong một tài liệu.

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

*E4. Cây BK.* Ở cả 600 lượt tra, cây trả về đúng tập từ của phép quét. Bán kính càng lớn thì bất đẳng thức tam giác càng ít tác dụng (@bang-e4). Xếp lại các nút trong bộ nhớ theo thứ tự duyệt, không đổi hình dạng cây, giảm trung vị từ #so(mo.before_reordering.at("delta 1").tree_ms.median) xuống #so(mo.lookup.at("delta 1").tree_ms.median) ms với $delta = 1$: số phép tính y hệt, chỉ bớt lần chờ bộ nhớ.

#figure(
  caption: [E4. Tra 300 từ gõ sai trên cây BK, so với tính khoảng cách tới mọi từ của từ điển.],
  bang(
    columns: (auto, auto, auto, auto, auto), align: (left, right, right, right, right),
    dau: ([Bán kính], [Phần từ điển phải xét], [Trên cây (ms)], [Quét hết (ms)], [Số từ tìm được]),
    ..(1, 2).map(d => {
      let h = mo.lookup.at("delta " + str(d))
      ([$delta = #d$], phan-tram(h.visited_share.median), tv(h.tree_ms), tv(h.scan_ms, le: 1), so(h.matches.median, le: 0))
    }).flatten(),
  ),
) <bang-e4>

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
*E5. Bộ tối ưu Boole.* Cùng 1.000 truy vấn được tính theo hai cách: đi thẳng theo cây người dùng viết, và theo kế hoạch đã tối ưu. Với truy vấn có NOT, kế hoạch tối ưu nhanh gấp #so(tre.optimizer.at("có NOT").speedup.median, le: 1) lần (trung vị) và #so(tre.optimizer.at("có NOT").speedup.p95, le: 1) lần (p95). Ở #phan-tram(cham.slower_share) truy vấn, kế hoạch chậm hơn trên 10%, nhưng nhiều nhất chỉ mất thêm #so(cham.slower_loss_ms.max, le: 1) ms.

*E6. Thời gian trả lời.* Cả hai chỉ tiêu N3 đều đạt (@bang-e6, @hinh-e6). Truy vấn Boole chậm hơn xếp hạng vì phải tính trọn tập kết quả rồi chấm điểm mọi tài liệu trong đó, còn WAND bỏ qua phần lớn tài liệu. Gõ không dấu chậm hơn gõ đủ dấu vì phải gộp danh sách của mọi dạng có dấu. Tìm chịu lỗi với $delta = 2$ chậm nhất vì mỗi từ ngắn có hàng nghìn biến thể.

#hinh("do-tre", [E6. Phân bố thời gian truy vấn trong thư viện lõi. Đường đứt: trung vị tối đa mà đề tài cho phép.]) <hinh-e6>

*Bản trực tuyến* được chạy thử tự động ngày 26/12/2026 trên link công khai bằng Chrome và Firefox trên Linux, Safari trên macOS và hai iPhone giả lập (iOS 18, iOS 26). Mọi thao tác đều đạt. Trong 76 phiên mở mới bằng ba trình duyệt đầu, từ các máy đặt tại Mỹ, kho 100.000 bài mở xong sau 3,0 đến 5,3 giây. Một truy vấn phải tải phần chỉ mục của nó qua mạng, mất trung vị 0,22 giây, p95 1,2 giây, lâu nhất 2,3 giây. Hai iPhone giả lập mở kho sau chừng 8 giây.

== Chất lượng nghiệm (M4)

Đề tài có hai bài toán tối ưu, được xử lý theo hai cách khác nhau.

*Tìm $k$ kết quả tốt nhất* được giải chính xác (Định lý 5.2). Phép đối chứng N2 xác nhận sai lệch so với nghiệm tối ưu bằng 0 ở mọi truy vấn, với cả hai công thức điểm.

*Chọn thứ tự giao* thì khó về mặt lý thuyết (Mệnh đề 3.4), nên chương trình dùng quy tắc tham lam: danh sách ngắn trước. E14 đo khoảng cách tới tối ưu trên #so(thu-tu.queries) truy vấn, mỗi truy vấn là phép AND của 3 đến #thu-tu.longest từ thật sự đi cùng nhau. Mọi kết quả trung gian được giao thật để biết cỡ, rồi quy hoạch động trên các tập con cho chi phí nhỏ nhất trong mọi thứ tự. Phép đo đếm số bước nên không phụ thuộc máy.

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

Với chi phí trộn, thứ tự tham lam chỉ tốn hơn tối ưu #phan-tram(thu-tu.ratio_to_best.trộn.at("tham lam").mean - 1) tính trung bình và #phan-tram(thu-tu.ratio_to_best.trộn.at("tham lam").max - 1) trong trường hợp tệ nhất (@bang-e14), thấp hơn nhiều so với cận hai lần của Mệnh đề 3.5. Khi được phép nhảy, tức cách chương trình thật sự làm, thứ tự càng quan trọng: giao theo thứ tự người dùng gõ có lúc tốn gấp gần hai nghìn lần, còn tham lam trung bình chỉ tốn hơn #phan-tram(thu-tu.ratio_to_best.at("trộn hoặc nhảy").at("tham lam").mean - 1). Cận hai lần không áp dụng cho cách tính này, và trường hợp tệ nhất đo được là #so(thu-tu.ratio_to_best.at("trộn hoặc nhảy").at("tham lam").max) lần.

== Tối ưu hiệu năng và đối sánh với Lucene (R8)

#figure(
  caption: [E7. Các vòng tối ưu của tìm top-10, đo trên cùng 1.000 truy vấn (riêng Python thuần: 5 truy vấn). Cột cuối là trung bình.],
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

*E8. So với Lucene.* Lucene được gọi qua Pyserini @pyserini như đề tài nêu, và nhận thẳng dãy âm tiết do ViSearch tách. Trước khi đo, tập lệnh đối chiếu từng âm tiết ở từng vị trí của hai chỉ mục để chắc rằng hai bên lập chỉ mục cùng một thứ. Trung vị của ViSearch bằng #so(ty.toc) lần Lucene qua Pyserini và #so(ty.jvm) lần Lucene tính riêng trong máy ảo Java; đề tài cho phép tới 5 lần. Ở p95 thì ViSearch chậm hơn cả hai: Lucene ổn định hơn trên những truy vấn khó. Chỉ mục bằng #so(ty.lon) lần (cho phép 1,5), chỉ tính những tệp cùng vai trò. Lucene nhanh hơn hẳn khi truy vấn chỉ có một âm tiết; từ hai âm tiết trở lên, ViSearch nằm giữa hai cách đo Lucene (@hinh-e8).

#hinh("lucene", [E8. Thời gian trung vị theo số âm tiết của truy vấn.]) <hinh-e8>

== Cập nhật tăng dần

#let truoc = cn.changes.states.at("trước khi đổi")
#let sau = cn.changes.states.at("sau khi xóa thêm " + str(cn.changes.changes) + " tài liệu")
*E9.* Nạp cả kho mất #so(cn.build.steps.last().seconds, le: 0) giây, kể cả đọc văn bản, tách từ và mọi lần gộp dọc đường. Thời gian tăng gần như tuyến tính theo số âm tiết (@hinh-e9), phù hợp với chi phí khấu hao của Mệnh đề 7.1; chỗ dốc lên trước mốc 50.000 văn bản là lần gộp ba đoạn thành một. Trên chỉ mục đã có 100.000 tài liệu, thêm một tài liệu mất trung vị #so(cn.changes.add_ms.median, le: 1) ms (p95 #so(cn.changes.add_ms.p95, le: 1)), ghi xuống đĩa thêm #so(cn.changes.write_ms.median, le: 1) ms, xóa một tài liệu mất #so(cn.changes.delete_ms.median, le: 1) ms. Sau khi thêm rồi xóa mỗi thứ #cn.changes.changes tài liệu, chỉ mục gồm #sau.segments đoạn và truy vấn có trung vị #so(sau.query_ms.median, le: 2) ms, so với #so(truoc.query_ms.median, le: 2) ms lúc đầu.

#hinh("lap-chi-muc", [E9. Tổng thời gian nạp theo số âm tiết đã nạp.]) <hinh-e9>

== Chất lượng kết quả tìm kiếm <chat-luong>

*E10, E11. Tìm lại bài đã biết.* Phép thử này không cần người gán nhãn: lấy một bài ngẫu nhiên, tạo truy vấn từ chính bài đó, rồi xem bài đứng thứ mấy. Năm kiểu truy vấn mô phỏng năm cách người ta nhớ về một bài; thứ hạng được chấm bằng nDCG\@10 @jarvelin và MRR\@10, tức trung bình của nghịch đảo thứ hạng. Công thức cộng điểm tên bài được chọn trên một nửa số bài; trên nửa còn lại, nó nâng MRR\@10 từ #so(ten-bai.halves.kiểm.at("không cộng").mean_mrr10, le: 3) lên #so(ten-bai.halves.kiểm.at("đủ từ mới cộng, hệ số 1.0").mean_mrr10, le: 3) (E10).

#let rut-gon(ten) = ten.replace("ViSearch BM25, không cộng điểm tên bài", "không cộng điểm tên")
#let kieu = ("đúng tên", "tên thiếu 1 từ", "tên thêm 2 từ", "3 từ nội dung", "1 từ tên, 2 từ nội dung")
#figure(
  caption: [E11. nDCG\@10 của phép thử tìm lại bài đã biết, #so(biet.queries) truy vấn. Ba cột đầu dựng truy vấn từ tên bài; cột "Lẫn lộn" lấy một từ của tên và hai từ của nội dung.],
  bang(
    columns: (1fr, ..(auto,) * 6), align: (left, ..(right,) * 6),
    dau: ([Hệ thống], [Đúng tên], [Thiếu 1 từ], [Thêm 2 từ], [3 từ nội dung], [Lẫn lộn], [Chung]),
    ..("ViSearch BM25", "ViSearch BM25, không cộng điểm tên bài", "Lucene BM25").map(ten => {
      let h = biet.systems.at(ten)
      (rut-gon(ten), ..kieu.map(k => so(h.ndcg10_by_kind.at(k), le: 3)), so(h.ndcg10, le: 3))
    }).flatten(),
  ),
) <bang-e11>

#let hieu = biet.ndcg_minus_lucene
#let khong-cong = hieu.at("ViSearch BM25, không cộng điểm tên bài")
Khi không cộng điểm tên bài, ViSearch và Lucene cho chất lượng như nhau: hiệu nDCG\@10 là #so(khong-cong.mean, le: 4), khoảng tin cậy 95% từ #so(khong-cong.low, le: 4) tới #so(khong-cong.high, le: 4). Đây là điều phải có, vì hai bên cùng công thức. Phần hơn khi cộng điểm tên bài (#so(hieu.at("ViSearch BM25").mean, le: 3)) đến hoàn toàn từ các truy vấn dựng từ tên bài, nên không được hiểu là "tốt hơn Lucene" nói chung.

#let kho = (("9 bài mẫu", "samples"), ("200 bài", "200"), ("2.000 bài", "2000"), ("100.000 bài", "full"))
#let loi = ("sai dấu thanh", "thiếu một chữ", "thừa một chữ", "nhầm một chữ", "đảo hai chữ", "quên bật bộ gõ")
#figure(
  caption: [E12. Câu gợi ý trên các cỡ kho. Hai cột đầu: tỷ lệ câu gõ đúng bị sửa oan. Sáu cột sau: tỷ lệ câu gõ sai được sửa đúng.],
  bang(
    columns: (auto, ..(1fr,) * 8), align: (left, ..(right,) * 8),
    dau: ([Cỡ kho], [Câu Việt], [Có chữ ngoại], [Sai \ dấu], [Thiếu chữ], [Thừa chữ], [Nhầm chữ], [Đảo chữ], [Quên bộ gõ]),
    ..kho.map(((ten, khoa)) => {
      let h = goi-y.collections.at(khoa)
      (ten, phan-tram(h.wrongly_corrected.native), phan-tram(h.wrongly_corrected.foreign), ..loi.map(l => phan-tram(h.typos.at(l).right, le: 0)))
    }).flatten(),
  ),
) <bang-e12>

*E12. Gợi ý chính tả.* Thà im lặng còn hơn sửa oan: tỷ lệ sửa oan luôn dưới 2%, còn tỷ lệ sửa đúng tăng theo cỡ kho vì kho lớn có nhiều ngữ cảnh làm bằng chứng (@bang-e12).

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

*E13. Mỗi tính năng giúp được bao nhiêu.* Người gõ không dấu chỉ thiệt chút ít: #phan-tram(khong-dau.on.found10) so với #phan-tram(thua.off.found10) khi gõ đủ dấu (@bang-e13). BM25 hơn hẳn TF-IDF, vì TF-IDF không xét độ dài nên thiên về bài dài; do đó BM25 là mặc định. Chịu lỗi giúp truy vấn gõ sai nhưng làm truy vấn gõ đúng kém đi, vì những từ gần giống chen vào, nên nó được tắt sẵn. Câu gợi ý giúp ngang mức đó mà hầu như không gây hại, nên luôn bật.

*N4. Nhãn của người.* #so(gan.topics) truy vấn, mỗi truy vấn kèm một câu mô tả điều cần tìm, được chuẩn bị cho hai người gán độc lập theo ba mức 0, 1, 2. Danh sách cần gán được lập theo cách gộp (_pooling_) @manning: lấy mười kết quả đầu của ba cấu hình ViSearch và của Lucene, trung bình #so(gan.docs_per_topic.mean, le: 1) tài liệu mỗi truy vấn, tức #so(gan.judgments_per_person) nhãn mỗi người. Mức đồng thuận đo bằng hệ số kappa @cohen.
#if co-nhan [
  #let cl = ket-qua("quality")
  #let hai-nguoi = cl.agreement.first()
  #let hieu = cl.ndcg_minus_lucene
  Hai người gán cùng #so(hai-nguoi.count) tài liệu, kappa bằng #so(hai-nguoi.kappa). Trên #so(cl.n_topics) truy vấn có ít nhất một tài liệu liên quan (@bang-n4), nDCG\@10 của ViSearch trừ đi của Lucene là #so(hieu.mean, le: 3), khoảng tin cậy 95% từ #so(hieu.low, le: 3) tới #so(hieu.high, le: 3)\; đề tài yêu cầu không thấp hơn #so(-0.02).

  #figure(
    caption: [N4. Chất lượng trên #so(cl.n_topics) truy vấn có nhãn của hai người, mức liên quan lấy trung bình.],
    bang(
      columns: (1fr, auto, auto, auto, auto), align: (left, right, right, right, right),
      dau: ([Hệ thống], [Precision\@10], [MAP], [nDCG\@10], [Top 10 đã có nhãn]),
      ..cl.systems.map(h => (h.system, so(h.precision, le: 3), so(h.map, le: 3), so(h.ndcg, le: 3), phan-tram(h.judged_ratio, le: 0))).flatten(),
    ),
  ) <bang-n4>
] else [
  *Hai người chưa gán nhãn*, nên báo cáo này chưa có kappa và nDCG\@10 trên nhãn của người, và không thay bằng nhãn do máy sinh. Gán xong, `quality.py report` tính các số đó kèm khoảng tin cậy, và dựng lại báo cáo thì chúng tự hiện ở đây. Các bước nằm trong `docs/huong-dan-gan-nhan.md`.
]
