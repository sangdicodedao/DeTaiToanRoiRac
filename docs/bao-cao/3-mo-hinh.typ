= Mô hình hóa <mo-hinh>

Trước khi bàn cách tìm cho nhanh, phải nói rõ máy tìm kiếm cần trả về cái gì. Mỗi đối tượng định nghĩa ở đây ứng với một lớp hoặc một hàm trong mã nguồn (@bang-anh-xa).

== Văn bản, kho và chỉ mục ngược

Cùng một chữ tiếng Việt có nhiều cách lưu trong máy. Chữ "ế" là một ký tự, hoặc là "e" kèm hai dấu rời. Có người viết "hòa", có người viết "hoà". ViSearch đưa mọi cách viết về một dạng bằng hai hàm. Hàm $nu$ xử lý cả văn bản: đưa về dạng NFC của Unicode, bỏ ký tự ẩn và sửa chữ "ð" bị gõ thay cho "đ". Dùng hai lần cũng như một, tức $nu(nu(x)) = nu(x)$. Hàm $kappa$ xử lý từng dãy chữ và số viết liền, trả về chữ thường với dấu thanh ở đúng một chỗ, nên "Hoà", "hòa", "HÒA" đều thành "hòa".

Gọi $y_1, ..., y_m$ là các dãy chữ cái và chữ số liền nhau dài nhất trong $nu(x)$. _Phép tách từ_ biến văn bản $x$ thành dãy $"tok"(x) = (kappa(y_1), ..., kappa(y_m))$. Ta gọi mỗi phần tử là một _từ_, dù với tiếng Việt nó chỉ là một âm tiết. Từ ghép như "đại học" thì tìm bằng truy vấn cụm từ, khỏi cần bộ tách từ ghép vốn có sai số.

_Kho_ là tập hữu hạn $D subset NN$ gồm $N$ số hiệu tài liệu. Mỗi tài liệu $d$ gắn với một dãy từ $d[0], d[1], ...$, các từ của tên bài đứng trước rồi tới các từ của nội dung. Độ dài của $d$, viết là $abs(d)$, là số từ của dãy. _Từ điển_ $T$ là tập mọi từ có mặt trong kho, và ta viết $t in d$ nếu $d[i] = t$ với một $i$ nào đó.

Quan hệ "$t$ có trong $d$" là một tập con của $T times D$. Ghi nó theo từng $d$ thì được chính kho văn bản, ghi theo từng $t$ thì được _chỉ mục ngược_ @zobel-moffat. Với mỗi từ $t$, chỉ mục có sẵn tập tài liệu $I(t)$ chứa nó, tập vị trí $P(t, d)$ của nó trong từng tài liệu, số lần xuất hiện $"tf"$ và số tài liệu $"df"$:
$ I(t) = {d in D : t in d}, quad P(t, d) = {i : d[i] = t}, quad "tf"(t, d) = abs(P(t, d)), quad "df"(t) = abs(I(t)). $

== Truy vấn Boole

Mảnh nhỏ nhất của truy vấn là một từ $t$, một từ cho phép sai $delta in {1, 2}$ chữ, một mẫu $p$ có dấu \* thay cho phần chưa nhớ của từ, hoặc một cụm từ trong ngoặc kép. Người dùng ghép các mảnh ấy bằng AND, OR, NOT và ngoặc đơn, theo cú pháp
$ q ::= t space | space t tilde.op delta space | space p space | space “t_0 space t_1 ... t_m” space | space q "AND" q space | space q "OR" q space | space "NOT" q space | space (q) $
Chương trình phân tích truy vấn thành một cây biểu thức (Định nghĩa 3) có lá là từ hoặc cụm từ. Nghĩa của truy vấn $q$ là tập $⟦q⟧ subset.eq D$ các tài liệu thỏa nó, định nghĩa từ lá lên gốc:
$ ⟦t⟧ = union.big_(t' in V(t)) I(t'), quad ⟦“t_0 ... t_m”⟧ = {d : "có" i "để" d[i + r] in V(t_r) "với mọi" r <= m}, $
$ ⟦q_1 "AND" q_2⟧ = ⟦q_1⟧ inter ⟦q_2⟧, quad ⟦q_1 "OR" q_2⟧ = ⟦q_1⟧ union ⟦q_2⟧, quad ⟦"NOT" q⟧ = D without ⟦q⟧. $

