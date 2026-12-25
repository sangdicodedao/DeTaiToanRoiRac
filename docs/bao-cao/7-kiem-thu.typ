#let ca = ket-qua("tests")
#let db = ket-qua("mutation")
#let mo-dun = ("setops", "optimizer", "fuzzy", "elias_fano", "ranking", "snippet", "textproc")
#let dung = ket-qua("correctness")
#let mot-ca = ket-qua("case")

= Kiểm thử và chứng minh bằng máy <kiem-thu>

Chứng minh nói về thuật toán, còn thứ chạy trên máy là mã nguồn. Chương này trình bày cách nhóm bảo đảm hai thứ đó khớp nhau, bằng những phép kiểm mà mỗi phép bắt được một loại lỗi mà các phép khác bỏ lọt.

== Các lớp kiểm thử

Bộ kiểm thử có #so(ca.compiled.passed) ca, chạy hết trong #so(ca.compiled.seconds / 60, le: 1) phút. Khi tắt biên dịch để đếm, chúng đi qua #ca.core_branches.covered trên #ca.core_branches.branches nhánh rẽ của lõi, tức #phan-tram(ca.core_branches.covered / ca.core_branches.branches) (đề tài yêu cầu từ 85%).

*Đối chứng vét cạn.* Tệp `tests/oracle.py` trả lời mọi câu hỏi bằng cách quét toàn bộ văn bản, viết thẳng từ định nghĩa ở @mo-hinh và không dùng cấu trúc dữ liệu nào của lõi. Nó chậm nhưng ngắn, nên đọc là thấy đúng. Thư viện Hypothesis @hypothesis sinh ngẫu nhiên kho, truy vấn, thao tác thêm xóa rồi so hai bên; khi có sai lệch, nó tự thu nhỏ thành ví dụ ngắn nhất.

*Bất biến kiểm ngay lúc chạy.* Chứng minh ở @thuat-toan nói về các biến `i`, `j`, `k` ở đầu mỗi vòng lặp. Công cụ trong `tests/invariants.py` dùng cơ chế giám sát của Python 3.12 để dừng đúng tại dòng `while`, lấy các biến thật và kiểm đúng bất biến đã phát biểu. Nếu ai đó sửa vòng lặp mà quên sửa chứng minh, kiểm thử sẽ báo. @bang-thuoc-tinh liệt kê các thuộc tính ứng với từng định lý.

#figure(
  caption: [Mỗi định lý ứng với ít nhất một thuộc tính được kiểm trên dữ liệu ngẫu nhiên.],
  bang(
    columns: (auto, 1fr, auto), align: (left, left, left),
    dau: ([Định lý], [Thuộc tính được kiểm], [Tệp kiểm thử]),
    [1.1–1.3], [Bất biến (i), (ii) ở mọi vòng lặp; số vòng không quá $|A| + |B|$; kết quả bằng phép toán trên `set`], [`test_setops`],
    [1.4], [Bất biến của hai pha nhảy và tìm nhị phân; số bước theo logarit với mọi khoảng cách], [`test_setops`],
    [2.1, 2.2], [Xâu bit bằng `set`; cụm từ bằng quét văn bản], [`test_bitset`, `test_index`],
    [3.1, 3.2], [Kế hoạch giữ ngữ nghĩa trên cây truy vấn ngẫu nhiên; không còn NOT; tối ưu lần hai không đổi gì], [`test_optimizer`],
    [4.1–4.3], [Kích thước đúng công thức và không vượt cận; tìm trên dữ liệu nén bằng quét danh sách], [`test_elias_fano`, `test_vbyte`],
    [5.1–5.4], [Cận vẫn đúng khi độ dài trung bình đổi; WAND trùng vét cạn từng bit của điểm; bất biến của đống; cộng điểm tên bài trùng với chấm hết], [`test_ranking`, `test_titles`],
    [6.1, 6.2], [Ba tiên đề metric; bất biến của bảng quy hoạch động; cây BK trả về đúng tập từ của phép quét], [`test_fuzzy`],
    [7.1, 7.2], [Số đoạn theo logarit; chỉ mục sau chuỗi thêm xóa ngẫu nhiên trùng chỉ mục dựng lại], [`test_index`],
  ),
) <bang-thuoc-tinh>

*Đối chứng ở quy mô thật (N2).* Kho nhỏ do máy sinh không có những danh sách dài hàng chục nghìn phần tử. Vì vậy `run_correctness.py` đọc lại văn bản gốc của cả #so(dung.documents) tài liệu, không đụng tới chỉ mục, và so với câu trả lời của chương trình: #so(dung.boolean.equal)/#so(dung.boolean.queries) truy vấn Boole ngẫu nhiên cho đúng tập kết quả; #so(dung.ranked.bm25.wand_equals_exhaustive)/#so(dung.ranked.bm25.queries) truy vấn BM25 và #so(dung.ranked.tfidf.wand_equals_exhaustive)/#so(dung.ranked.tfidf.queries) truy vấn TF-IDF có top-10 của WAND trùng vét cạn cả thứ tự lẫn từng bit của điểm. Điểm đó cũng trùng với công thức tính trên văn bản gốc, kể cả khi cộng điểm tên bài.

