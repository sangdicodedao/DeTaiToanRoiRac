#let ds = ket-qua("lists")
#let mo = ket-qua("fuzzy")
#let tre = ket-qua("latency")
#let tang = ket-qua("speedup")
#let lu = ket-qua("lucene")
#let cn = ket-qua("updates")
#let ten-bai = ket-qua("title_bonus")
#let biet = ket-qua("known_item")
#let goi-y = ket-qua("suggest")
#let gan = ket-qua("pool")
/// Trung vị kèm khoảng tứ phân vị.
#let tv(x, le: 2) = [#so(x.median, le: le) (#so(x.q1, le: le)–#so(x.q3, le: le))]
#let may = lu.machine

= Thực nghiệm <thuc-nghiem>

== Cách đo

*Dữ liệu.* 100.000 bài đầu tiên có từ 300 ký tự trở lên của Wikipedia tiếng Việt, bản kết xuất ngày 1/11/2023 @wikipedia, giấy phép CC BY-SA 3.0 và GFDL, tải ngày 23/12/2026: #so(cn.build.steps.last().tokens / 1e6, le: 1) triệu âm tiết, #so(ds.compression.all.lists) từ khác nhau, #so(ds.compression.all.postings / 1e6, le: 1) triệu cặp (từ, tài liệu).

*Truy vấn.* 1.000 truy vấn xếp hạng, một nửa là tên bài, một nửa là đoạn 2 đến 6 âm tiết liền nhau trong thân bài; 2.000 truy vấn Boole ngẫu nhiên có 2 đến 6 lá. Từ và cụm từ đều lấy từ văn bản thật nên phân bố từ hiếm và từ phổ biến cũng thật. Các bộ truy vấn được lưu cùng mã nguồn.

*Máy.* #may.cpu.split(" @").first().replace("11th Gen Intel(R) Core(TM)", "Intel Core"), 4 nhân, #so(may.ram_gb, le: 1) GB bộ nhớ, Windows 10, Python #may.python, NumPy #may.numpy, Numba #may.numba. Tệp chỉ mục nằm trong bộ nhớ khi đo.

*Quy tắc.* Mỗi truy vấn được đo nhiều lượt và lấy trung vị. Bộ nhớ đệm bị xóa trước từng truy vấn, nên không truy vấn nào hưởng phần mà truy vấn trước đã tính; người dùng thật thì được hưởng. Bảng ghi trung vị, khoảng tứ phân vị trong ngoặc, và p95. Mọi con số trong chương này được đọc tự động từ `experiments/results/`, và `experiments/run_all.py` chạy lại tất cả với hạt giống ngẫu nhiên cố định.

== Cấu trúc dữ liệu

#hinh("giao-danh-sach", [E1. Giao trộn và giao nhảy. Bên phải: dải màu là khoảng tứ phân vị trên 30 cặp từ thật.]) <hinh-e1>

#let lech(k) = ds.intersection.real.find(h => h.ratio == k).speedup
*E1. Trộn hay nhảy.* Khi $B$ dài hơn $A$ nhiều lần, thời gian trộn chững lại vì luôn phải đọc hết $B$, còn thời gian nhảy tiếp tục giảm (@hinh-e1), đúng như Định lý 1.1 và 1.4. Trên các cặp từ thật, nhảy chậm hơn trộn khi hai danh sách dài gần nhau, ngang nhau khi lệch 8 lần, và nhanh gấp #so(lech(16).median, le: 1) lần khi lệch 16 lần. Chương trình chuyển sang nhảy từ tỷ lệ 16: ở tỷ lệ 8, một phần tư số cặp còn bị thiệt.

#let xau-bit = ds.compression.all.lists * cn.build.steps.last().documents / 8
#hinh("mat-do", [E2. Giao hai tập ngẫu nhiên cùng mật độ trong tập nền 100.000 phần tử.]) <hinh-e2>