Ở đây $V(t)$ là _tập biến thể_ của $t$, gồm những từ được chấp nhận thay cho $t$. Với mức chịu lỗi $delta in {0, 1, 2}$, đó là các từ $t' in T$ có $"ed"(t, t') <= delta$, với $"ed"$ là khoảng cách Levenshtein có trọng số: lỗi chỉ ở dấu thanh tốn $1\/2$, mọi lỗi khác tốn 1 (@t6). Mức 0 chỉ nhận đúng từ đã gõ. Khi tìm không dấu, điều kiện là $"ed"(t, beta(t')) <= delta$, với $beta(t')$ là $t'$ đã bỏ mọi dấu ("trường" thành "truong").

ViSearch chỉ tìm không dấu khi _cả truy vấn_ được gõ không dấu. Người gõ "an toàn" đã gõ dấu ở chữ thứ hai, nên chữ "an" đúng là "an", không phải "ăn" hay "án". Trong ngoặc kép, $delta$ luôn bằng 0. Mẫu $p$ cũng có tập biến thể $V(p)$, gồm các từ $t' in T$ khớp $p$, hoặc có $beta(t')$ khớp $p$ khi tìm không dấu (@mau-fm). Trong cụm từ cũng viết được mẫu.

Truy vấn còn đọc được như một công thức mệnh đề. Mỗi từ $t$ là một biến, mỗi tài liệu $d$ là một phép gán chân trị, trong đó $t$ đúng khi và chỉ khi $t in d$. Khi đó $d in ⟦q⟧$ khi và chỉ khi $d$ làm $q$ đúng. Cách đọc này cho ta luật De Morgan để tối ưu truy vấn, và cả giới hạn của việc ấy (Mệnh đề 3.4).

== Xếp hạng <xep-hang>

Người gõ vài từ rời không cần một tập đúng sai mà cần biết nên đọc bài nào trước. Truy vấn xếp hạng là một tập $Q$ gồm các _đơn vị_, mỗi đơn vị là một từ, một nhóm biến thể hoặc một cụm từ. Đơn vị $t$ có trong tài liệu $d$ góp cho nó $w(t, d)$ điểm, và điểm của tài liệu là tổng $S(d) = sum_(t in Q) w(t, d)$ trên các đơn vị có trong $d$. ViSearch có hai công thức, TF-IDF @sparck-jones và BM25 @robertson-zaragoza:
$ "TF-IDF:" quad w(t, d) = "tf"(t, d) dot ln (N / "df"(t)), quad quad "BM25:" quad w(t, d) = "idf"(t) dot ("tf"(t, d) dot (k_1 + 1)) / ("tf"(t, d) + K_d), $
$ K_d = k_1 (1 - b + b dot abs(d) / A), quad quad "idf"(t) = ln (1 + (N - "df"(t) + "0,5") / ("df"(t) + "0,5")), $
trong đó $A$ là độ dài trung bình của các tài liệu, $k_1 = "1,2"$ và $b = "0,75"$. Cả hai cho điểm cao khi một từ ít gặp trong kho mà lặp nhiều trong bài. BM25 khác ở chỗ từ lặp càng nhiều thì mỗi lần lặp thêm càng ít điểm, và bài dài hơn trung bình bị giảm điểm, vì bài càng dài thì từ nào cũng càng dễ có mặt.

Các biến thể của một từ được gộp lại tính như một từ, và mỗi lần xuất hiện của biến thể cách từ gốc $lambda$ được đếm là $4^(-lambda)$ lần. Nếu tính riêng, một từ rất hiếm chỉ trông gần giống lại được điểm cao.

Hai tài liệu có thể bằng điểm, nên phải quy định tài liệu nào đứng trước. Viết $d prec d'$ ($d$ đứng trước $d'$) nếu $S(d) > S(d')$, hoặc $S(d) = S(d')$ và $d < d'$. Số hiệu không trùng nhau nên đây là thứ tự toàn phần nghiêm ngặt (Định nghĩa 4), $"top"_k$ chỉ có một, và mới so được kết quả cắt tỉa với vét cạn.