*Một ca làm trọn.* Tập lệnh `run_case.py` làm lại phép so đó cho một câu hỏi bất kỳ. Với `("toán học" OR "vật lý") AND nobel AND NOT "hóa học"`, chương trình trả về #so(mot-ca.visearch.found) tài liệu trong #so(mot-ca.visearch.ms, le: 1)~ms. Hàm `holds` viết thẳng định nghĩa của từng phép, mở từng tài liệu trong cả kho, mất #so(mot-ca.reading_every_document.seconds, le: 0)~giây và cho đúng #so(mot-ca.reading_every_document.found) tài liệu ấy: thừa #mot-ca.extra.len(), thiếu #mot-ca.missing.len().

*Truy cập ngoài mảng.* Mã máy đọc quá cuối mảng thường không báo lỗi mà vẫn có thể ra kết quả đúng nhờ may mắn; việc này đã xảy ra một lần trong dự án. Do đó toàn bộ kiểm thử còn được chạy ở chế độ kiểm biên của Numba.

*Giao diện.* Các luồng thao tác chính được chạy trong trình duyệt thật, và mọi tệp JavaScript được kiểm cú pháp.

== Kiểm thử đột biến

Độ phủ cho biết dòng nào đã được chạy, không cho biết kết quả của nó có được kiểm hay không. Tập lệnh `mutation.py` cố ý làm sai từng chỗ nhỏ trong mã (đổi `<` thành `<=`, `+` thành `-`, cộng 1 vào hằng số, bỏ một lệnh) rồi chạy lại kiểm thử. Một đột biến còn sống nghĩa là không ai phát hiện chỗ sai đó.

#figure(
  caption: [Kết quả kiểm thử đột biến trên bảy mô-đun của lõi.],
  bang(
    columns: (auto, auto, auto, auto), align: (left, right, right, right),
    dau: ([Mô-đun], [Số đột biến], [Bị phát hiện], [Tỷ lệ]),
    ..mo-dun.map(ten => (raw(ten), so(db.at(ten).mutants), so(db.at(ten).killed), phan-tram(db.at(ten).score))).flatten(),
    vach[Tổng], so(db.values().map(h => h.mutants).sum()), so(db.values().map(h => h.killed).sum()),
    phan-tram(db.values().map(h => h.killed).sum() / db.values().map(h => h.mutants).sum()),
  ),
) <bang-dot-bien>

*Đọc từng đột biến còn sống.* Lượt chạy trước để sót 111 đột biến, và một phần trong số đó chỉ ra lỗ hổng thật của bộ kiểm thử: chưa ca nào có nhiều tài liệu cùng điểm 0 trong TF-IDF, chưa ca nào mà những cửa sổ tốt nhất toàn tài liệu đã xóa, chưa ca nào có từ chỉ xuất hiện ở đoạn chỉ mục sau, và cách chọn đầu câu của đoạn trích mới được kiểm sơ sài. Mười hai ca được viết thêm cho những chỗ đó (không ca nào lộ ra lỗi trong mã) và ba điều kiện thừa được bỏ khỏi lõi. Các đột biến còn lại không làm câu trả lời nào sai (@bang-dot-bien-song).

// Bảng dưới được phân loại bằng cách đọc mã, nên phải đọc lại nếu số đột biến sống thay đổi.
#assert.eq(db.values().map(h => h.mutants - h.killed).sum(), 76)
#figure(
  caption: [Lý do 76 đột biến còn sống không làm sai câu trả lời nào.],
  bang(
    columns: (1fr, auto, 1.1fr), align: (left, right, left),
    dau: ([Lý do], [Số], [Ví dụ]),
    [Hai vế của phép so sánh không bao giờ bằng nhau, hoặc khi bằng nhau thì hai nhánh cho cùng kết quả], [30], [`a[i] < b[j]` thành `<=`, sau khi trường hợp bằng đã được xét],
    [Chỉ làm thừa việc hoặc cấp thừa bộ nhớ], [18], [`break` thành `continue` khi mọi con trỏ phía sau đã ra khỏi cửa sổ],
    [Giá trị canh, hoặc giá trị không ai đọc], [16], [Dấu hiệu "không có nút con" từ `-1` thành `-2`],
    [Tham số về tốc độ và trình bày], [7], [Cửa sổ của WAND từ 16 thành 32 tài liệu],
    [Lời tự kiểm hai dãy dài bằng nhau, luôn đúng], [5], [`strict=True` của `zip` thành `False`],
  ),
) <bang-dot-bien-song>

== Rà soát độc lập