*E2. Danh sách hay xâu bit.* Thời gian của xâu bit không phụ thuộc mật độ (Mệnh đề 2.1); thời gian của danh sách tăng tỷ lệ với số phần tử (@hinh-e2). Nếu đã có sẵn hai xâu bit thì chúng thắng từ mật độ khoảng $1\/256$, kể cả khi phải đổi kết quả về danh sách. Nhưng chỉ mục không thể giữ sẵn: mỗi xâu dài $N$ bit, nên cho #so(ds.compression.all.lists) từ phải cần #so(xau-bit / 1e9, le: 1) GB, gấp #so(xau-bit / lu.bytes.ViSearch, le: 0) lần cả chỉ mục nén. Vì vậy ViSearch lưu danh sách nén, tìm thẳng trên đó khi giao với một danh sách ngắn, và chỉ dùng xâu bit cho tập tài liệu còn sống, phép bù, và phép hợp từ ba danh sách trở lên.

#let b = ds.compression.all.bits_per_posting
#let dong-nen(ten, h) = (ten, so(h.lists), ..("elias_fano", "vbyte", "roaring", "entropy").map(k => so(h.bits_per_posting.at(k), le: 2)))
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

*E3. Nén.* Elias–Fano gọn nhất ở mọi độ dài (@bang-e3). Trên cả chỉ mục, nó chỉ vượt cận dưới $log_2 binom(u, n)\/n$ một khoảng #so(b.elias_fano - b.entropy) bit, trong khi Mệnh đề 4.4 bảo đảm không quá 3. VByte không thể xuống dưới 8 bit, nên càng thua ở danh sách dài. Roaring @roaring thua ở danh sách ngắn vì phần đầu tệp cố định, mà ở đây đa số danh sách rất ngắn: #phan-tram(ds.compression.groups.first().lists / ds.compression.all.lists, le: 0) số từ chỉ có trong một tài liệu.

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

*E4. Cây BK.* Ở cả 600 lượt tra, cây trả về đúng tập từ của phép quét. Bán kính càng lớn thì bất đẳng thức tam giác càng ít tác dụng (@bang-e4). Xếp lại các nút trong bộ nhớ theo thứ tự duyệt, không đổi hình dạng cây, giảm trung vị từ #so(mo.before_reordering.at("delta 1").tree_ms.median) xuống #so(mo.lookup.at("delta 1").tree_ms.median) ms với $delta = 1$ và từ #so(mo.before_reordering.at("delta 2").tree_ms.median) xuống #so(mo.lookup.at("delta 2").tree_ms.median) ms với $delta = 2$: số phép tính y hệt, chỉ bớt lần chờ bộ nhớ.

== Tốc độ truy vấn

#let cach-tim = (
  ("Boole, 10 kết quả đầu", "trung vị < 10"),
  ("xếp hạng BM25", "trung vị < 30, p95 < 200"),
  ("xếp hạng BM25, gõ không dấu", "trung vị < 30, p95 < 200"),
  ("xếp hạng TF-IDF", ""),
  ("xếp hạng BM25, chịu lỗi 1", ""),
  ("xếp hạng BM25, chịu lỗi 2", ""),
)
#let cach-tim-rest = ("Boole", "xếp hạng BM25", "xếp hạng BM25, gõ không dấu")
#figure(
  caption: [E6. Thời gian một truy vấn trên 100.000 văn bản (ms). Ba dòng cuối là cả lượt trả lời của máy chủ đang phục vụ, bộ nhớ đệm bật, gồm đọc kho, đoạn trích, giải thích điểm và JSON.],
  bang(
    columns: (1fr, auto, auto, auto, auto), align: (left, right, right, right, left),
    dau: ([Cách tìm], [Trung vị (tứ phân vị)], [p95], [Lớn nhất], [Đề tài yêu cầu]),
    ..cach-tim.map(((ten, yeu-cau)) => {
      let h = tre.library.at(ten)
      (ten, tv(h), so(h.p95), so(h.max, le: 0), yeu-cau)
    }).flatten(),
    ..cach-tim-rest.enumerate().map(((i, ten)) => {
      let h = tre.rest.at(ten)
      (if i == 0 { vach("REST: " + ten) } else { "REST: " + ten }, tv(h), so(h.p95), so(h.max, le: 0), "")
    }).flatten(),
  ),
) <bang-e6>

