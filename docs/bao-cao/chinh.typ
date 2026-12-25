// Báo cáo đồ án. Dựng bằng: python docs/build.py

#import "mau.typ": *
#show: khuon

#let dung = ket-qua("correctness")
#let tre = ket-qua("latency")
#let lu = ket-qua("lucene")
#let ds = ket-qua("lists")
#let can-dien(loi) = text(fill: rgb("#b00020"))[\[#loi\]]

// ---- bìa --------------------------------------------------------------------------------
#page(numbering: none)[
  #set align(center)
  #set par(justify: false)
  #text(12pt)[ĐẠI HỌC QUỐC GIA HÀ NỘI \ *TRƯỜNG ĐẠI HỌC VIỆT NHẬT*]
  #v(5.2cm)
  #text(12pt)[Báo cáo đồ án học phần Toán rời rạc \ Đề tài 04]
  #v(0.6cm)
  #text(25pt, weight: "bold")[ViSearch]
  #v(0.1cm)
  #text(16pt)[Máy tìm kiếm văn bản tiếng Việt với chỉ mục ngược]
  #v(3.6cm)
  #table(
    columns: 2, align: left, column-gutter: 1em, row-gutter: 0.2em,
    [Giảng viên hướng dẫn], can-dien[nhóm điền],
    [Nhóm thực hiện], can-dien[nhóm điền họ tên, mã sinh viên],
  )
  #v(1fr)
  #text(12pt)[Hà Nội, tháng 12 năm 2026]
]
#counter(page).update(1)

// ---- tóm tắt ----------------------------------------------------------------------------
#heading(level: 1, numbering: none, outlined: false)[Tóm tắt]

ViSearch là ứng dụng web tìm kiếm trong kho tài liệu tiếng Việt của một nhóm người dùng: nhận tệp PDF, DOCX, TXT; tìm có dấu hoặc không dấu, tìm theo biểu thức AND, OR, NOT và cụm từ, chịu được lỗi gõ; xếp hạng bằng BM25 hoặc TF-IDF; và giải thích vì sao mỗi kết quả được chọn. Lõi tìm kiếm được tự cài hoàn toàn, dựa trên chỉ mục ngược nén bằng mã Elias–Fano.

Mỗi thuật toán của lõi được phát biểu và chứng minh: giao, hợp, hiệu trên danh sách sắp xếp và xâu bit; khử phép NOT bằng luật De Morgan; cận dung lượng của mã nén; tính đúng của thuật toán WAND với cận theo cửa sổ; và cây BK trên khoảng cách Levenshtein có trọng số cho dấu thanh. Ba phần được hình thức hóa bằng Lean 4. Kho thử nghiệm là 100 000 bài Wikipedia tiếng Việt.

#figure(
  caption: [Kết quả chính trên 100 000 văn bản.],
  bang(
    columns: (1.5fr, 1fr, 1fr), align: (left, left, left),
    dau: ([Tiêu chí], [Đề tài yêu cầu], [Kết quả]),
    [Truy vấn Boole trùng vét cạn], [2000 truy vấn], [#so(dung.boolean.equal)/#so(dung.boolean.queries)],
    [Top-10 của WAND trùng vét cạn], [1000 truy vấn], [#so(dung.ranked.bm25.wand_equals_exhaustive)/#so(dung.ranked.bm25.queries), hai công thức],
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

#outline(title: [Mục lục], depth: 2, indent: 1.2em)
#pagebreak()

#include "1-bai-toan.typ"
#include "2-mo-hinh.typ"
#include "3-kien-truc.typ"
#include "4-thuat-toan.typ"
#include "5-cai-dat.typ"
#include "6-san-pham.typ"
#include "7-kiem-thu.typ"
#include "8-thuc-nghiem.typ"
#include "9-doi-chieu.typ"

#bibliography("tham-khao.yml", title: "Tài liệu tham khảo", style: "ieee")

#include "phu-luc.typ"