Điểm tính trên nội dung chưa đủ khi người dùng gõ tên một bài. Trong kho lớn, bài chính, vốn dài, hay thua một mẩu tin ngắn nhắc tới cùng tên. ViSearch vì vậy có _điểm thưởng tên bài_ $S'(d)$, tính bằng cùng công thức trên một chỉ mục chỉ gồm tên bài. Nếu riêng tên bài đã thỏa truy vấn thì điểm cuối cùng là $F(d) = S(d) + S'(d)$, còn không thì $F(d) = S(d)$. Tên trùng khít truy vấn, tức là gồm đúng các từ ấy theo đúng thứ tự, thì được cộng $2 S'(d)$, vì $S'$ không biết thứ tự và cho "Hoa Kỳ", "Kỳ Hoa" cùng một điểm.

== Phát biểu các bài toán

Với các ký hiệu trên, mỗi yêu cầu của đề tài là một bài toán có đầu vào, đầu ra xác định (@bang-bai-toan).

#figure(
  caption: [Các bài toán phải giải. Cột cuối là số hiệu của phần chứng minh trong @thuat-toan.],
  bang(
    columns: (auto, 1fr, 1.35fr, auto), align: (left, left, left, left),
    dau: ([Mã], [Dữ liệu vào], [Kết quả phải trả về], [Chứng minh]),
    [T1], [Hai danh sách tăng ngặt $A$, $B$], [$A inter B$, $A union B$, $A without B$, tăng ngặt], [1.1–1.5],
    [T2], [Các tập tài liệu viết bằng xâu bit; danh sách vị trí của từng từ], [Kết quả phép toán trên xâu bit; tập tài liệu chứa cụm từ], [2.1, 2.2],
    [T3], [Cây truy vấn $q$], [Kế hoạch cùng ngữ nghĩa, lấy phần bù nhiều nhất một lần; thứ tự giao có chi phí nhỏ], [3.1–3.5],
    [T4], [Dãy tăng ngặt $n$ số thuộc ${0, ..., u-1}$], [Mã nén; phần tử thứ $i$; phần tử nhỏ nhất $>= x$], [4.1–4.4],
    [T5], [Tập đơn vị $Q$, số $k$], [$"top"_k$ theo $S$ hoặc $F$], [5.1–5.4],
    [T6], [Từ $t$, bán kính $delta$], [${t' in T : "ed"(t, t') <= delta}$], [6.1, 6.2],
    [F5], [Chuỗi thao tác thêm, xóa tài liệu], [Chỉ mục trả lời giống hệt chỉ mục dựng lại từ đầu], [7.1, 7.2],
    [Mở rộng], [Mẫu $p$ có dấu \*], [${t' in T : t' "khớp" p}$], [8.1–8.4],
  ),
) <bang-bai-toan>

== Ánh xạ từ thực tiễn sang toán học

@bang-anh-xa đặt cạnh nhau thứ người dùng nhìn thấy, đối tượng toán học phía sau và mô-đun cài đặt nó.

#figure(
  caption: [Mỗi đối tượng thực tiễn, đối tượng toán học tương ứng, và nơi cài đặt trong `visearch/core/`.],
  bang(
    columns: (1.05fr, 1.5fr, auto), align: (left, left, left),
    dau: ([Thực tiễn], [Toán học], [Mã nguồn]),
    [Một tệp văn bản], [Dãy từ $d[0], ..., d[abs(d) - 1]$], [`textproc`],
    [Kho tài liệu còn dùng], [Tập $D$, lưu bằng xâu bit $chi_D$], [`index`, `bitset`],
    ["Từ này có trong những tài liệu nào"], [Tập $I(t)$, lưu bằng danh sách tăng ngặt đã nén], [`segment`, `elias_fano`],
    [Câu hỏi có AND, OR, NOT], [Cây biểu thức trên các phép tập hợp; công thức mệnh đề], [`query`, `optimizer`],
    [Cụm từ trong ngoặc kép], [Giao của các tập địa chỉ đã dời chỗ], [`resolver`],
    [Tính câu hỏi cho nhanh], [Chọn thứ tự giao có chi phí nhỏ], [`optimizer`, `evaluator`],
    [Gõ không dấu, gõ nhầm], [Hình cầu bán kính $delta$ của metric $"ed"$ trong $T$], [`fuzzy`],
    [Chỉ nhớ một phần của từ], [Khoảng hàng trong bảng hậu tố đã xếp của từ điển], [`fm_index`],
    [Kết quả nào nên đứng trước], [Thứ tự toàn phần nghiêm ngặt $prec$; tập $"top"_k$], [`ranking`, `titles`],
    [Thêm, xóa tài liệu], [Dãy đoạn phủ các khoảng số hiệu rời nhau], [`index`, `segment`],
    [Hai người chấm có đồng ý với nhau không], [Hệ số kappa của Cohen], [`metrics`],
  ),
) <bang-anh-xa>

