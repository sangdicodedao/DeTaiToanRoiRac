#let den(q) = $bracket.l.stroked #q bracket.r.stroked$

= Mô hình toán học <mo-hinh>

Chương này phát biểu bài toán bằng ngôn ngữ tập hợp. Mọi định lý ở @thuat-toan nói về các đối tượng được định nghĩa ở đây, và mỗi đối tượng ứng với một lớp hoặc một hàm trong mã nguồn.

== Từ văn bản tới dãy âm tiết

Gọi $Sigma$ là tập ký tự Unicode và $Sigma^*$ là tập mọi xâu trên $Sigma$. Một chữ tiếng Việt có thể được mã hóa theo nhiều cách: "ế" là một ký tự, hoặc "e" kèm hai dấu rời; "hoà" và "hòa" chỉ khác chỗ đặt dấu. Hai hàm sau đưa mọi cách viết về một dạng.

- $nu : Sigma^* -> Sigma^*$ (hàm `normalize_text`) đưa văn bản về dạng dựng sẵn NFC, bỏ các ký tự không hiện ra và sửa chữ "ð" bị gõ thay cho "đ". Hàm này lũy đẳng: $nu(nu(x)) = nu(x)$.
- $kappa$ (hàm `canonical`) nhận một dãy chữ và số viết liền, trả về dạng chữ thường với dấu thanh đặt ở đúng một vị trí. Cả "Hoà", "hòa" và "HÒA" đều có ảnh là "hòa".

Gọi $y_1, ..., y_m$ là các dãy chữ cái và chữ số liền nhau dài nhất trong $nu(x)$, kể từ trái sang. *Phép tách từ* cho văn bản $x$ là dãy $"tok"(x) = (kappa(y_1), ..., kappa(y_m))$. Mỗi phần tử của dãy gọi là một _từ_; với tiếng Việt, đó là một âm tiết. Chọn âm tiết làm đơn vị thì không cần bộ tách từ ghép (vốn có sai số riêng), còn từ ghép như "đại học" được tìm bằng truy vấn cụm từ.

== Kho tài liệu và chỉ mục ngược

*Kho* là một tập hữu hạn $D subset NN$ gồm $N = |D|$ số hiệu tài liệu. Mỗi $d in D$ gắn với dãy từ $d[0], d[1], ..., d[abs(d) - 1]$ của tên bài rồi tới nội dung; $|d|$ là độ dài của nó. *Từ điển* $T$ là tập mọi từ có mặt trong ít nhất một tài liệu. Viết $t in d$ nếu $d[i] = t$ với một $i$ nào đó.

Quan hệ $R = {(t, d) in T times D : t in d}$ có thể lưu theo hai chiều. Lưu theo $d$ thì được chính kho văn bản. Lưu theo $t$ thì được *chỉ mục ngược* $I : T -> 2^D$, kèm vị trí và tần suất:
$ I(t) = {d in D : t in d}, quad P(t, d) = {i : d[i] = t}, quad "tf"(t, d) = |P(t, d)|, quad "df"(t) = |I(t)|. $

Một phần tử của $2^D$ được biểu diễn theo hai cách mà giáo trình @giao-trinh (mục 1.5.6) nêu ra: *danh sách sắp xếp* các số hiệu, hoặc *xâu bit* độ dài $N$. Hai cách này được so sánh bằng chứng minh ở mục T1, T2 và bằng số đo ở @thuc-nghiem.

== Truy vấn Boole

Cú pháp của truy vấn, với $t$ là một từ và $delta in {1; 2}$:
$ q ::= t space | space t tilde.op delta space | space "\"" t_0 space t_1 ... t_m "\"" space | space q "AND" q space | space q "OR" q space | space "NOT" q space | space (q) $
Mỗi truy vấn được phân tích thành một cây biểu thức (giáo trình 5.3.3) có lá là từ hoặc cụm từ. Ngữ nghĩa #den[$q$] $subset.eq D$ được định nghĩa quy nạp theo cây:
$
  den(t) &= union.big_(t' in V(t)) I(t'), quad quad
  den("\"" t_0 ... t_m "\"") = {d : exists i space forall r <= m, space d[i + r] in V(t_r)}, \
  den(q_1 "AND" q_2) &= den(q_1) inter den(q_2), quad
  den(q_1 "OR" q_2) = den(q_1) union den(q_2), quad
  den("NOT" q) = D without den(q),
$
trong đó $V(t)$ là tập biến thể của $t$, định nghĩa ở mục sau.

Có thể nhìn mỗi tài liệu $d$ như một phép gán chân trị: biến mệnh đề $t$ nhận giá trị đúng khi và chỉ khi $t in d$. Khi đó $d$ thuộc #den[$q$] khi và chỉ khi $d$ làm công thức $q$ đúng. Cách nhìn này cho phép dùng luật De Morgan để tối ưu truy vấn, và cũng cho thấy giới hạn của việc tối ưu (Mệnh đề 3.4).

== Biến thể: không dấu và gõ sai <bien-the>

