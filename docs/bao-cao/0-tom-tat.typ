#let dung = ket-qua("correctness")
#let tre = ket-qua("latency")
#let lu = ket-qua("lucene")
#let ds = ket-qua("lists")

= Tóm tắt

ViSearch là ứng dụng web tìm kiếm trong kho tài liệu tiếng Việt: nhận tệp PDF, DOCX, TXT; tìm có dấu hoặc không dấu, theo biểu thức AND, OR, NOT và cụm từ; chịu được lỗi gõ; xếp hạng bằng BM25 hoặc TF-IDF; và cho thấy vì sao mỗi kết quả được chọn. Ứng dụng cài và chạy bằng một lệnh; một bản trực tuyến chạy ngay trong trình duyệt, kèm sẵn 100.000 bài Wikipedia tiếng Việt.

- Bản trực tuyến: #link("https://sangdicodedao.github.io/DeTaiToanRoiRac/")
- Mã nguồn: #link("https://github.com/sangdicodedao/DeTaiToanRoiRac")

Lõi tìm kiếm được tự cài hoàn toàn trên một chỉ mục ngược nén bằng mã Elias–Fano. Mỗi thuật toán của lõi được phát biểu và chứng minh: giao, hợp, hiệu trên danh sách tăng ngặt và trên xâu bit; khử phép NOT bằng luật De Morgan; cận dung lượng của mã nén; tính đúng của phép tìm $k$ kết quả tốt nhất có cắt tỉa; cây BK trên khoảng cách Levenshtein có trọng số cho dấu thanh. Ba phần được hình thức hóa bằng Lean 4. Mọi kết quả sau đây đo trên 100.000 văn bản.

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
    [nDCG\@10 trên truy vấn có nhãn của người], [kém Lucene không quá 0,02],
    if co-nhan {
      let hieu = ket-qua("quality").ndcg_minus_lucene.mean
      [#if hieu >= 0 [hơn] else [kém] #so(calc.abs(hieu), le: 3)]
    } else [chưa có nhãn của người],
  ),
)