#let cham = tre.optimizer.at("mọi truy vấn")
*E5. Bộ tối ưu Boole.* Cùng 1.000 truy vấn được tính theo hai cách: đi thẳng theo cây người dùng viết, và theo kế hoạch đã tối ưu. Kết quả luôn trùng nhau. Với truy vấn có NOT, kế hoạch tối ưu nhanh gấp #so(tre.optimizer.at("có NOT").speedup.median, le: 1) lần (trung vị) và #so(tre.optimizer.at("có NOT").speedup.p95, le: 0) lần (p95); với truy vấn không có NOT, lợi ích đến từ thứ tự giao và giao nhảy: #so(tre.optimizer.at("không có NOT").speedup.median, le: 1) và #so(tre.optimizer.at("không có NOT").speedup.p95, le: 0) lần. Ở #phan-tram(cham.slower_share, le: 0) truy vấn, kế hoạch chậm hơn trên 10%, nhưng cái giá nhỏ: trung vị #so(cham.slower_loss_ms.median) ms, nhiều nhất #so(cham.slower_loss_ms.max, le: 1) ms.

*E6. Thời gian trả lời.* Cả hai chỉ tiêu N3 đều đạt (@bang-e6, @hinh-e6). Truy vấn Boole chậm hơn xếp hạng vì phải tính trọn tập kết quả rồi chấm điểm mọi tài liệu trong đó, còn WAND bỏ qua phần lớn tài liệu. Gõ không dấu chậm hơn gõ đủ dấu vì mỗi âm tiết phải gộp danh sách của mọi dạng có dấu trước khi chấm điểm, nhưng vẫn cách xa chỉ tiêu; câu năm âm tiết phổ biến ở @hinh-tim thuộc nhóm chậm nhất. Tìm chịu lỗi với $delta = 2$ chậm nhất vì mỗi từ ngắn có hàng nghìn biến thể.

#hinh("do-tre", [E6. Phân bố thời gian truy vấn trong thư viện lõi. Đường đứt: trung vị tối đa mà đề tài cho phép.]) <hinh-e6>

#figure(
  caption: [E7. Các vòng tối ưu của tìm top-10, đo trên cùng 1.000 truy vấn (riêng Python thuần: 5 truy vấn).],
  bang(
    columns: (1fr, auto, auto, auto, auto), align: (left, right, right, right, right),
    dau: ([Bản], [Trung vị (ms)], [Trung bình (ms)], [p95 (ms)], [Tài liệu phải chấm]),
    ..("Python thuần", "có biên dịch", "bỏ đếm tham chiếu", "cận theo cửa sổ").map(ten => {
      let h = tang.stages.at(ten)
      (ten, ..(h.median, h.mean, h.p95).map(x => so(x, le: if x >= 100 { 0 } else { 3 })), so(h.scored.median, le: 0))
    }).flatten(),
  ),
) <bang-e7>

#let ho-so = tang.stages.at("bỏ đếm tham chiếu").profile
*E7. Hai vòng tối ưu.* Vòng thứ nhất giảm hằng số: bỏ nhánh rẽ và bộ đếm tham chiếu (@vong-lap-nong). Sau vòng này, cProfile cho thấy #phan-tram(ho-so.first().share, le: 0) thời gian nằm trong hàm #raw(ho-so.first().function.split(" ").first()), nên vòng thứ hai nhắm vào số tài liệu phải chấm: thay một cận cho cả kho bằng cận cho từng cửa sổ 16 tài liệu và xét cửa sổ hứa hẹn trước (T5). Cỡ 16 được chọn vì có thời gian trung bình thấp nhất khi thử từ 8 tới 256: nhỏ hơn thì bớt tài liệu phải chấm nhưng tốn công quét bảng cận.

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