== Ví dụ tính tay <vi-du-tay>

Lấy kho gồm bốn tài liệu không có tên bài: $d_0$ = "nội quy thư viện", $d_1$ = "thư viện mở cửa", $d_2$ = "quy trình mượn sách thư viện", $d_3$ = "viện phí". Độ dài là 4, 4, 6, 2 nên $N = 4$ và $A = 4$. Mọi số tính ở mục này đều được `tests/test_docs.py` tính lại bằng chương trình.

Trong chỉ mục ngược, $I("thư") = {0, 1, 2}$, $I("viện") = {0, 1, 2, 3}$, $I("quy") = {0, 2}$, $I("phí") = {3}$. Theo Định nghĩa 2, đó là các xâu bit 1110, 1111, 1010, 0001.

Với `viện AND NOT quy`, bộ tối ưu tính thẳng hiệu $I("viện") without I("quy") = {1, 3}$ mà không lấy phần bù. Trên xâu bit, xóa khỏi 1111 những bit 1 của 1010 thì còn 0101. Còn `NOT quy AND NOT phí` được luật De Morgan đổi thành $D without (I("quy") union I("phí")) = D without {0, 2, 3} = {1}$, tức một phép hợp và một phần bù thay cho hai phần bù và một phép giao.

Cụm từ "thư viện" thì phải xét cả vị trí. Xếp bốn tài liệu nối tiếp, sau mỗi tài liệu chừa một ô trống, chúng bắt đầu ở các địa chỉ 0, 5, 10, 17. Chữ "thư" ở các địa chỉ 2, 5, 14, còn chữ "viện" ở 3, 6, 15, 17. Dời "viện" về trước một ô được 2, 5, 14, 16. Giao với tập của "thư" còn 2, 5, 14, ứng với vị trí 2 của $d_0$, vị trí 0 của $d_1$ và vị trí 4 của $d_2$.

Giờ xếp hạng "thư quy" theo BM25. Ba tài liệu có chữ "thư" nên $"idf"("thư") = ln(1 + "1,5" \/ "3,5")$, bằng 0,3567. Chữ "quy" chỉ có trong hai nên $"idf"("quy") = ln 2$, bằng 0,6931. Hệ số $K_d$ của $d_0$, $d_1$, $d_2$ là 1,2; 1,2; 1,65. Mỗi từ chỉ xuất hiện một lần trong tài liệu chứa nó nên hệ số tần suất là $"2,2" \/ (1 + K_d)$, bằng 1; 1; 0,8302. Cộng lại được $S(d_0) = "1,0498"$, $S(d_1) = "0,3567"$, $S(d_2) = "0,8716"$, nên thứ tự là $d_0$, $d_2$, $d_1$. Tài liệu $d_2$ có đủ hai từ như $d_0$ nhưng dài hơn nên đứng sau.

Còn lại là gõ nhầm và gõ không dấu. "viên" chỉ khác "viện" ở dấu thanh nên $"ed" = 1\/2$, và với $delta = 1$ thì $V("viên") = {"viện"}$. Truy vấn "thu vien" không có dấu nào, nên $V("thu") = {"thư"}$, $V("vien") = {"viện"}$, và kết quả giống hệt khi gõ "thư viện".
