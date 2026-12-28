= Cơ sở toán học <co-so>

Mọi khái niệm và kết quả trong chương này đều đã có sẵn, báo cáo chỉ nhắc lại phần cần dùng và ghi nguồn. Phần chứng minh riêng cho đề tài nằm ở @thuat-toan.

== Tập hợp, xâu bit và cây biểu thức

#dinh-nghia("1", ten: "phép toán tập hợp")[Cho tập nền hữu hạn $U$ và $A, B subset.eq U$. Giao $A inter B$, hợp $A union B$ và hiệu $A without B$ lần lượt gồm các phần tử thuộc cả hai tập, thuộc ít nhất một tập, và thuộc $A$ mà không thuộc $B$. Phần bù của $A$ là $U without A$ (giáo trình @giao-trinh, mục 1.5).]

#dinh-nghia("2", ten: "hai cách biểu diễn trên máy")[Cho $U = {0, 1, ..., N-1}$. Tập $A subset.eq U$ được lưu bằng _danh sách tăng ngặt_ các phần tử của nó, hoặc bằng _xâu bit_ $chi_A (0) chi_A (1) ... chi_A (N-1)$, trong đó _hàm đặc trưng_ $chi_A (x)$ bằng 1 nếu $x in A$ và bằng 0 nếu không (giáo trình, mục 1.5.6).]

#dinh-nghia("3", ten: "cây biểu thức")[_Cây biểu thức_ là cây có gốc, mỗi lá là một toán hạng, mỗi nút trong là một phép toán tác động lên giá trị của các cây con. Giá trị của cây được tính từ lá lên gốc (giáo trình, mục 5.3.3). Muốn chứng minh một tính chất cho mọi cây, ta chứng minh nó cho lá, rồi chứng minh rằng nếu mọi cây con của một nút có tính chất ấy thì cây tại nút đó cũng có (_quy nạp theo cấu trúc_).]

== Thứ tự, khoảng cách và độ phức tạp

#dinh-nghia("4", ten: "thứ tự toàn phần nghiêm ngặt")[Quan hệ $prec$ trên $X$ là _thứ tự toàn phần nghiêm ngặt_ nếu nó bắc cầu, và với mọi $x, y in X$ có đúng một trong ba điều: $x prec y$, $x = y$, $y prec x$. Khi đó mọi tập hữu hạn $Y subset.eq X$ xếp được thành dãy theo đúng một cách, và $"top"_k (Y)$ là tập $min(k, abs(Y))$ phần tử đầu dãy.]

#dinh-nghia("5", ten: "metric")[Hàm $rho : X times X -> RR$ là một _metric_ nếu với mọi $x, y, z in X$ thì $rho(x, y) >= 0$, bằng 0 khi và chỉ khi $x = y$\; $rho(x, y) = rho(y, x)$ (_đối xứng_)\; và $rho(x, z) <= rho(x, y) + rho(y, z)$ (_bất đẳng thức tam giác_).]

#dinh-nghia("6", ten: "ký hiệu tiệm cận")[Viết $f = O(g)$ nếu có $c > 0$ và $n_0$ sao cho $f(n) <= c dot g(n)$ với mọi $n >= n_0$. Viết $f = Omega(g)$ nếu $g = O(f)$, và $f = Theta(g)$ nếu cả hai đúng @clrs, mục 3.1–3.2. Trừ khi nói khác, báo cáo tính thời gian và bộ nhớ cho trường hợp xấu nhất trên mô hình RAM với từ máy 64 bit.]

#dinh-nghia("7", ten: "cây quyết định")[Một thuật toán chỉ biết dữ liệu vào qua các phép so sánh có ba kết quả (nhỏ hơn, bằng, lớn hơn) ứng với một cây tam phân: nút trong là phép so sánh, lá là câu trả lời. Số phép so sánh trong trường hợp xấu nhất là chiều cao của cây @clrs, mục 8.1.]

#dinh-nghia("8", ten: "mã tiền tố")[_Mã_ của tập hữu hạn $X$ là một đơn ánh từ $X$ vào tập các xâu bit. Mã là _mã tiền tố_ nếu không từ mã nào là phần đầu của một từ mã khác. Nhờ tính chất này, nhiều từ mã viết liền nhau vẫn tách lại được @cover-thomas, chương 5.]

Các vòng lặp trong báo cáo được chứng minh bằng _bất biến_. Đó là một khẳng định đúng trước vòng đầu tiên (khởi tạo) và còn đúng sau mỗi vòng (duy trì). Khi vòng lặp dừng, bất biến cùng với điều kiện dừng cho ra kết quả cần có (kết thúc) @clrs, mục 2.1.

== Các kết quả được dùng lại

@bang-ket-qua-muon ghi bảy kết quả mà báo cáo dùng nhưng không chứng minh lại.

#figure(
  caption: [Những định lý đã có mà các chứng minh ở @thuat-toan dựa vào.],
  bang(
    columns: (auto, 1fr, auto, auto), align: (left, left, left, left),
    dau: ([Tên], [Phát biểu], [Nguồn], [Dùng ở]),
    [De Morgan], [$U without (A union B) = (U without A) inter (U without B)$ và $U without (A inter B) = (U without A) union (U without B)$], [Giáo trình, 1.5], [Định lý 3.1],
    [Jensen], [Nếu $f$ lõm thì $f(x_1) + ... + f(x_n) <= n dot f((x_1 + ... + x_n) \/ n)$], [@cover-thomas, mục 2.6], [Định lý 1.4],
    [Vandermonde], [$sum_k binom(n, k) binom(m, k) = binom(n + m, n)$], [đếm hai cách], [Mệnh đề 1.5],
    [Chiều cao cây], [Cây tam phân cao $h$ có không quá $3^h$ lá, nên cây có $L$ lá cao ít nhất $log_3 L$], [@clrs, mục 8.1], [Mệnh đề 1.5],
    [Kraft], [Mã tiền tố có các từ mã dài $l_1, l_2, ...$ thì $sum_i 2^(-l_i) <= 1$], [@cover-thomas, mục 5.2], [Mệnh đề 4.4],
    [Cook–Levin], ["Công thức mệnh đề có thỏa được không" là NP-đầy đủ, nên "không thỏa được" là co-NP-đầy đủ], [@cook], [Mệnh đề 3.4],
    [Backurs–Indyk], [Nếu giả thuyết SETH đúng thì khoảng cách Levenshtein của hai xâu dài $n$ không tính được trong $O(n^(2 - eta))$, $eta > 0$], [@backurs-indyk], [mục T6],
  ),
) <bang-ket-qua-muon>