*E8. So với Lucene.* Lucene được gọi qua Pyserini @pyserini như đề tài nêu, và nhận thẳng dãy âm tiết do ViSearch tách. Trước khi đo, tập lệnh đối chiếu từng âm tiết ở từng vị trí của hai chỉ mục để chắc rằng hai bên lập chỉ mục cùng một thứ. Trung vị của ViSearch bằng #so(ty.toc) lần Lucene qua Pyserini và #so(ty.jvm) lần Lucene tính riêng trong máy ảo Java; đề tài cho phép tới 5 lần. Ở p95 thì ViSearch chậm hơn cả hai: Lucene ổn định hơn trên những truy vấn khó. Chỉ mục bằng #so(ty.lon) lần (cho phép 1,5). Phần của Lucene chỉ tính những tệp cùng vai trò: danh sách tài liệu, tần suất, vị trí, từ điển và độ dài. Theo độ dài truy vấn (@hinh-e8), Lucene nhanh hơn hẳn khi chỉ có một âm tiết; từ hai âm tiết trở lên, ViSearch nằm giữa hai cách đo Lucene.

#hinh("lucene", [E8. Thời gian trung vị theo số âm tiết của truy vấn.]) <hinh-e8>

== Cập nhật tăng dần

#let truoc = cn.changes.states.at("trước khi đổi")
#let sau = cn.changes.states.at("sau khi xóa thêm " + str(cn.changes.changes) + " tài liệu")
*E9.* Nạp cả kho mất #so(cn.build.steps.last().seconds, le: 0) giây kể cả đọc văn bản, tách từ và mọi lần gộp dọc đường; thời gian tăng gần như tuyến tính theo số âm tiết (@hinh-e9). Trên chỉ mục đã có 100.000 tài liệu, thêm một tài liệu mất trung vị #so(cn.changes.add_ms.median, le: 1) ms (p95 #so(cn.changes.add_ms.p95, le: 1)), ghi xuống đĩa thêm #so(cn.changes.write_ms.median, le: 1) ms, xóa một tài liệu mất #so(cn.changes.delete_ms.median, le: 1) ms. Sau khi thêm rồi xóa mỗi thứ #cn.changes.changes tài liệu, truy vấn có trung vị #so(sau.query_ms.median, le: 3) ms so với #so(truoc.query_ms.median, le: 3) ms lúc đầu, với chỉ mục gồm #sau.segments đoạn.

#hinh("lap-chi-muc", [E9. Tổng thời gian lập chỉ mục khi kho lớn dần tới 100.000 văn bản.]) <hinh-e9>

== Chất lượng kết quả <chat-luong>

*E10, E11. Tìm lại bài đã biết.* Phép thử này không cần người gán nhãn: lấy một bài ngẫu nhiên, tạo truy vấn từ chính bài đó, rồi xem bài đứng thứ mấy. Năm kiểu truy vấn mô phỏng năm cách người ta nhớ về một bài. Công thức cộng điểm tên bài được chọn trên một nửa số bài; trên nửa còn lại, nó nâng MRR\@10 từ #so(ten-bai.halves.kiểm.at("không cộng").mean_mrr10, le: 3) lên #so(ten-bai.halves.kiểm.at("đủ từ mới cộng, hệ số 1.0").mean_mrr10, le: 3) (E10).

