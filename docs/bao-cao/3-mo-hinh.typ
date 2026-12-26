= Mô hình hóa <mo-hinh>

Chương này phát biểu bài toán bằng ngôn ngữ tập hợp. Mọi định lý ở @thuat-toan nói về các đối tượng được định nghĩa ở đây, và mỗi đối tượng ứng với một lớp hoặc một hàm trong mã nguồn (@bang-anh-xa).

== Văn bản, kho và chỉ mục ngược

Một chữ tiếng Việt có thể được mã hóa theo nhiều cách: "ế" là một ký tự, hoặc là "e" kèm hai dấu rời; "hoà" và "hòa" chỉ khác chỗ đặt dấu. Hai hàm đưa mọi cách viết về một dạng. Hàm $nu$ đưa văn bản về dạng dựng sẵn NFC của Unicode, bỏ ký tự không hiện ra và sửa chữ "ð" bị gõ thay cho "đ"; nó lũy đẳng, tức $nu(nu(x)) = nu(x)$. Hàm $kappa$ nhận một dãy chữ và số viết liền, trả về dạng chữ thường với dấu thanh đặt ở đúng một chỗ: "Hoà", "hòa", "HÒA" đều có ảnh là "hòa".

Gọi $y_1, ..., y_m$ là các dãy chữ cái và chữ số liền nhau dài nhất trong $nu(x)$. _Phép tách từ_ cho dãy $"tok"(x) = (kappa(y_1), ..., kappa(y_m))$. Mỗi phần tử của dãy gọi là một _từ_; với tiếng Việt, đó là một âm tiết. Từ ghép như "đại học" được tìm bằng truy vấn cụm từ, nên không cần bộ tách từ ghép, vốn có sai số riêng.

_Kho_ là tập hữu hạn $D subset NN$ gồm $N$ số hiệu tài liệu. Mỗi tài liệu $d$ gắn với dãy từ $d[0], d[1], ...$ gồm các từ của tên bài rồi tới các từ của nội dung; số từ của dãy, viết là $abs(d)$, gọi là độ dài của $d$. _Từ điển_ $T$ là tập mọi từ có mặt trong kho. Viết $t in d$ nếu $d[i] = t$ với một $i$ nào đó. Quan hệ "$t$ có trong $d$" là một tập con của $T times D$. Lưu nó theo $d$ thì được chính kho văn bản; lưu theo $t$ thì được _chỉ mục ngược_ @zobel-moffat, kèm vị trí và tần suất:
$ I(t) = {d in D : t in d}, quad P(t, d) = {i : d[i] = t}, quad "tf"(t, d) = abs(P(t, d)), quad "df"(t) = abs(I(t)). $

== Truy vấn Boole

Với $t$ là một từ, $delta in {1, 2}$ và $p$ là một mẫu, tức một từ có dấu \* thay cho phần chưa nhớ, truy vấn được viết theo cú pháp
$ q ::= t space | space t tilde.op delta space | space p space | space “t_0 space t_1 ... t_m” space | space q "AND" q space | space q "OR" q space | space "NOT" q space | space (q) $
rồi được phân tích thành một cây biểu thức (Định nghĩa 3) có lá là từ hoặc cụm từ. Ngữ nghĩa $⟦q⟧ subset.eq D$ được định nghĩa từ lá lên gốc:
$ ⟦t⟧ = union.big_(t' in V(t)) I(t'), quad ⟦“t_0 ... t_m”⟧ = {d : "có" i "để" d[i + r] in V(t_r) "với mọi" r <= m}, $
$ ⟦q_1 "AND" q_2⟧ = ⟦q_1⟧ inter ⟦q_2⟧, quad ⟦q_1 "OR" q_2⟧ = ⟦q_1⟧ union ⟦q_2⟧, quad ⟦"NOT" q⟧ = D without ⟦q⟧. $

$V(t)$ là _tập biến thể_ của $t$. Gọi $beta(t)$ là $t$ sau khi bỏ mọi dấu ("trường" thành "truong"), và $"ed"$ là khoảng cách Levenshtein có trọng số: lỗi chỉ ở dấu thanh tốn $1\/2$, mọi lỗi khác tốn 1 (@t6). Với mức chịu lỗi $delta in {0, 1, 2}$, tập $V(t)$ gồm các từ $t' in T$ có $"ed"(t, t') <= delta$\; khi tìm không dấu thì thay $t'$ trong $"ed"$ bằng $beta(t')$. Tìm không dấu chỉ dùng khi _cả truy vấn_ được gõ không dấu: người gõ "an toàn" đã gõ dấu ở chữ thứ hai, nên chữ "an" đúng là "an", không phải "ăn" hay "án". Trong ngoặc kép, $delta$ luôn bằng 0. Với mẫu $p$, $V(p)$ gồm các từ $t' in T$ khớp $p$, hoặc có $beta(t')$ khớp $p$ khi tìm không dấu (@mau-fm); mẫu cũng đứng được trong ngoặc kép.

Có thể nhìn mỗi tài liệu $d$ như một phép gán chân trị: biến mệnh đề $t$ đúng khi và chỉ khi $t in d$. Khi đó $d in ⟦q⟧$ khi và chỉ khi $d$ làm công thức $q$ đúng. Cách nhìn này cho phép dùng luật De Morgan để tối ưu truy vấn, và cũng cho thấy giới hạn của việc tối ưu (Mệnh đề 3.4).