Sau khi bản đầu hoàn thành, bốn lượt rà soát độc lập được giao nhiệm vụ tìm cách làm hỏng chương trình: một cho lõi, một cho dịch vụ và kho dữ liệu, một cho giao diện, một đối chiếu với đề bài. Kết quả là 111 phát hiện, trong đó 8 nghiêm trọng, 39 mức vừa và 64 mức nhỏ; 109 phát hiện tái hiện được. Lõi không có lỗi nào về tính đúng của thuật toán, nhưng có những lỗi mà chứng minh không nói tới:

- _Đúng mà vô ích._ Đoạn trích chứa đủ từ khóa như đặc tả, nhưng 75% kết thúc ngay tại từ khóa, nên người đọc không thấy phần quan trọng nằm sau nó.
- _Tốt trên kho lớn, hại trên kho nhỏ._ Câu gợi ý chính tả dùng tần suất của từ làm bằng chứng. Với 100.000 bài nó hầu như không sai, nhưng với 9 tài liệu mẫu nó sửa oan 69,5% số câu gõ đúng. Bản mới đòi bằng chứng từ ngữ cảnh (E12).
- _Đúng nhưng dễ vỡ._ Hai chuỗi liền dài 60.000 ký tự trong một tệp tải lên làm cây BK mất 25 giây để tính khoảng cách giữa chúng; hết đĩa đúng lúc ghi thì lần lưu sau coi tệp dở là tệp tốt.
- _Sai lặng lẽ._ Ngoặc kép cong do Word tự đổi không được hiểu là cụm từ, và người dùng không được báo.

Mỗi phát hiện được sửa kèm một ca kiểm thử trượt trên mã cũ và đạt trên mã mới, rồi được một lượt kiểm tra khác chạy lại. Các con số ở mục này đo trên phiên bản trước khi sửa và được chép lại từ `docs/nhat-ky.md`; mã đã nộp không còn những lỗi đó nên không đo lại được.

== Hình thức hóa bằng Lean 4 <lean>

Ba phần then chốt được viết lại và chứng minh bằng Lean 4 @lean4 trong thư mục `lean/`, khoảng 1.100 dòng, không dùng thư viện ngoài và không có `sorry` (@bang-lean).

Tập lệnh `lean/check.py` dựng lại mọi chứng minh rồi hỏi Lean xem từng định lý dựa trên tiên đề nào; chỉ ba tiên đề chuẩn của Lean được chấp nhận, nên một chỗ `sorry` không thể lọt qua. Chứng minh đúng về một mô hình sai thì vô nghĩa, nên `lean/compare.py` còn đưa cùng dữ liệu ngẫu nhiên vào mô hình Lean và mã Python: 5.000 cặp dãy, 6.000 truy vấn trên chỉ mục thật có xóa tài liệu, 1.200 lượt tìm trên cây BK. Hai bên trả lời giống nhau ở mọi ca.

#figure(
  caption: [Các định lý chính đã được Lean kiểm tra.],
  bang(
    columns: (auto, auto, 1fr), align: (left, left, left),
    dau: ([Tên trong Lean], [Ứng với], [Nội dung]),
    [`intersectMerge_correct`, \ `unionMerge_correct`, \ `differenceMerge_correct`], [Định lý 1.1–1.3], [Với hai dãy số nguyên tăng ngặt, kết quả tăng ngặt và có đúng các phần tử của $A inter B$, $A union B$, $A without B$],
    [`intersectSteps_le`, \ và hai định lý tương tự], [Định lý 1.1–1.3], [Số vòng lặp không quá $|A| + |B|$],
    [`optimize_correct`, \ `optimize_sign`], [Định lý 3.1], [Kế hoạch kèm dấu có đúng ngữ nghĩa của truy vấn],
    [`search_correct`], [Định lý 1.1–1.3 và 3.1], [Tối ưu rồi trộn các danh sách cho đúng tập #box[$[| q |]$]],
    [`interAll_perm`, \ `intersectAll_perm`, \ `intersectAll_sort`], [Mệnh đề 3.3], [Đổi thứ tự giao không đổi kết quả],
    [`BKTree.search_build`], [Định lý 6.2], [Tìm trên cây dựng bằng cách chèn dần trả về đúng các từ cách $q$ không quá $r$, với mọi metric nhận giá trị tự nhiên],
  ),
) <bang-lean>

*Giới hạn.* Lean chứng minh trên danh sách số nguyên của Lean, không phải trên mảng NumPy hay mã máy. Phép AND và OR trong mô hình có hai vế, còn mã Python gộp nhiều vế. Giao nhảy, xâu bit, tìm trên dữ liệu nén và WAND chỉ có chứng minh trên giấy cùng kiểm thử. Định lý về cây BK nhận ba tiên đề metric làm giả thiết; việc khoảng cách Levenshtein có trọng số thỏa chúng là Định lý 6.1, chứng minh trên giấy.