#let rut-gon(ten) = ten.replace("ViSearch BM25, không cộng điểm tên bài", "không cộng điểm tên")
#let kieu = ("đúng tên", "tên thiếu 1 từ", "tên thêm 2 từ", "3 từ nội dung", "1 từ tên, 2 từ nội dung")
#figure(
  caption: [E11. nDCG\@10 của phép thử tìm lại bài đã biết, #so(biet.queries) truy vấn.],
  bang(
    columns: (1fr, ..(auto,) * 6), align: (left, ..(right,) * 6),
    dau: ([Hệ thống], [Đúng tên], [Tên thiếu 1 từ], [Tên thêm 2 từ], [3 từ nội dung], [Lẫn lộn], [Chung]),
    ..("ViSearch BM25", "ViSearch BM25, không cộng điểm tên bài", "Lucene BM25").map(ten => {
      let h = biet.systems.at(ten)
      (rut-gon(ten), ..kieu.map(k => so(h.ndcg10_by_kind.at(k), le: 3)), so(h.ndcg10, le: 3))
    }).flatten(),
  ),
) <bang-e11>

#let hieu = biet.ndcg_minus_lucene
#let khong-cong = hieu.at("ViSearch BM25, không cộng điểm tên bài")
Khi không cộng điểm tên bài, ViSearch và Lucene cho chất lượng như nhau: hiệu nDCG\@10 là #so(khong-cong.mean, le: 4), khoảng tin cậy 95% từ #so(khong-cong.low, le: 4) tới #so(khong-cong.high, le: 4). Đây là điều phải có, vì hai bên cùng công thức. Phần hơn khi cộng điểm tên bài (#so(hieu.at("ViSearch BM25").mean, le: 3)) đến hoàn toàn từ các truy vấn dựng từ tên bài, nên không được hiểu là "tốt hơn Lucene" nói chung. Nhãn của người mới trả lời được câu hỏi đó.

*N4. Nhãn của người.* #so(gan.topics) truy vấn, mỗi truy vấn kèm một câu mô tả điều cần tìm, được chuẩn bị cho hai người gán độc lập theo ba mức 0, 1, 2. Danh sách cần gán gộp mười kết quả đầu của ba cấu hình ViSearch và của Lucene, trung bình #so(gan.docs_per_topic.mean, le: 1) tài liệu mỗi truy vấn, tức #so(gan.judgments_per_person) nhãn mỗi người.
#if co-nhan [
  #let cl = ket-qua("quality")
  #let hai-nguoi = cl.agreement.first()
  #let hieu = cl.ndcg_minus_lucene
  Hai người gán cùng #so(hai-nguoi.count) tài liệu, với hệ số kappa của Cohen bằng #so(hai-nguoi.kappa). Trên #so(cl.n_topics) truy vấn có ít nhất một tài liệu liên quan (@bang-n4), nDCG\@10 của ViSearch trừ đi của Lucene là #so(hieu.mean, le: 3), khoảng tin cậy 95% từ #so(hieu.low, le: 3) tới #so(hieu.high, le: 3)\; đề tài yêu cầu không thấp hơn #so(-0.02).

  #figure(
    caption: [N4. Chất lượng trên #so(cl.n_topics) truy vấn có nhãn của hai người, mức liên quan lấy trung bình.],
    bang(
      columns: (1fr, auto, auto, auto, auto), align: (left, right, right, right, right),
      dau: ([Hệ thống], [Precision\@10], [MAP], [nDCG\@10], [Top 10 đã có nhãn]),
      ..cl.systems.map(h => (h.system, so(h.precision, le: 3), so(h.map, le: 3), so(h.ndcg, le: 3), phan-tram(h.judged_ratio, le: 0))).flatten(),
    ),
  ) <bang-n4>
] else [
  *Hai người chưa gán nhãn*, nên báo cáo này chưa có kappa và nDCG\@10 trên nhãn của người, và nhóm không thay bằng nhãn do máy sinh. Gán xong, `quality.py report` tính các số đó kèm khoảng tin cậy, và dựng lại báo cáo thì chúng tự hiện ở đây. Các bước nằm trong `docs/huong-dan-gan-nhan.md`.
]

#let kho = (("9 bài mẫu", "samples"), ("20 bài", "20"), ("200 bài", "200"), ("2.000 bài", "2000"), ("100.000 bài", "full"))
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