== Xếp hạng <xep-hang>

Truy vấn xếp hạng là một tập đơn vị $Q$; mỗi đơn vị là một từ, một nhóm biến thể hoặc một cụm từ. Điểm của tài liệu là tổng $S(d) = sum_(t in Q) w(t, d)$ trên các đơn vị có trong $d$, theo TF-IDF @sparck-jones hoặc BM25 @robertson-zaragoza:
$ "TF-IDF:" quad w(t, d) = "tf"(t, d) dot ln (N / "df"(t)), quad quad "BM25:" quad w(t, d) = "idf"(t) dot ("tf"(t, d) dot (k_1 + 1)) / ("tf"(t, d) + K_d), $
$ K_d = k_1 (1 - b + b dot abs(d) / A), quad quad "idf"(t) = ln (1 + (N - "df"(t) + "0,5") / ("df"(t) + "0,5")), $
trong đó $A$ là độ dài trung bình của các tài liệu, $k_1 = "1,2"$ và $b = "0,75"$. Một nhóm biến thể được tính như một từ: mỗi lần xuất hiện của biến thể cách từ gốc $lambda$ được đếm là $4^(-lambda)$ lần. Nhờ vậy một từ hiếm do gõ nhầm mà khớp không được điểm cao một cách giả tạo.

_Thứ tự kết quả._ Viết $d prec d'$ ($d$ đứng trước $d'$) nếu $S(d) > S(d')$, hoặc $S(d) = S(d')$ và $d < d'$. Đây là thứ tự toàn phần nghiêm ngặt (Định nghĩa 4) vì hai tài liệu khác nhau có số hiệu khác nhau. Do đó $"top"_k$ được xác định duy nhất, và câu "thuật toán cắt tỉa cho đúng kết quả của vét cạn" có nghĩa chính xác.

_Điểm thưởng tên bài._ Trong kho lớn, bài chính, vốn dài, hay thua một mẩu tin ngắn nhắc tới cùng tên. Vì vậy điểm cuối cùng là $F(d) = S(d) + S'(d)$ nếu riêng tên bài đã thỏa truy vấn, và $F(d) = S(d)$ nếu không, với $S'(d)$ là điểm cùng công thức tính trên một chỉ mục riêng gồm các tên bài. Tên trùng khít truy vấn, tức là gồm đúng các từ ấy theo đúng thứ tự, thì được cộng $2 S'(d)$: $S'$ không biết thứ tự nên cho "Hoa Kỳ" và "Kỳ Hoa" cùng một điểm.

== Phát biểu các bài toán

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

Kho gồm bốn tài liệu không có tên bài: $d_0$ = "nội quy thư viện", $d_1$ = "thư viện mở cửa", $d_2$ = "quy trình mượn sách thư viện", $d_3$ = "viện phí". Độ dài là 4, 4, 6, 2 nên $N = 4$ và $A = 4$.

_Chỉ mục._ $I("thư") = {0, 1, 2}$, $I("viện") = {0, 1, 2, 3}$, $I("quy") = {0, 2}$, $I("phí") = {3}$. Theo Định nghĩa 2, bốn tập này là các xâu bit 1110, 1111, 1010, 0001.

_Truy vấn Boole._ Với `viện AND NOT quy`, bộ tối ưu tính hiệu $I("viện") without I("quy") = {1, 3}$; trên xâu bit, đó là 1111 và không 1010, tức 0101. Với `NOT quy AND NOT phí`, theo luật De Morgan kết quả là $D without (I("quy") union I("phí")) = D without {0, 2, 3} = {1}$: một phép hợp và một phần bù, thay vì hai phần bù và một phép giao.

_Cụm từ "thư viện"._ Xếp bốn tài liệu nối tiếp, sau mỗi tài liệu chừa một ô trống, thì chúng bắt đầu ở các địa chỉ 0, 5, 10, 17. Chữ "thư" ở các địa chỉ 2, 5, 14; chữ "viện" ở 3, 6, 15, 17. Dời "viện" về trước một ô được 2, 5, 14, 16. Giao với tập của "thư" còn 2, 5, 14, ứng với vị trí 2 của $d_0$, vị trí 0 của $d_1$ và vị trí 4 của $d_2$.

_Xếp hạng "thư quy" theo BM25._ $"idf"("thư") = ln(1 + "1,5" \/ "3,5") = "0,3567"$ và $"idf"("quy") = ln 2 = "0,6931"$. $K_d$ của $d_0$, $d_1$, $d_2$ là 1,2; 1,2; 1,65. Mỗi từ chỉ xuất hiện một lần trong tài liệu chứa nó nên hệ số tần suất là $"2,2" \/ (1 + K_d)$, bằng 1; 1; 0,8302. Vậy $S(d_0) = "1,0498"$, $S(d_1) = "0,3567"$, $S(d_2) = "0,8716"$, và thứ tự kết quả là $d_0$, $d_2$, $d_1$.

_Gõ nhầm và gõ không dấu._ "viên" chỉ khác "viện" ở dấu thanh nên $"ed" = 1\/2$; với $delta = 1$ thì $V("viên") = {"viện"}$. Truy vấn "thu vien" gõ không dấu, và $V("thu") = {"thư"}$, $V("vien") = {"viện"}$, nên cho đúng kết quả của "thư viện".

Mọi số trong mục này được chương trình tính lại trong `tests/test_docs.py`.
