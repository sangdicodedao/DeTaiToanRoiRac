#let dung = ket-qua("correctness")
#let tre = ket-qua("latency")
#let lu = ket-qua("lucene")
#let ds = ket-qua("lists")
#let hoi = ket-qua("questions").sets

= Tóm tắt

ViSearch là ứng dụng web tìm kiếm văn bản tiếng Việt. Người dùng nạp tệp PDF, DOCX hoặc TXT rồi gõ điều cần tìm, có dấu hay không dấu đều được. Ô tìm kiếm nhận vài từ rời, một cụm từ, một biểu thức AND, OR, NOT, hoặc một mẫu như `th*ng` khi chỉ nhớ một phần của từ. Gõ nhầm thì có câu gợi ý. Kết quả xếp theo BM25 hoặc TF-IDF, kèm lời giải thích vì sao từng bài được chọn. Ứng dụng cài bằng một lệnh, hoặc mở ngay bản trực tuyến có sẵn 100.000 bài Wikipedia tiếng Việt.

- Bản trực tuyến: #link("https://sangdicodedao.github.io/DeTaiToanRoiRac/")
- Mã nguồn: #link("https://github.com/sangdicodedao/DeTaiToanRoiRac")

Phần lõi được viết từ đầu, không dùng thư viện tìm kiếm nào. Nó giữ một chỉ mục ngược nén bằng mã Elias–Fano và đổi mỗi truy vấn thành các phép giao, hợp, hiệu trên những tập tài liệu. Báo cáo chứng minh các phép này đúng, trên danh sách tăng ngặt cũng như trên xâu bit, khử phép NOT bằng luật De Morgan và đưa ra cận dung lượng của mã nén. Phép tìm $k$ kết quả tốt nhất bỏ qua phần lớn tài liệu mà vẫn trả về đúng kết quả của vét cạn. Từ gõ nhầm được tìm bằng cây BK trên một khoảng cách Levenshtein có trọng số riêng cho dấu thanh. Chỉ mục FM, thuộc phần mở rộng, lo các mẫu có dấu \*. Lean 4 đã kiểm lại phần tính đúng của cả sáu bài toán, gồm 43 định lý.

#figure(
  caption: [Kết quả chính trên 100.000 văn bản.],
  bang(
    columns: (1.5fr, 1fr, 1fr), align: (left, left, left),
    dau: ([Tiêu chí], [Đề tài yêu cầu], [Kết quả]),
    [Truy vấn Boole trùng vét cạn], [2.000 truy vấn], [#so(dung.boolean.equal)/#so(dung.boolean.queries)],
    [Top-10 có cắt tỉa trùng vét cạn], [1.000 truy vấn], [#so(dung.ranked.bm25.wand_equals_exhaustive)/#so(dung.ranked.bm25.queries), hai công thức],
    [Thời gian truy vấn Boole], [trung vị < 10 ms], [#so(tre.library.at("Boole, 10 kết quả đầu").median) ms],
    [Thời gian tìm top-10 theo BM25], [trung vị < 30 ms, \ p95 < 200 ms], [#so(tre.library.at("xếp hạng BM25").median) ms, \ #so(tre.library.at("xếp hạng BM25").p95) ms],
    [Như trên, gõ không dấu], [như trên], [#so(tre.library.at("xếp hạng BM25, gõ không dấu").median) ms, \ #so(tre.library.at("xếp hạng BM25, gõ không dấu").p95) ms],
    [Thời gian so với Lucene (Pyserini)], [không quá 5 lần], [#so(lu.slower_than_pyserini) lần],
    [Dung lượng chỉ mục so với Lucene], [không quá 1,5 lần], [#so(lu.size_ratio) lần],
    [Bit mỗi phần tử: Elias–Fano, VByte, Roaring], [báo cáo], [#so(ds.compression.all.bits_per_posting.elias_fano)\; #so(ds.compression.all.bits_per_posting.vbyte)\; #so(ds.compression.all.bits_per_posting.roaring)],
    [nDCG\@10 trừ của Lucene, trên #so(hoi.XQuAD.questions + hoi.MKQA.questions) câu hỏi có sẵn đáp án], [từ −0,02 trở lên], [#so(hoi.XQuAD.ndcg_minus_lucene.at("ViSearch BM25").mean, le: 4) (XQuAD), \ #so(hoi.MKQA.ndcg_minus_lucene.at("ViSearch BM25").mean, le: 4) (MKQA)],
    [Như trên, trên truy vấn có nhãn của hai người], [từ −0,02 trở lên],
    if co-nhan {
      let hieu = ket-qua("quality").ndcg_minus_lucene.mean
      [#so(hieu, le: 3)]
    } else [chưa gán nhãn xong],
  ),
)