Gọi $beta(t)$ là $t$ sau khi bỏ mọi dấu, ví dụ $beta$ biến "trường" thành "truong"; gọi $"ed"$ là khoảng cách Levenshtein có trọng số (mục T6). Với mức chịu lỗi $delta in {0; 1; 2}$:
$ V(t) = cases(
  {t' in T : "ed"(t, beta(t')) <= delta} quad & "nếu tìm không dấu",
  {t' in T : "ed"(t, t') <= delta} & "nếu không."
) $
_Tìm không dấu_ được dùng khi người dùng cho phép và *cả truy vấn* được gõ không dấu, không phải xét từng từ. Người gõ "an toàn" đã gõ dấu ở chữ thứ hai, nên chữ "an" đúng là "an", không phải "ăn" hay "án". Lỗi chỉ ở dấu thanh tốn $1/2$, nên $delta = 1$ chịu được hai lỗi dấu thanh hoặc một lỗi chữ. Trong ngoặc kép, $delta$ luôn bằng 0: người đặt ngoặc kép muốn khớp nguyên văn.

== Xếp hạng <xep-hang>

Truy vấn xếp hạng là một tập đơn vị $Q$; mỗi đơn vị là một từ, một nhóm biến thể hoặc một cụm từ. Điểm toàn văn của tài liệu là tổng $S(d) = sum_(t in Q) w(t, d)$ với $w(t, d) >= 0$ và $w(t, d) = 0$ nếu $t in.not d$, theo một trong hai công thức TF-IDF và BM25 @robertson-zaragoza
$
  "TF-IDF:" quad & w(t, d) = "tf"(t, d) dot ln N / "df"(t), \
  upright("BM25:") quad & w(t, d) = "idf"(t) dot ("tf"(t, d) dot (k_1 + 1)) / ("tf"(t, d) + K_d),
$
trong đó
$ K_d = k_1 (1 - b + b dot abs(d) / A), quad quad "idf"(t) = ln lr((1 + (N - "df"(t) + "0,5") / ("df"(t) + "0,5"))), $
$A$ là độ dài trung bình của các tài liệu, $k_1 = "1,2"$ và $b = "0,75"$. Một nhóm biến thể được tính như một từ: mỗi lần xuất hiện của biến thể cách từ gốc $lambda$ được đếm là $4^(-lambda)$ lần, và mỗi tài liệu góp vào $"df"$ của nhóm theo hệ số của biến thể gần nhất mà nó chứa. Nhờ vậy, một từ hiếm do gõ nhầm mà khớp không được điểm cao một cách giả tạo.

*Thứ tự kết quả.* Viết $d prec d'$ (đọc là $d$ đứng trước $d'$) nếu $S(d) > S(d')$, hoặc $S(d) = S(d')$ và $d < d'$. Đây là một thứ tự toàn phần nghiêm ngặt trên $D$, vì hai tài liệu khác nhau luôn có số hiệu khác nhau. Do đó với mọi tập hữu hạn $X subset.eq D$, tập $"top"_k (X)$ gồm $min(k, |X|)$ phần tử đứng đầu $X$ được xác định duy nhất. Nhờ quy tắc phá hòa cố định này, câu "WAND cho đúng kết quả của vét cạn" mới có nghĩa chính xác.

*Điểm thưởng tên bài.* Trong kho lớn, bài chính, vốn dài, hay thua một mẩu tin ngắn nhắc tới cùng tên. Vì vậy điểm cuối cùng là $F(d) = S(d) + T(d)$ nếu riêng tên bài đã thỏa truy vấn, và $F(d) = S(d)$ nếu không, với $T(d)$ là điểm cùng công thức tính trên một chỉ mục riêng gồm các tên bài. Mệnh đề 5.4 cho thấy vẫn tìm được top-$k$ theo $F$ mà không phải chấm mọi tài liệu.

== Các bài toán phải giải

#figure(
  caption: [Phát biểu các bài toán. $n = |A|$, $m = |B|$; $u$ là cỡ tập nền.],
  bang(
    columns: (auto, 1.05fr, 1.25fr, auto), align: (left, left, left, left),
    dau: ([Mã], [Dữ liệu vào], [Kết quả], [Chứng minh]),
    [T1], [Hai danh sách tăng ngặt $A$, $B$], [$A inter B$, $A union B$, $A without B$, tăng ngặt], [Định lý 1.1–1.4],
    [T2], [Các tập con của ${0, ..., N-1}$; danh sách vị trí của từng từ], [Phép toán trên xâu bit; tập tài liệu chứa cụm từ], [Mệnh đề 2.1, 2.2],
    [T3], [Cây truy vấn $q$], [Kế hoạch cùng ngữ nghĩa, lấy phần bù nhiều nhất một lần, giao tập nhỏ trước], [Định lý 3.1, Mệnh đề 3.2–3.4],
    [T4], [Dãy tăng ngặt $n$ số trong $[0, u)$], [Mã nén; phần tử thứ $i$; phần tử nhỏ nhất $>= x$], [Định lý 4.1, Mệnh đề 4.2–4.4],
    [T5], [Tập đơn vị $Q$, số $k$], [$"top"_k$ theo $S$ hoặc $F$], [Định lý 5.2, Mệnh đề 5.3, 5.4],
    [T6], [Từ $t$, bán kính $delta$], [${t' in T : "ed"(t, t') <= delta}$], [Định lý 6.1, 6.2],
    [F5], [Chuỗi thao tác thêm, xóa tài liệu], [Chỉ mục cho cùng kết quả với chỉ mục dựng lại từ đầu], [Mệnh đề 7.1, 7.2],
  ),
) <bang-bai-toan>
