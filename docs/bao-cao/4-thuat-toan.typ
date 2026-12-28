#let dung = ket-qua("correctness")
#let ds = ket-qua("lists")
#let mo = ket-qua("fuzzy")
#let tang = ket-qua("speedup")
#let cn = ket-qua("updates")
#let thu-tu = ket-qua("order")
#let mau = ket-qua("wildcard")

= Thuật toán <thuat-toan>

Các mục từ 4.1 tới 4.6 lần lượt trả lời yêu cầu T1–T6. Mỗi mục nêu thuật toán, chứng minh nó đúng, tính độ phức tạp, rồi đưa ra cận dưới hoặc lý do không thể làm tốt hơn. Có thể đọc chứng minh song song với mã nguồn. Các biến $i$, $j$, $d$, $theta$ là biến của chương trình, và chú thích trong mã cùng các ca kiểm thử nhắc tới định lý bằng đúng số hiệu ở đây.

== T1. Giao, hợp, hiệu trên danh sách tăng ngặt

Trả lời `thư AND viện` là giao hai danh sách tài liệu của "thư" và "viện". Cả hai đã xếp tăng, nên chỉ cần đặt một con trỏ ở đầu mỗi danh sách rồi cho chúng cùng đi tới. Con trỏ nào đang chỉ số nhỏ hơn thì tiến lên, gặp hai số bằng nhau thì ghi lại. Cho $A = (a_0, ..., a_(n-1))$ và $B = (b_0, ..., b_(m-1))$ tăng ngặt. Viết $A_(<i)$ là tập $i$ phần tử đầu của $A$ và $A_(>=i)$ là phần còn lại, với $B$ cũng vậy.

#thuat-toan([Giao trộn.], [$A$, $B$ tăng ngặt], [$C = A inter B$, tăng ngặt])[
+ $i <- 0$; $j <- 0$; $C <- ()$
+ *trong khi* $i < n$ và $j < m$ *làm*
  + *nếu* $a_i = b_j$ *thì* ghi $a_i$ vào cuối $C$; $i <- i + 1$; $j <- j + 1$
  + *ngược lại, nếu* $a_i < b_j$ *thì* $i <- i + 1$
  + *ngược lại* $j <- j + 1$
+ *trả về* $C$
] <tt-giao>

#dinh-ly("1.1", ten: [giao trộn])[@tt-giao trả về $A inter B$ tăng ngặt, sau nhiều nhất $n + m$ vòng lặp.]

#chung-minh[
  Hai điều sau đúng ở đầu mỗi vòng lặp: (i) $C$ tăng ngặt và gồm đúng các phần tử của $A_(<i) inter B_(<j)$\; (ii) mọi phần tử của $A_(<i)$ nhỏ hơn mọi phần tử của $B_(>=j)$, và mọi phần tử của $B_(<j)$ nhỏ hơn mọi phần tử của $A_(>=i)$. Lúc đầu $i = j = 0$, các tập đứng trước con trỏ đều rỗng nên (i) và (ii) đúng.

  _Duy trì._ Nếu $a_i = b_j$ thì theo (ii), $a_i$ lớn hơn mọi phần tử của $A_(<i)$ và của $B_(<j)$. Nó là phần tử chung mới duy nhất, và ghi nó vào cuối $C$ vẫn giữ thứ tự tăng ngặt. Hai dãy tăng ngặt nên (ii) đúng với $i + 1$, $j + 1$. Nếu $a_i < b_j$ thì $a_i$ nhỏ hơn mọi phần tử của $B_(>=j)$, mà theo (ii) lại lớn hơn mọi phần tử của $B_(<j)$, nên $a_i in.not B$. Bỏ $a_i$ không làm mất phần tử chung nào, và (ii) đúng với $i + 1$. Trường hợp $a_i > b_j$ đối xứng.

  _Kết thúc._ Mỗi vòng tăng $i + j$ ít nhất 1 mà $i + j <= n + m$, nên vòng lặp dừng sau nhiều nhất $n + m$ vòng. Giả sử khi dừng $i = n$. Theo (ii), mọi phần tử của $B_(>=j)$ lớn hơn mọi phần tử của $A$ nên không phải phần tử chung. Vậy $A inter B = A_(<i) inter B_(<j)$, đúng bằng nội dung của $C$. Trường hợp $j = m$ đối xứng.
]

Hợp và hiệu cũng dùng hai con trỏ như thế. _Hợp trộn_ mỗi vòng ghi phần tử nhỏ hơn trong $a_i$, $b_j$, nếu bằng nhau thì ghi một lần và cả hai con trỏ cùng tiến, cuối cùng chép phần đuôi còn lại. _Hiệu trộn_ xét từng $a_i$. Nó tăng $j$ tới khi $j = m$ hoặc $b_j >= a_i$, rồi ghi $a_i$ nếu không gặp $b_j = a_i$.

#dinh-ly("1.2", ten: [hợp trộn])[Hợp trộn trả về $A union B$ tăng ngặt sau nhiều nhất $n + m$ lần ghi.]

#chung-minh[
  Bất biến là $C$ tăng ngặt, bằng $A_(<i) union B_(<j)$, và mọi phần tử của nó nhỏ hơn mọi phần tử chưa đọc của cả hai dãy. Mỗi vòng ghi $x = min(a_i, b_j)$. Số này lớn hơn mọi phần tử đã ghi nên thứ tự được giữ, và sau khi ghi thì mọi phần tử chưa đọc đều lớn hơn $x$. Khi một dãy đã hết, phần đuôi của dãy kia toàn phần tử lớn hơn những gì đã ghi, nên chép đuôi vẫn giữ bất biến. Mỗi lần ghi làm $i + j$ tăng ít nhất 1.
]

#dinh-ly("1.3", ten: [hiệu trộn])[Hiệu trộn trả về $A without B$ tăng ngặt sau nhiều nhất $n + m$ bước.]

#chung-minh[
  Trước khi xét $a_i$, ta có $C = A_(<i) without B$, tăng ngặt, và mọi phần tử của $B_(<j)$ nhỏ hơn mọi phần tử của $A_(>=i)$. Khi vòng trong dừng, mọi phần tử của $B_(<j)$ nhỏ hơn $a_i$ còn mọi phần tử của $B_(>=j)$ không nhỏ hơn $a_i$. Vậy $a_i in B$ khi và chỉ khi $j < m$ và $b_j = a_i$, đúng điều kiện mà thuật toán kiểm tra. Vì $a_i < a_(i+1)$ nên bất biến đúng cho vòng sau. Có $n$ vòng ngoài, và $j$ tăng không quá $m$ lần.
]

Cả ba thuật toán chạy trong $Theta(n + m)$ ở trường hợp xấu nhất và chỉ cần thêm mảng kết quả. Phép trộn phí công khi hai danh sách chênh nhau nhiều. Một tên riêng chỉ có ở vài bài, chữ "của" có ở gần chín mươi nghìn bài, vậy mà giao hai danh sách ấy vẫn phải đọc hết danh sách dài. _Giao nhảy_ lấy từng phần tử của danh sách ngắn rồi nhảy tới chỗ cần tìm trong danh sách dài. Phép tìm kiếm nhảy @bentley-yao dò bằng các bước 1, 2, 4, ... để khoanh vùng, rồi mới tìm nhị phân.

#thuat-toan([Giao nhảy. Hàm $"nhảy"(j, x)$ trả về chỉ số nhỏ nhất $j' >= j$ có $b_(j') >= x$, hoặc $m$ nếu không có.],
  [$A$, $B$ tăng ngặt, $n <= m$], [$C = A inter B$, tăng ngặt])[
+ *hàm* $"nhảy"(j, x)$
  + $"low" <- j$; $"high" <- j$; $"step" <- 1$
  + *trong khi* $"high" < m$ và $b_"high" < x$ *làm* $"low" <- "high" + 1$; $"high" <- "high" + "step"$; $"step" <- 2 "step"$
  + $"high" <- min("high", m)$
  + *trong khi* $"low" < "high"$ *làm*
    + $"mid" <- floor(("low" + "high") \/ 2)$
    + *nếu* $b_"mid" < x$ *thì* $"low" <- "mid" + 1$ *ngược lại* $"high" <- "mid"$
  + *trả về* $"low"$
+ $j <- 0$; $C <- ()$
+ *với mỗi* $a_i$ theo thứ tự tăng *làm*
  + $j <- "nhảy"(j, a_i)$
  + *nếu* $j = m$ *thì dừng*
  + *nếu* $b_j = a_i$ *thì* ghi $a_i$ vào cuối $C$; $j <- j + 1$
+ *trả về* $C$
] <tt-nhay>

#bo-de("1.4a", ten: [chi phí một lần nhảy])[Gọi $j_0$ là giá trị mà $"nhảy"(j, x)$ phải trả về và $g = j_0 - j$. Hàm trả về đúng $j_0$ sau nhiều nhất $2 ceil(log_2 (g + 1)) + 1$ phép so sánh với phần tử của $B$.]

#chung-minh[
  _Pha nhân đôi._ Sau $r >= 1$ vòng thì $"high" = j + 2^r - 1$, $"low" = j + 2^(r-1)$, và mọi phần tử từ vị trí $j$ tới trước vị trí low đều nhỏ hơn $x$, vì phần tử vừa thử nhỏ hơn $x$ và dãy tăng. Vòng thứ $r$ được chạy khi và chỉ khi $g >= 2^(r-1)$. Gọi $R$ là số vòng. Nếu $g = 0$ thì $R = 0$. Nếu $g >= 1$ thì $R = floor(log_2 g) + 1$, cũng bằng $ceil(log_2 (g + 1))$. Pha này tốn nhiều nhất $R + 1$ phép so sánh, tính cả lần thử làm dừng vòng lặp.

  _Pha chia đôi._ Đầu pha, $"low" <= j_0 <= "high"$ và khoảng này dài không quá $2^(R-1) - 1$. Mỗi vòng giữ $j_0$ trong khoảng và giảm độ dài $ell$ xuống không quá $floor(ell \/ 2)$, nên cần nhiều nhất $R - 1$ vòng. Tổng cộng không quá $(R + 1) + (R - 1) = 2R$ phép so sánh nếu $R >= 1$, và 1 nếu $R = 0$.
]

#dinh-ly("1.4", ten: [giao nhảy])[Với $n <= m$, @tt-nhay trả về $A inter B$ sau $O(n log(1 + m\/n))$ phép so sánh.]

#chung-minh[
  _Tính đúng._ Trước khi xét $a_i$, luôn có $C = A_(<i) inter B$ và mọi phần tử của $B_(<j)$ nhỏ hơn $a_i$. Bổ đề 1.4a đưa $j$ tới phần tử đầu tiên không nhỏ hơn $a_i$, nên $a_i in B$ khi và chỉ khi $b_j = a_i$. Nếu $j = m$ thì mọi phần tử của $B$ nhỏ hơn $a_i$, do đó nhỏ hơn mọi phần tử còn lại của $A$, nên dừng là đúng.

  _Chi phí._ Gọi $g_i$ là quãng $j$ đi được ở lần nhảy thứ $i$. Con trỏ chỉ tiến nên $sum g_i <= m$. Hàm $log_2 (1 + x)$ lõm và tăng, nên theo bất đẳng thức Jensen, tổng chi phí các lần nhảy không quá
  $ sum_(i=1)^n (2 ceil(log_2 (1 + g_i)) + 1) <= 3n + 2 sum_(i=1)^n log_2 (1 + g_i) <= 3n + 2n log_2 (1 + m / n). $
  Thêm một phép thử bằng cho mỗi $a_i$ được $4n + 2n log_2 (1 + m\/n)$, và $log_2 (1 + m\/n) >= 1$ vì $m >= n$.
]

#menh-de("1.5", ten: [cận dưới của phép giao])[Mọi thuật toán tính $A inter B$ chỉ bằng cách so sánh hai phần tử cần ít nhất $log_3 binom(n + m, n) >= n log_3 (1 + m\/n)$ phép so sánh trong trường hợp xấu nhất.]

#chung-minh[
  Thuật toán là một cây quyết định tam phân (Định nghĩa 7), và ta lấy các phần tử là số hữu tỉ. Gọi $M$ là tập các cặp $(i, j)$ có $a_i = b_j$ của một dữ liệu vào.

  _Lá quyết định $M$._ Xét dữ liệu vào đi tới một lá. Mỗi cặp trong $M$ phải được so sánh trực tiếp trên đường đi. Nếu không, ta tăng $a_i$ một lượng nhỏ hơn khoảng cách giữa hai giá trị khác nhau bất kỳ. Mọi phép so sánh trên đường đi cho kết quả như cũ nên thuật toán trả lời như cũ, trong khi $a_i$ không còn thuộc $B$. Vậy $M$ đúng bằng tập các phép so sánh cho kết quả "bằng" trên đường đi tới lá.

  _Đếm._ Chọn $k$ chỉ số của $A$ và $k$ chỉ số của $B$ rồi ghép theo thứ tự luôn cho một $M$ có thật, nên theo đồng nhất thức Vandermonde, số lá ít nhất là $sum_k binom(n, k) binom(m, k) = binom(n + m, n)$. Cây tam phân có $L$ lá thì cao ít nhất $log_3 L$. Cuối cùng, $binom(n + m, n)$ là tích của $(m + i)\/i$ với $i = 1, ..., n$, mỗi thừa số không nhỏ hơn $(m + n)\/n$.
]

Giao nhảy chỉ kém cận dưới này một hằng số nhân, nên tối ưu tiệm cận trong mô hình so sánh. Khi $m = Theta(n)$, cận dưới là $Omega(n)$ và giao trộn cũng tối ưu về bậc. Lúc ấy chọn cách nào là chuyện hằng số, phải đo mới biết. Chương trình chọn giao nhảy khi $m >= 16 n$, ngưỡng lấy từ thực nghiệm E1.

== T2. Xâu bit và tìm cụm từ

Tập tài liệu còn một cách viết khác là xâu bit (Định nghĩa 2). Khi đó một phép tập hợp trở thành phép tính trên bit, và máy tính được 64 phần tử cùng lúc.

#menh-de("2.1", ten: [tập hợp là xâu bit])[Ánh xạ $A |-> chi_A$ là song ánh từ các tập con của ${0, ..., N-1}$ tới các xâu $N$ bit. Bit thứ $x$ của $A inter B$, $A union B$, $A without B$ lần lượt là $chi_A (x) and chi_B (x)$, $chi_A (x) or chi_B (x)$, $chi_A (x) and not chi_B (x)$. Trên máy 64 bit, mỗi phép tốn $ceil(N\/64)$ phép tính từ máy, bất kể $abs(A)$, $abs(B)$.]

#chung-minh[Từ xâu bit đọc lại được tập nên ánh xạ là song ánh. Số $x$ thuộc $A inter B$ khi và chỉ khi nó thuộc cả $A$ lẫn $B$, tức khi cả hai bit bằng 1. Hai phép còn lại tương tự. Mỗi từ máy chứa 64 bit, và mỗi phép trên hai từ máy là một lệnh: AND, OR, ANDN.]

Danh sách số 32 bit chiếm $32 abs(A)$ bit còn xâu bit luôn chiếm $N$ bit, nên xâu bit gọn hơn khi mật độ $abs(A)\/N > 1\/32$. ViSearch dùng xâu bit cho tập tài liệu còn dùng, cho phép lấy phần bù ở mục T3, và cho phép hợp từ ba danh sách trở lên.

Tìm cụm từ cũng quy về phép giao. Hãy xếp mọi tài liệu nối tiếp nhau trên một trục số, sau mỗi tài liệu chừa một ô trống. Từ thứ $i$ của tài liệu $d$ khi đó có _địa chỉ_ $sigma(d) + i$, với $sigma(d) = sum_(d' < d) (abs(d') + 1)$. Gọi $A_r$ là tập địa chỉ của mọi chỗ xuất hiện của các biến thể trong $V(t_r)$, và $A_r - r = {p - r : p in A_r}$ là tập ấy dời về trước $r$ ô. Cụm từ khớp thì sau khi dời, mọi từ của nó rơi vào cùng một địa chỉ.

#menh-de("2.2")[Cụm từ $t_0 t_1 ... t_m$ khớp tại vị trí $i$ của tài liệu $d$ khi và chỉ khi $sigma(d) + i$ thuộc mọi tập $A_r - r$ với $r = 0, ..., m$. Mỗi phần tử của tập giao này là $sigma(d) + i$ của đúng một chỗ khớp.]

#chung-minh[
  Nếu $d[i + r] in V(t_r)$ thì $sigma(d) + i + r in A_r$ với mọi $r$. Ngược lại, lấy $p$ trong tập giao. Vì $p in A_0$ nên $p = sigma(d) + i$ với $0 <= i < abs(d)$ và $d[i] in V(t_0)$. Cặp $(d, i)$ là duy nhất vì các tài liệu chiếm những khoảng địa chỉ rời nhau. Ta chứng minh $p + r < sigma(d) + abs(d)$ với mọi $r <= m$. Nếu không, lấy $r$ nhỏ nhất vi phạm. Khi đó $p + r = sigma(d) + abs(d)$ đúng là ô trống sau $d$, không phải địa chỉ của từ nào, trái với $p + r in A_r$. Vậy $p + r$ là địa chỉ của $d[i + r]$, và $p + r in A_r$ nghĩa là $d[i + r] in V(t_r)$.
]

Không có ô trống thì từ cuối của tài liệu này và từ đầu của tài liệu sau sẽ bị coi là đứng liền nhau. Mệnh đề 2.2 cho phép dùng lại nguyên thuật toán giao của T1 để tìm cụm từ. Trước đó chương trình giao các danh sách tài liệu, để chỉ phải đọc vị trí trong những tài liệu có đủ mọi từ.

== T3. Tối ưu truy vấn

NOT là phép duy nhất đụng tới những tài liệu không chứa từ nào của truy vấn. Phần bù của "quy" lớn gần bằng cả kho. Nhưng `viện AND NOT quy` không cần tới nó, chỉ cần bỏ khỏi danh sách của "viện" những tài liệu có "quy". @tt-khu-not làm như vậy cho mọi truy vấn. Nó nhận cây $q$ và trả về _kế hoạch_ $(p, c)$, trong đó $p$ là cây chỉ gồm giao, hợp, hiệu, còn $c in {0, 1}$ cho biết có phải lấy phần bù ở gốc hay không. Nghĩa của kế hoạch là $⟦(p, 0)⟧ = ⟦p⟧$ và $⟦(p, 1)⟧ = D without ⟦p⟧$.

#thuat-toan([Khử NOT: hàm $"kế hoạch"(q)$.], [cây truy vấn $q$], [kế hoạch $(p, c)$ cùng nghĩa với $q$])[
+ *nếu* $q$ là lá *thì trả về* $(q, 0)$
+ *nếu* $q$ là NOT $q_1$ *thì* $(p_1, c_1) <- "kế hoạch"(q_1)$; *trả về* $(p_1, 1 - c_1)$
+ tính kế hoạch $(p_i, c_i)$ của mọi cây con; nhóm dương gồm các $p_i$ có $c_i = 0$, nhóm âm gồm các $p_i$ có $c_i = 1$
+ *nếu* $q$ là AND *thì*
  + $X <-$ giao của nhóm dương, tập nhỏ đứng trước; $Y <-$ hợp của nhóm âm
  + *trả về* $(X without Y, 0)$; thiếu nhóm âm thì $(X, 0)$, thiếu nhóm dương thì $(Y, 1)$
+ *nếu* $q$ là OR *thì*
  + $W <-$ giao của nhóm âm, tập nhỏ đứng trước; $Z <-$ hợp của nhóm dương
  + *trả về* $(W without Z, 1)$; thiếu nhóm dương thì $(W, 1)$, thiếu nhóm âm thì $(Z, 0)$
] <tt-khu-not>

#dinh-ly("3.1", ten: [giữ nguyên ngữ nghĩa])[@tt-khu-not dừng, trả về $(p, c)$ trong đó $p$ không chứa NOT, và $⟦q⟧ = ⟦(p, c)⟧$ với mọi kho $D$.]

#chung-minh[
  Quy nạp theo cấu trúc của $q$. Hàm chỉ gọi đệ quy trên cây con nên dừng. Với lá thì hiển nhiên. Xét $q$ là NOT $q_1$. Nếu $c_1 = 0$ thì $⟦q⟧$ là phần bù của $⟦p_1⟧$, ứng với $(p_1, 1)$. Nếu $c_1 = 1$ thì $⟦q⟧$ là phần bù của phần bù, tức chính $⟦p_1⟧$ vì $⟦p_1⟧ subset.eq D$, ứng với $(p_1, 0)$. Cả hai là $(p_1, 1 - c_1)$.

  _$q$ là AND._ Gọi $X$ là giao các $⟦p_i⟧$ của nhóm dương, $Y$ là hợp các $⟦p_i⟧$ của nhóm âm. Theo luật De Morgan, giao của các tập $D without ⟦p_i⟧$ trong nhóm âm là $D without Y$. Vậy $⟦q⟧ = X inter (D without Y) = X without Y$. Không có nhóm dương thì $⟦q⟧ = D without Y$, không có nhóm âm thì $⟦q⟧ = X$.

  _$q$ là OR._ Gọi $Z$ là hợp các $⟦p_i⟧$ của nhóm dương, $W$ là giao các $⟦p_i⟧$ của nhóm âm. Theo luật De Morgan, hợp của các tập $D without ⟦p_i⟧$ trong nhóm âm là $D without W$. Vậy $⟦q⟧$ là $Z union (D without W)$. Tập này bằng $D without (W without Z)$, vì một phần tử của $D$ nằm ngoài $W without Z$ khi và chỉ khi nó không thuộc $W$ hoặc thuộc $Z$. Hai trường hợp thiếu một nhóm là $D without W$ và $Z$.

  Chương trình còn gỡ lồng, bỏ vế trùng và đổi thứ tự các vế. Những việc này chỉ dùng tính kết hợp, lũy đẳng và giao hoán của $inter$ và $union$.
]

#menh-de("3.2", ten: [nhiều nhất một phần bù])[Tính một kế hoạch chỉ lấy phần bù nhiều nhất một lần, ở gốc. Mọi tập trung gian khác nằm trong hợp các danh sách của các từ và biến thể có trong truy vấn.]

#chung-minh[$p$ không chứa NOT nên phần bù chỉ xuất hiện ở gốc, khi $c = 1$. Mỗi lá là tập con của hợp các danh sách ấy, và giao, hợp, hiệu của các tập con của một tập vẫn là tập con của tập đó.]

Khử xong NOT thì còn phải chọn thứ tự giao. Thứ tự nào cũng ra cùng một kết quả, nhưng số bước khác nhau. Chương trình xếp các danh sách theo cỡ tăng dần, để kết quả trung gian nhỏ ngay từ đầu. Cụm từ và cây con chưa tính thì chưa biết cỡ, nên được thay bằng cận trên suy ra từ $"df"$. Gọi _chi phí_ của một thứ tự là tổng độ dài hai danh sách vào của cả $m - 1$ phép giao trộn.

#menh-de("3.3", ten: [tốt nhất trong trường hợp xấu nhất])[Cho các độ dài $s_1 <= s_2 <= ... <= s_m$, $m >= 2$. Gọi $C(pi)$ là chi phí lớn nhất của thứ tự $pi$ trên mọi bộ tập có đúng các độ dài ấy. Thứ tự tăng dần có $C$ nhỏ nhất.]

#chung-minh[
  Sau khi giao $i - 1$ danh sách đầu, kết quả có nhiều nhất $min_(j < i) s_(pi_j)$ phần tử, và khi các tập lồng nhau thì mọi cận này cùng đạt được. Do đó
  $ C(pi) = sum_(i=2)^m (min_(j<i) s_(pi_j) + s_(pi_i)). $
  Đặt $s = s_1 + ... + s_m$. Tổng các số hạng thứ hai là $s - s_(pi_1)$. Trong các số hạng thứ nhất, số hạng $i = 2$ bằng $s_(pi_1)$, còn $m - 2$ số hạng sau đều không nhỏ hơn $s_1$. Vậy $C(pi) >= s + (m - 2) s_1$, và thứ tự tăng dần đạt đúng dấu bằng.
]

Mệnh đề trên chỉ nói về trường hợp xấu nhất. Tìm kế hoạch rẻ nhất cho từng truy vấn khó hơn hẳn.

#menh-de("3.4", ten: [giới hạn của việc tối ưu])[Với $q$ gồm các từ nối bằng AND, OR, NOT, bài toán "$q$ có rỗng trên mọi kho hay không" là co-NP-đầy đủ. Do đó, nếu $"P" != "NP"$, không có thuật toán thời gian đa thức nào luôn tìm được kế hoạch rẻ nhất.]

#chung-minh[
  Coi mỗi từ của $q$ là một biến mệnh đề. Nếu công thức $q$ không thỏa được thì không tài liệu nào làm $q$ đúng, nên $⟦q⟧$ rỗng trên mọi kho. Nếu $q$ thỏa được bởi một phép gán, lấy kho chỉ gồm một tài liệu chứa đúng các từ được gán đúng, và $⟦q⟧$ khác rỗng. Vậy bài toán đang xét chính là "công thức không thỏa được", co-NP-đầy đủ theo định lý Cook–Levin. Kế hoạch rẻ nhất của một truy vấn luôn rỗng là kế hoạch rỗng, không phải đọc danh sách nào, còn truy vấn thỏa được thì không thể có kế hoạch rỗng. Vậy thuật toán luôn tìm được kế hoạch rẻ nhất sẽ giải được bài toán co-NP-đầy đủ này.
]

Vì vậy chương trình chỉ dùng các phép biến đổi cục bộ luôn có lợi. Riêng với thứ tự giao, quy tắc tham lam không bao giờ tệ hơn hai lần thứ tự tốt nhất, dù các tập giao nhau thế nào.

#menh-de("3.5", ten: [tỷ số xấp xỉ của thứ tự tăng dần])[Trên mọi bộ $m >= 2$ danh sách, chi phí của thứ tự tăng dần không quá $2 - 2\/m$ lần chi phí nhỏ nhất. Hằng số này không thay được bằng số nhỏ hơn.]

#chung-minh[
  Gọi $s_1 <= ... <= s_m$ là các độ dài và $s$ là tổng của chúng. Với thứ tự bất kỳ, phép giao đầu tiên đọc trọn hai danh sách đầu, và mỗi phép sau đọc trọn một danh sách mới, nên chi phí ít nhất là $s$. Với thứ tự tăng dần, mọi kết quả trung gian nằm trong danh sách ngắn nhất nên có không quá $s_1$ phần tử, và chi phí không quá $s + (m - 2) s_1$. Vì $s >= m s_1$, tỷ số không quá $1 + (m - 2)\/m = 2 - 2\/m$.

  _Chặt._ Lấy $m - 1$ danh sách giống hệt nhau cỡ $a$ và một danh sách cỡ $a$ rời với chúng. Giao danh sách rời ngay từ đầu tốn $2a + (m - 2) a = m a$. Vì mọi cỡ bằng nhau, để nó cuối cùng cũng là một thứ tự tăng dần, và tốn $2(m - 1) a$.
]

== T4. Nén danh sách

=== Mã Elias–Fano

Danh sách tài liệu của một từ là một dãy số tăng dần, ghi mỗi số bằng 32 bit thì phí. Mã Elias–Fano, do Fano @fano và Elias @elias đưa ra, lợi dụng chính tính tăng dần ấy. Cho dãy $0 <= x_0 < x_1 < ... < x_(n-1) < u$ với $n >= 1$. Đặt $l = floor(log_2 (u\/n))$ và cắt mỗi số thành hai phần. _Phần thấp_ là $l$ bit cuối của từng số, xếp liền nhau. _Phần cao_ $h_i = floor(x_i \/ 2^l)$ được ghi vào một xâu bit $H$ bằng cách đặt bit thứ $p_i = h_i + i$ bằng 1 (@hinh-ef). Đọc $H$ từ trái sang phải, gặp bit 1 là thêm một phần tử, gặp bit 0 là phần cao tăng một.

#hinh("elias-fano", [Mã Elias–Fano của tám số nhỏ hơn $u = 44$: $l = floor(log_2 (44\/8)) = 2$. Phần thấp tốn 16 bit, phần cao 18 bit, tổng cộng 34 bit so với 256 bit của tám số 32 bit.]) <hinh-ef>

#dinh-ly("4.1", ten: [kích thước Elias–Fano])[Mã trên dùng đúng $n l + n + floor((u - 1) \/ 2^l)$ bit, không quá $2n + n ceil(log_2 (u\/n)) - 1$ bit.]

#chung-minh[
  Vì $h_i <= h_(i+1)$ nên $p_i < p_(i+1)$, tức là các bit 1 nằm ở những chỗ khác nhau. Bit 1 cuối cùng ở vị trí không quá $floor((u-1)\/2^l) + n - 1$, nên $H$ dài $n + floor((u - 1)\/2^l)$ bit là đủ. Cộng $n l$ bit phần thấp được công thức. Đặt $lambda = log_2 (u\/n) >= 0$. Nếu $lambda$ nguyên thì $l = lambda$, $u = n 2^l$ và $floor((u - 1)\/2^l) = n - 1$, nên tổng bằng $n l + 2n - 1 = 2n + n ceil(lambda) - 1$. Nếu $lambda$ không nguyên thì $ceil(lambda) = l + 1$ và $u\/2^l < 2n$, nên $floor((u - 1)\/2^l) <= 2n - 1$, và tổng không quá $n l + 3n - 1 = 2n + n(l + 1) - 1 = 2n + n ceil(lambda) - 1$.
]

Tìm trên mã này không cần giải nén. Trước vị trí $p_i$ của $H$ có đúng $i$ bit 1, do đó có $h_i$ bit 0. Từ đó suy ra hai cách đọc. (a) Phần tử $x_i$ bằng $(p_i - i) 2^l$ cộng phần thấp thứ $i$. (b) Nếu bit 0 thứ $h$ của $H$ nằm ngay trước vị trí $z$ thì $z - h$ là số phần tử có phần cao nhỏ hơn $h$. Gọi số ấy là $"đếm"(h)$, với $"đếm"(h) = n$ nếu $H$ không đủ $h$ bit 0. @tt-ef dùng (b) để khoanh ngay nhóm phần tử có cùng phần cao với số cần tìm, rồi tìm nhị phân trong nhóm theo phần thấp.

#thuat-toan([Tìm phần tử nhỏ nhất không nhỏ hơn $x$ trên dãy đã nén.], [dãy nén với $l$, $H$ và các phần thấp $L[0], ..., L[n-1]$; số $x < u$], [chỉ số của phần tử nhỏ nhất $>= x$, hoặc $n$ nếu không có])[
+ $h <- floor(x \/ 2^l)$; $r <- x mod 2^l$
+ $"first" <- "đếm"(h)$; $"after" <- "đếm"(h + 1)$
+ *trong khi* $"first" < "after"$ *làm*
  + $"mid" <- floor(("first" + "after") \/ 2)$
  + *nếu* $L["mid"] < r$ *thì* $"first" <- "mid" + 1$ *ngược lại* $"after" <- "mid"$
+ *trả về* $"first"$
] <tt-ef>

#menh-de("4.2", ten: [đọc và tìm trên dữ liệu nén])[Với một thư mục phụ dùng 32 bit cho mỗi 512 bit của $H$, đọc được $x_i$ và chạy được @tt-ef trong $O(log n)$ ở trường hợp xấu nhất.]

#chung-minh[
  _Tính đúng._ Theo (b), ban đầu first và after là hai đầu của nhóm phần tử có phần cao đúng bằng $h$. Phần tử trước nhóm có phần cao nhỏ hơn $h$ nên nhỏ hơn $x$, phần tử sau nhóm lớn hơn $x$. Trong nhóm, thứ tự của các số là thứ tự của phần thấp, nên tìm nhị phân cho phần tử đầu tiên có phần thấp không nhỏ hơn $r$. Nếu cả nhóm nhỏ hơn $x$ thì vòng lặp dừng ở phần tử ngay sau nhóm.

  _Thời gian._ Theo Định lý 4.1, $H$ dài dưới $3n$ bit. Thư mục ghi số bit 1 trước mỗi mốc 512 bit. Tìm bit thứ $k$ là tìm nhị phân trên thư mục, tốn $O(log n)$, rồi đếm bit trong 8 từ máy. Tìm nhị phân trong nhóm tốn $O(log n)$.
]

Khi giao với một danh sách ngắn, các giá trị cần tìm tăng dần, nên chương trình giữ một con trỏ và nhảy qua phần cao bằng cách đếm bit theo từ máy. Mỗi bit của $H$ chỉ đi qua một lần, nên cả $m$ lần tìm tốn $O(m + n)$.

=== VByte và cận dưới

Để đối chứng, ViSearch cài thêm VByte, mã ghi các khoảng cách $g_i = x_i - x_(i-1) - 1$ (với $x_(-1) = -1$) theo cơ số 128, chữ số thấp trước. Bit cao nhất của mỗi byte cho biết còn byte tiếp hay không.

#menh-de("4.3")[Mã VByte giải mã được duy nhất và dùng $max(1, ceil(log_128 (g_i + 1)))$ byte cho phần tử thứ $i$. Có mốc nhảy cho mỗi 128 phần tử thì tìm phần tử nhỏ nhất $>= x$ tốn $O(log n + 128)$ bước.]

#chung-minh[
  Chỉ byte cuối của mỗi số có bit cao bằng 0, nên ranh giới giữa các số được xác định. Số $g$ có $max(1, ceil(log_128 (g + 1)))$ chữ số trong cơ số 128. Mốc nhảy của một khối ghi phần tử đứng ngay trước khối. Lấy khối cuối cùng có mốc nhỏ hơn $x$ bằng tìm nhị phân. Mọi phần tử trước khối nhỏ hơn $x$, còn mốc của khối kế tiếp, tức phần tử cuối của khối này, không nhỏ hơn $x$. Vậy chỉ phải giải nén một khối.
]

#menh-de("4.4", ten: [cận dưới của lý thuyết thông tin])[Mọi mã tiền tố cho các tập con $n$ phần tử của ${0, ..., u-1}$ đều dùng ít nhất $log_2 binom(u, n) >= n log_2 (u\/n)$ bit cho một tập nào đó. Elias–Fano vượt $n log_2 (u\/n)$ chưa tới 3 bit cho mỗi phần tử.]

#chung-minh[
  Nếu mọi từ mã dài không quá $b$ bit thì theo bất đẳng thức Kraft $binom(u, n) 2^(-b) <= 1$, tức $b >= log_2 binom(u, n)$. Số $binom(u, n)$ là tích của $(u - i)\/(n - i)$ với $i = 0, ..., n - 1$, mỗi thừa số không nhỏ hơn $u\/n$. Theo Định lý 4.1, phần vượt không quá $2n + n(ceil(log_2 (u\/n)) - log_2 (u\/n)) < 3n$.
]

Chỉ mục còn phải lưu tần suất và vị trí. Theo Vigna @vigna, cả hai đưa được về dãy tăng ngặt để dùng chung một mã. Với một từ có mặt trong $d_0 < d_1 < ...$, ViSearch lưu ba dãy. Dãy (1) là số hiệu tài liệu. Dãy (2) là tần suất cộng dồn, gồm các số $S_i - 1$ với $S_i = "tf"(t, d_0) + ... + "tf"(t, d_i)$. Dãy (3) là các vị trí, với vị trí ở tài liệu sau được cộng thêm tổng (vị trí cuối $+ 1$) của các tài liệu trước. Muốn lấy lại thì dùng $"tf"(t, d_i) = S_i - S_(i-1)$, và các vị trí của $t$ trong $d_i$ là những phần tử của dãy (3) có chỉ số từ $S_(i-1)$ tới $S_i - 1$. Kích thước của cả ba dãy tính được từ ba số nên khỏi lưu con trỏ tới từng danh sách.

== T5. Tìm $k$ kết quả tốt nhất

Trên 1.000 truy vấn thử, một truy vấn khớp trung bình #so(dung.ranked.bm25.mean_documents_matching, le: 0) trong 100.000 tài liệu, nhưng người dùng chỉ xem 10. WAND @broder tránh chấm điểm phần lớn số tài liệu ấy. Nó dựa vào chỗ mỗi từ chỉ góp được một lượng điểm có hạn. Cộng cận trên của mọi từ có trong một tài liệu mà vẫn thua kết quả thứ $k$ đang giữ, thì tài liệu ấy chắc chắn không lọt vào top-$k$, khỏi phải chấm. Cận càng sát thì bỏ qua được càng nhiều. ViSearch vì vậy thêm ý tưởng cận theo khối của Ding và Suel @ding-suel: chia số hiệu tài liệu thành các _cửa sổ_ $W$ gồm 16 số liền nhau, và cho mỗi đơn vị một cận riêng trong từng cửa sổ.

Gọi $b(r, W)$ là một số không nhỏ hơn $w(r, d)$ với mọi $d in W$ chứa đơn vị $r$, và $b(W)$ là tổng các $b(r, W)$ trên những đơn vị có mặt trong $W$. Gọi $R$ là tập $k$ kết quả tốt nhất tìm được tới lúc này. _Ngưỡng_ $theta$ là điểm của phần tử kém nhất trong $R$, hoặc $-infinity$ khi $R$ chưa đủ $k$ phần tử. Mỗi đơn vị $r$ có một con trỏ trên danh sách nén, đang chỉ tới tài liệu $c_r$.

#thuat-toan([WAND trong một cửa sổ $W$.], [các cận $b(r, W)$, con trỏ $c_r$, tập $R$ và ngưỡng $theta$], [$R$ sau khi đã xét hết $W$])[
+ *nếu* $b(W) < theta$ *thì dừng*: không phải đọc danh sách nào
+ đưa mỗi con trỏ tới tài liệu đầu tiên không nhỏ hơn đầu cửa sổ
+ *lặp*
  + đánh số lại các đơn vị sao cho $c_1 <= c_2 <= ... <= c_m$
  + tìm _trục_: vị trí nhỏ nhất $p$ có $c_p in W$ và $b(1, W) + ... + b(p, W) >= theta$; không có thì *dừng*
  + *nếu* $c_1 < c_p$ *thì* đưa mọi con trỏ nhỏ hơn $c_p$ tới tài liệu đầu tiên không nhỏ hơn $c_p$
  + *ngược lại* $d <- c_p$; tính $S(d)$; đưa các con trỏ đang ở $d$ qua khỏi $d$; nếu $d$ còn dùng thì $R <- "top"_k (R union {d})$
] <tt-wand>

#figure(
  caption: [Một bước của WAND trong cửa sổ gồm các tài liệu từ 32 tới 47, với $theta = 6$. Tổng dồn của các cận vượt ngưỡng lần đầu ở "phong", nên trục là tài liệu 40. Tài liệu từ 33 tới 39 chứa nhiều nhất "kẻ" và "bàng", điểm không quá 4,0, nên hai con trỏ đầu nhảy thẳng tới 40.],
  bang(
    columns: (0.9fr, 1.2fr, 1.2fr, 0.9fr, 2.6fr), align: (left, center, center, center, left),
    dau: ([Đơn vị $r$], [Tài liệu $c_r$], [Cận $b(r, W)$], [Tổng dồn], []),
    [kẻ], [33], [2,1], [2,1], [nhảy tới tài liệu đầu tiên $>= 40$],
    [bàng], [36], [1,9], [4,0], [nhảy tới tài liệu đầu tiên $>= 40$],
    [*phong*], [*40*], [*2,4*], [*6,4*], [*trục, vì $"6,4" >= 6$*],
    [nha], [41], [0,9], [], [chưa cần xét],
  ),
) <hinh-wand>

=== Cận vẫn đúng khi kho thay đổi

Với BM25, cận phụ thuộc độ dài trung bình $A$ của cả kho, mà số này đổi mỗi khi thêm hoặc xóa tài liệu. Tính lại mọi cận sau mỗi lần cập nhật thì mất hết ý nghĩa của cập nhật tăng dần. ViSearch lưu sẵn giá trị lớn nhất, trong từng cửa sổ, của độ bão hòa $f_A (d) = "tf" \/ ("tf" + K_d (A))$, tính theo độ dài trung bình $A_0$ của riêng đoạn chỉ mục chứa cửa sổ ấy. Một đoạn đã dựng thì không bao giờ sửa (@cap-nhat), nên $A_0$ cũng không đổi. Tới lúc truy vấn mới hiệu chỉnh, theo bổ đề sau.

#bo-de("5.1")[Nếu $A <= A_0$ thì $f_A (d) <= f_(A_0) (d)$. Nếu $A > A_0$ thì $f_A (d)$ không quá 1 và không quá $(A\/A_0) dot f_(A_0) (d)$.]

#chung-minh[
  Viết $K_d (A) = c_0 + c_1 abs(d) \/ A$ với $c_0 = k_1 (1 - b)$, $c_1 = k_1 b$. Số này giảm theo $A$ nên $f_A (d)$ tăng theo $A$, được trường hợp đầu. Nếu $rho = A \/ A_0 > 1$ thì $c_0 >= c_0 \/ rho$, nên $K_d (A) >= K_d (A_0) \/ rho$ và
  $ f_A (d) <= "tf" / ("tf" + K_d (A_0) \/ rho) = (rho "tf") / (rho "tf" + K_d (A_0)) <= rho dot "tf" / ("tf" + K_d (A_0)) = rho f_(A_0) (d). $
  Hiển nhiên $f_A (d) < 1$.
]

Gọi $m(r, W)$ là giá trị lớn nhất của $f_(A_0) (d)$ với $d in W$. Cận sau đây đúng ở mọi thời điểm:
$ b(r, W) = "idf"(r) dot (k_1 + 1) dot min(1, max(1, A\/A_0) dot m(r, W)). $
Với TF-IDF, giá trị được lưu là tần suất lớn nhất, không phụ thuộc độ dài.

=== Tính đúng và chi phí

#dinh-ly("5.2", ten: [WAND cho đúng kết quả của vét cạn])[Gọi $M$ là tập tài liệu của $D$ chứa ít nhất một đơn vị của $Q$. Với mọi $k >= 1$ và mọi thứ tự xét cửa sổ, sau khi @tt-wand chạy trên mọi cửa sổ thì $R = "top"_k (M)$ theo thứ tự $prec$ của @xep-hang.]

#chung-minh[
  Gọi $X subset.eq M$ là tập tài liệu đã _xét xong_, tức là đã được chấm hoặc đã bị bỏ qua. Ta chứng minh bất biến $R = "top"_k (X)$. Khi thuật toán dừng thì $X = M$.

  _Nhận xét 1._ Nếu $abs(R) = k$, $R = "top"_k (X)$ và $S(d) < theta$ thì $"top"_k (X union {d}) = R$, vì cả $k$ phần tử của $R$ đều đứng trước $d$. Phải là nhỏ hơn hẳn, vì tài liệu có điểm bằng $theta$ mà số hiệu nhỏ hơn vẫn chen vào được. _Nhận xét 2._ $"top"_k ("top"_k (X) union {d}) = "top"_k (X union {d})$. Vì $X$ chỉ lớn lên nên $theta$ không bao giờ giảm.

  _Bỏ cả cửa sổ._ Nếu $b(W) < theta$ thì mỗi $d in W inter M$ có $S(d) <= b(W) < theta$. Theo nhận xét 1, thêm cả $W inter M$ vào $X$ không đổi $R$. _Bên trong cửa sổ,_ ta giữ thêm một bất biến: mọi $d in W inter M$ chưa xét xong đều có $c_r <= d$ với mọi đơn vị $r$ có trong $d$. Sau dòng 2 điều này đúng.

  Xét trường hợp không có trục, và lấy $d in W inter M$ chưa xét xong. Các đơn vị có trong $d$ đều có con trỏ $<= d$, nên chúng thuộc nhóm đơn vị có con trỏ còn trong cửa sổ, mà tổng cận của cả nhóm nhỏ hơn $theta$. Vậy $S(d) < theta$, và bỏ qua mọi tài liệu còn lại của cửa sổ là đúng.

  Xét trường hợp có trục, $d_0 = c_p$, và lấy $d < d_0$ chưa xét xong. Các đơn vị có trong $d$ có con trỏ $<= d < d_0$ nên đứng trước trục, và tổng cận của mọi đơn vị đứng trước trục nhỏ hơn $theta$. Vậy bỏ qua mọi $d < d_0$ là đúng. Nếu $c_1 < d_0$, các con trỏ được đưa lên chỉ vượt qua những tài liệu vừa được bỏ. Nếu $c_1 = d_0$ thì mọi con trỏ $>= d_0$, mà đơn vị nào có trong $d_0$ thì con trỏ của nó cũng $<= d_0$, nên đúng bằng $d_0$. Vậy $S(d_0)$ được cộng đủ, và theo nhận xét 2 bất biến được giữ.

  Mỗi vòng hoặc kết thúc cửa sổ, hoặc đưa ít nhất một con trỏ tiến lên, nên thuật toán dừng. Lập luận không dùng gì về thứ tự của các cửa sổ.

  _Số thực dấu phẩy động._ Điểm của $d$ do cùng một hàm tính, cộng theo cùng thứ tự, dù cắt tỉa hay vét cạn, nên hai bên bằng nhau tới từng bit. Tổng của nhiều nhất 64 số không âm có sai số tương đối dưới $10^(-14)$, còn mỗi cận được nới thêm $10^(-9)$ lần, nên các bất đẳng thức trên vẫn đúng giữa các số đã làm tròn.
]

#menh-de("5.3", ten: [những tài liệu bắt buộc phải chấm])[Trong cửa sổ được xét, tài liệu $d$ được chấm khi và chỉ khi tổng các $b(r, W)$ trên các đơn vị $r$ có trong $d$ không nhỏ hơn $theta$ lúc thuật toán đi tới $d$.]

#chung-minh[
  Nếu $d$ được chấm thì $c_1 = ... = c_p = d$ và $b(1, W) + ... + b(p, W) >= theta$, mà các đơn vị $1, ..., p$ đều có trong $d$. Ngược lại, theo chứng minh trên, $d$ chỉ bị bỏ qua khi tổng ấy nhỏ hơn $theta$.
]

Theo mệnh đề này, muốn chấm ít hơn thì chỉ có hai đường: thu nhỏ cửa sổ cho cận chặt hơn, hoặc làm ngưỡng lên cao sớm hơn. ViSearch làm cả hai. Nó xét trước 32 cửa sổ có $b(W)$ lớn nhất để kéo $theta$ lên cao, rồi mới xét các cửa sổ còn lại theo thứ tự.

Trường hợp xấu nhất là khi mọi tài liệu có cùng điểm. Không bỏ qua được tài liệu nào, WAND phải chấm tất cả như vét cạn. Mỗi lần một con trỏ tiến, việc xếp lại đưa nó qua nhiều nhất $m$ đơn vị khác, nên phần duyệt tốn $O(m sum_t "df"(t))$. Mỗi tài liệu được chấm tốn thêm $O(log k)$ cho đống nhị phân.

#menh-de("5.4", ten: [điểm thưởng tên bài])[Gọi $C$ là tập tài liệu có tên thỏa truy vấn. Khi đó $"top"_k (M)$ theo $F$ nằm trong $"top"_k (M)$ theo $S$ hợp với $C$.]

#chung-minh[
  Đặt $R = "top"_k (M)$ theo $S$ và lấy $d in M$ ngoài $R union C$. Vì $d in.not R$ nên $abs(R) = k$, và mỗi $d' in R$ đứng trước $d$ theo $S$. Vì $d in.not C$ nên $F(d) = S(d) <= S(d') <= F(d')$. Nếu $F(d') = F(d)$ thì cả hai dấu bằng xảy ra, khi đó $S(d') = S(d)$ và $d' < d$. Vậy cả $k$ phần tử của $R$ đứng trước $d$ theo $F$.
]

Nhờ đó chỉ cần chạy WAND một lần theo $S$, rồi chấm lại $F$ trên tập nhỏ $R union C$.

== T6. Tìm chịu lỗi chính tả <t6>

=== Khoảng cách có trọng số

Khoảng cách Levenshtein @levenshtein đếm số phép chèn, xóa, thay chữ. Với tiếng Việt, gõ sai dấu thanh ("trưởng" thay cho "trường") thường gặp và nhẹ hơn gõ sai chữ, nên chỉ bị tính nửa lỗi. Để khỏi viết số lẻ, ta đếm theo nửa đơn vị. Gọi $Gamma$ là tập chữ cái đã kèm dấu thanh, $epsilon$ là ký hiệu rỗng, và $c(x, y)$ là chi phí đổi $x$ thành $y$. Nó bằng 0 nếu $x = y$, bằng 1 nếu $x$, $y$ là hai chữ chỉ khác nhau ở dấu thanh, kể cả có và không có dấu, và bằng 2 ở mọi trường hợp khác, kể cả với $epsilon$.

Muốn so hai xâu, ta viết chúng thành hai hàng, chữ nào ứng với chữ nào thì đặt cùng cột, chỗ chèn hay xóa thì để $epsilon$. Một cách viết như vậy là một _phép gióng_ của $x$ và $y$, tức một dãy cột $(a_i, b_i)$, mỗi cột khác $(epsilon, epsilon)$, sao cho nối các $a_i$ được $x$ và nối các $b_i$ được $y$. Khoảng cách $"ed"(x, y)$ là một nửa tổng chi phí nhỏ nhất của các phép gióng.

#dinh-ly("6.1")[$"ed"$ là một metric trên tập mọi xâu chữ cái của $Gamma$.]

#chung-minh[
  _$c$ là một metric trên $Gamma union {epsilon}$._ Không âm, đối xứng, và $c(x, y) = 0$ khi và chỉ khi $x = y$ đều hiển nhiên. Giả sử $c(x, z) > c(x, y) + c(y, z)$. Vì $c <= 2$ nên vế phải không quá 1, tức một trong hai số hạng bằng 0. Khi đó $y = x$ hoặc $y = z$ và hai vế bằng nhau, mâu thuẫn.

  _Đồng nhất và đối xứng._ Tổng các số không âm bằng 0 thì mọi cột có $a_i = b_i$, nên $"ed"(x, y) = 0$ khi và chỉ khi $x = y$. Đổi chỗ hai hàng của phép gióng cho tính đối xứng.

  _Bất đẳng thức tam giác._ Lấy phép gióng tối ưu $alpha$ của $(x, y)$ và $beta$ của $(y, z)$. Hàng dưới của $alpha$ và hàng trên của $beta$, sau khi bỏ $epsilon$, cùng là $y$. Ta trộn hai phép gióng từ trái sang phải. Cột $(a, epsilon)$ của $alpha$ cho bộ ba $(a, epsilon, epsilon)$, cột $(epsilon, e)$ của $beta$ cho $(epsilon, epsilon, e)$, còn hai cột cùng ứng với chữ thứ $k$ của $y$ cho $(a, y_k, e)$. Bỏ thành phần giữa và bỏ các cột $(epsilon, epsilon)$ thì được một phép gióng của $(x, z)$. Áp dụng bất đẳng thức tam giác của $c$ cho từng bộ ba, chi phí của nó không quá chi phí của $alpha$ cộng chi phí của $beta$.
]

ViSearch tính $"ed"$ bằng quy hoạch động của Wagner và Fischer @wagner-fischer. Cột cuối của phép gióng tối ưu chỉ có ba dạng (thay, xóa, chèn), nên chi phí nhỏ nhất $E[i, j]$ để đổi $i$ chữ đầu của $x$ thành $j$ chữ đầu của $y$ là số nhỏ nhất trong $E[i-1, j-1] + c(x_i, y_j)$, $E[i-1, j] + 2$ và $E[i, j-1] + 2$, với hai biên $E[i, 0] = 2 i$ và $E[0, j] = 2 j$. Thời gian $O(abs(x) dot abs(y))$, bộ nhớ $O(abs(y))$ vì chỉ nhớ một hàng. Nếu SETH đúng thì không có thuật toán nào nhanh hơn hẳn về bậc @backurs-indyk, nên phải giảm số lần tính khoảng cách.

=== Cây BK

Cây Burkhard–Keller @burkhard-keller làm việc đó. Nó lưu từ điển sao cho mọi từ ở cây con theo cạnh nhãn $k$ của nút $v$ cách $v$ đúng $k$. Muốn chèn từ $w$ thì đi từ gốc xuống, tại nút $v$ theo cạnh nhãn $"ed"(v, w)$, chưa có cạnh đó thì tạo nút mới. Lúc tìm, bất đẳng thức tam giác cho biết bỏ được cạnh nào.

#thuat-toan([Tìm trên cây BK.], [từ $q$, bán kính $delta$], [mọi từ $w$ trong cây có $"ed"(q, w) <= delta$])[
+ đưa gốc của cây vào ngăn xếp
+ *trong khi* ngăn xếp còn nút *làm*
  + lấy một nút $v$ ra khỏi ngăn xếp; $n <- "ed"(q, v)$
  + *nếu* $n <= delta$ *thì* ghi $v$
  + đưa vào ngăn xếp mọi con của $v$ có nhãn $k$ thỏa $abs(n - k) <= delta$
] <tt-bk>

#hinh("cay-bk", [Tìm "tưởng" với $delta = 1\/2$ trên cây BK. Khoảng cách tới gốc là $"1,5"$ (thừa "r" và sai dấu), nên chỉ đi vào các cạnh có nhãn từ 1 tới 2. Hai từ ở nhánh $1\/2$ bị bỏ mà không phải tính khoảng cách.]) <hinh-bk>

#dinh-ly("6.2", ten: [cắt tỉa không bỏ sót])[@tt-bk trả về đúng ${w in T : "ed"(q, w) <= delta}$.]

#chung-minh[
  Từ nào được ghi cũng đã được tính khoảng cách nên không có kết quả thừa. Ngược lại, lấy $w in T$ với $"ed"(q, w) <= delta$ và xét đường đi từ gốc tới $w$. Tại một nút $v != w$ trên đường đi, $w$ nằm trong cây con theo cạnh nhãn $k = "ed"(v, w)$. Theo bất đẳng thức tam giác và tính đối xứng, $n = "ed"(q, v)$ và $k = "ed"(v, w)$ chênh nhau không quá $"ed"(q, w) <= delta$, nên phép tìm đi vào đúng cạnh đó. Theo quy nạp, phép tìm tới được $w$.
]

#vi-du("6.3", ten: [không phải metric thì cây BK sai])[Một phương án tự nhiên là cho "thêm hoặc bỏ dấu" giá 0,5 nhưng "đổi dấu này thành dấu khác" giá 1,5. Khi đó từ "á" tới "à" tốn 1,5, trong khi đi vòng qua "a" chỉ tốn 1, và bất đẳng thức tam giác hỏng. Xét cây có gốc "á" và con "à" (nhãn 1,5). Hỏi "a" với bán kính 0,5 thì khoảng cách tới gốc là 0,5 nên chỉ xét các nhãn từ 0 tới 1, và bỏ sót "à" dù "à" cách "a" đúng 0,5. Vì vậy mọi thay đổi về dấu thanh trong ViSearch đều có cùng giá.]

Trong trường hợp xấu nhất phép tìm xét cả cây, tốn $O(abs(T) dot L^2)$ với $L$ là độ dài từ. Còn thực tế cắt được bao nhiêu thì E4 đo.

== F5. Cập nhật tăng dần <cap-nhat>

Dãy nén rất gọn nhưng không chèn thêm được vào giữa, nên ViSearch không bao giờ sửa dữ liệu đã nén. Chỉ mục là một dãy _đoạn_ bất biến, mỗi đoạn là một chỉ mục nhỏ cho một khoảng số hiệu tài liệu, các khoảng rời nhau, kèm một xâu bit ghi những tài liệu còn dùng. Thêm tài liệu là tạo một đoạn mới ở cuối, xóa tài liệu là tắt bit của nó và ghi lại số tài liệu đã xóa của từng từ. Để số đoạn không tăng mãi, chừng nào đoạn áp chót không lớn hơn hai lần đoạn chót, tính theo số từ, chương trình gộp hai đoạn ấy làm một. Ý này giống cách chia theo cấp số nhân của Lester và cộng sự @lester.

#menh-de("7.1", ten: [gộp logarit])[Sau mỗi lần thêm, chỉ mục có $n >= 1$ từ (đếm cả lặp) gồm không quá $2 + log_2 n$ đoạn. Nếu chỉ thêm, tổng chi phí gộp là $O(log n)$ cho mỗi từ, tính trung bình.]

#chung-minh[
  _Số đoạn._ Việc gộp chỉ dừng khi đoạn áp chót lớn hơn hai lần đoạn chót, còn các cặp phía trước đã thỏa điều kiện này từ trước. Gọi $e$ là số đoạn. Đoạn áp chót có ít nhất 1 từ, và mỗi bước ngược lên đầu cỡ đoạn tăng hơn gấp đôi, nên đoạn đầu có ít nhất $2^(e-2)$ từ. Vậy $2^(e-2) <= n$.

  _Chi phí._ Giả sử lô mới $s$ từ làm gộp các đoạn cũ cỡ $b_1 < b_2 < ... < b_m$, với $b_(i+1) > 2 b_i$. Số từ phải chép là
  $ sum_(i=1)^m (s + b_1 + ... + b_i) <= m s + sum_(i=1)^m 2 b_i <= m s + 4 b_m. $
  Phần $m s$ chia cho $s$ từ mới, mỗi từ chịu $m = O(log n)$, một lần duy nhất. Phần $4 b_m$ chia cho các từ của đoạn $b_m$, mỗi từ chịu 4. Lần gộp cuối xảy ra vì $b_m$ không quá hai lần cỡ của phần gộp vào. Đoạn chứa các từ ấy do đó lớn lên ít nhất 1,5 lần, và mỗi từ chịu phí này không quá $log_"1,5" n$ lần.
]

#menh-de("7.2", ten: [tương đương với dựng lại])[Sau mọi chuỗi thêm, xóa và gộp, mọi truy vấn cho cùng kết quả và cùng điểm với chỉ mục dựng lại từ đầu trên các tài liệu còn dùng, giữ nguyên số hiệu.]

#chung-minh[
  Kết quả và điểm chỉ phụ thuộc $D$, $I$, $P$, $N$ và $A$, nên chỉ cần xem từng thao tác có giữ đúng các đại lượng này không. Xâu bit còn dùng chính là $D$. Danh sách của từ $t$ trong các đoạn, lọc qua xâu bit, cho đúng $I(t)$ và các $P(t, d)$, vì các đoạn phủ những khoảng số hiệu rời nhau và không bao giờ bị sửa. Tổng $"df"$ của các đoạn trừ số tài liệu đã xóa chứa $t$ là $abs(I(t))$. Còn $N$ và tổng độ dài thì được cộng trừ khi thêm, xóa. Phép gộp chỉ chép lại các lần xuất hiện của tài liệu còn dùng theo đúng thứ tự, đồng thời trừ số tài liệu bị loại khỏi bộ đếm đã xóa, nên không đổi đại lượng nào.
]

== Phần mở rộng: tìm theo mẫu bằng chỉ mục FM <mau-fm>

Người tìm có khi chỉ nhớ một phần của từ. _Mẫu_ là một từ có dấu \*, mỗi dấu thay cho một dãy chữ bất kỳ, kể cả dãy rỗng, như `th*ng` khớp "thắng", "thông". Có \* ở cuối thì dễ, vì trong từ điển đã xếp thứ tự các từ cùng phần đầu nằm liền nhau. Khi \* đứng trước, như `*egger`, cách hiển nhiên phải đem mẫu so với từng từ của từ điển. Chỉ mục FM @ferragina-manzini tránh được việc đó, và mọi tính toán của nó quy về phép tìm trên danh sách nén đã có ở T4.

Bỏ dấu mọi từ trong từ điển, xếp theo thứ tự thành $w_0 <= w_1 <= ... <= w_(m-1)$ rồi viết liền thành chuỗi $X = \$ w_0 \$ w_1 \$ ... \$ w_(m-1) \$ "#"$, trong đó \$ nhỏ hơn mọi chữ còn \# lớn hơn mọi chữ. Gọi $n$ là độ dài của $X$. Xếp mọi hậu tố của $X$ theo thứ tự từ điển và gọi hậu tố đứng thứ $j$, đếm từ 0, là _hàng_ $j$. Những hậu tố bắt đầu bằng cùng một chuỗi $P$ đứng liền nhau, và ta gọi đó là _khoảng hàng_ của $P$. Khoảng gồm các hàng từ $a$ tới $b - 1$ được viết là $(a, b)$.

Với mỗi ký hiệu $c$, gọi $C_c$ là số hậu tố bắt đầu bằng ký hiệu nhỏ hơn $c$, $A_c$ là tập các hàng mà ngay trước hậu tố là ký hiệu $c$, và $r_c (x)$ là số phần tử nhỏ hơn $x$ của $A_c$. Dãy các ký hiệu đứng trước, đọc theo hàng, là biến đổi Burrows–Wheeler @burrows-wheeler của $X$, còn các tập $A_c$ là chỉ mục ngược của dãy ấy. Định lý sau cho phép nối thêm một chữ vào đầu chuỗi đang tìm chỉ bằng hai lần tính $r_c$.

#dinh-ly("8.1", ten: [tìm lùi])[Với mọi khoảng hàng $(a, b)$ và ký hiệu $c$ khác \#, các hậu tố $c S$ có $S$ ở một hàng của $(a, b)$ chiếm đúng khoảng $(C_c + r_c (a), C_c + r_c (b))$. Nói riêng, nếu $(a, b)$ là khoảng của $P$ thì khoảng mới là khoảng của $c P$.]

#chung-minh[
  Các hậu tố bắt đầu bằng $c$ đứng liền nhau, từ hàng $C_c$. Mỗi hậu tố ấy có dạng $c S$ với $S$ khác rỗng, ở một hàng $x in A_c$, và chúng xếp theo thứ tự của $S$, nên $c S$ ở hàng $C_c + r_c (x)$. Khi $x$ chạy qua các phần tử của $A_c$ từ $a$ tới $b - 1$, $r_c (x)$ nhận đúng các giá trị từ $r_c (a)$ tới $r_c (b) - 1$. Phần sau đúng vì $c S$ bắt đầu bằng $c P$ khi và chỉ khi $S$ bắt đầu bằng $P$.
]

Mỗi $r_c (x)$ là chỉ số của phần tử nhỏ nhất $>= x$ trong $A_c$, nên @tt-ef tính được trên danh sách nén. @tt-mau dùng thêm nhận xét của Ferragina và Venturini @ferragina-venturini. Vì các từ xếp tăng, dấu \$ trước $w_k$ ở hàng $k$, dấu \$ sau nó ở hàng $k + 1$, nên dịch khoảng hàng thêm một là đi từ đầu sang cuối từ.

#thuat-toan([Tìm từ theo mẫu. $"lùi"(p, a, b)$ là khoảng của các hậu tố $p S$ có $S$ ở một hàng của $(a, b)$.],
  [mẫu $p_0 * p_1 * ... * p_s$], [mọi từ của từ điển khớp mẫu])[
+ *hàm* $"lùi"(p, a, b)$
  + *với mỗi* chữ $c$ của $p$, từ phải sang trái *làm* $a <- C_c + r_c (a)$; $b <- C_c + r_c (b)$
  + *trả về* $(a, b)$
+ $(a, b) <- "lùi"(\$ p_0, 0, n)$, bỏ hàng của hậu tố \$\#; đó là các từ bắt đầu bằng $p_0$
+ $G_s <- "lùi"(p_s, a + 1, b + 1)$, là các từ có cả hai đầu; $G_i <- "lùi"(p_i, 0, n)$ với $0 < i < s$
+ chọn khoảng ngắn nhất trong $(a, b), G_1, ..., G_s$; với mỗi hàng của nó, bỏ dần chữ đầu của hậu tố tới dấu \$ kế tiếp; dấu ấy ở hàng $k + 1$ thì từ cần xét là $w_k$
+ *trả về* những từ $w_k$ khớp mẫu
] <tt-mau>

#menh-de("8.2", ten: [dung lượng])[Nén bằng Elias–Fano, các danh sách $A_c$ dùng ít hơn $n (H_0 + 3)$ bit, với $n H_0$ là tổng của các số $n_c log_2 (n \/ n_c)$ và $n_c = abs(A_c)$, tức $H_0$ là entropy của $X$ không kể dấu \# ở cuối.]

#chung-minh[
  $A_c$ gồm $n_c$ số nhỏ hơn $n$. Theo Định lý 4.1, nó dùng ít hơn $2 n_c + n_c ceil(log_2 (n \/ n_c))$ bit, tức ít hơn $3 n_c + n_c log_2 (n \/ n_c)$. Cộng theo mọi $c$ thì được cận đã nêu, vì tổng các $n_c$ là $n - 1$ (chỉ có $X$ là hậu tố không có ký hiệu đứng trước).
]

#bo-de("8.3", ten: [khớp tham lam])[Từ $w$ khớp mẫu $p_0 * p_1 * ... * p_s$ khi và chỉ khi $w$ có $p_0$ ở đầu, $p_s$ ở cuối, không chồng lên nhau, và trong phần còn lại, lần lượt lấy chỗ sớm nhất sau mảnh trước cho $p_1, ..., p_(s-1)$ thì mảnh nào cũng có chỗ.]

#chung-minh[Nếu có một cách đặt các mảnh thì theo quy nạp, mảnh thứ $i$ của cách tham lam kết thúc không muộn hơn mảnh thứ $i$ của cách ấy, nên mảnh kế tiếp vẫn còn chỗ. Chiều ngược lại hiển nhiên.]

#menh-de("8.4", ten: [một chỉ mục cho cả hai cách gõ])[Nếu từ $t$ khớp mẫu $p$ thì $beta(t)$ khớp mẫu $beta(p)$.]

#chung-minh[$beta$ thay từng chữ một nên $beta(x y) = beta(x) beta(y)$. Cắt $t$ thành các mảnh của $p$ xen với những dãy mà dấu \* thay thế, rồi lấy $beta$ của từng khúc.]

Nhờ vậy, một chỉ mục lập trên các dạng bỏ dấu dùng được cho cả hai cách gõ. Mẫu có dấu thì tìm bằng $beta(p)$ rồi lọc lại. Biết cỡ của mọi khoảng chỉ tốn $O(abs(p) log n)$, nên mẫu quá rộng như `*a*` bị từ chối ngay, trước khi phải liệt kê từ nào. Mỗi từ được liệt kê tốn thêm $O(L log n)$, với $L$ là độ dài từ dài nhất. Lúc dựng chỉ mục, các hậu tố được xếp bằng cách nhân đôi số ký hiệu đem so sau mỗi vòng @manber-myers. Mỗi dấu \$ biết sẵn hạng của mình nên chỉ cần $1 + ceil(log_2 L)$ vòng.

== Độ phức tạp và so sánh các phương án <so-sanh>

@bang-do-phuc-tap gom độ phức tạp của mọi thuật toán trong chương. Ở đó $n$ và $m$ là độ dài hai danh sách, $N$ là số tài liệu, $L$ là độ dài từ, còn ở hai dòng cuối $n$ là cỡ từ điển và cỡ kho. Việc nào cũng có ít nhất hai cách làm. @bang-phuong-an đặt chúng cạnh nhau, kèm số đo ở @thuc-nghiem và lý do chọn. Những cách không được chọn vẫn được giữ lại để đối chứng.

#figure(
  caption: [Độ phức tạp trong trường hợp xấu nhất.],
  bang(
    columns: (auto, 1.55fr, 0.85fr, 1.2fr), align: (left, left, left, left),
    dau: ([Thao tác], [Thời gian], [Bộ nhớ thêm], [Cận dưới hoặc độ khó]),
    [Trộn (giao, hợp, hiệu)], [$Theta(n + m)$], [kết quả], [$Omega(n)$ khi $m = Theta(n)$],
    [Giao nhảy], [$O(n log(1 + m\/n))$], [kết quả], [$Omega(n log(1 + m\/n))$],
    [Phép toán xâu bit], [$Theta(N\/64)$], [$N$ bit], [],
    [Tối ưu truy vấn], [$O(abs(q))$ nhân chiều cao cây], [$O(abs(q))$], [cách rẻ nhất: co-NP-khó],
    [Elias–Fano: đọc, tìm], [$O(log n)$], [$abs(H)\/16$ bit], [lưu trữ: $n log_2 (u\/n)$ bit],
    [WAND], [$O(abs(Q))$ lần tổng độ dài các danh sách, cộng $O(log k)$ mỗi tài liệu chấm], [$O(k + abs(Q) N\/16)$], [Mệnh đề 5.3],
    [Khoảng cách có trọng số], [$O(L^2)$], [$O(L)$], [không $O(L^(2 - eta))$ nếu SETH đúng],
    [Tìm trên cây BK], [$O(abs(T) dot L^2)$], [$O(abs(T))$], [],
    [Tìm theo mẫu $p$], [$O(abs(p) log n)$, cộng $O(L log n)$ mỗi từ liệt kê], [$n (H_0 + 3)$ bit], [$Omega(abs(p))$ để đọc mẫu],
    [Thêm tài liệu], [$O(log n)$ mỗi từ, khấu hao], [đoạn đang gộp], [],
  ),
) <bang-do-phuc-tap>

#let lech(k) = so(ds.intersection.real.find(h => h.ratio == k).speedup.median, le: 1)
#let bit(ten) = so(ds.compression.all.bits_per_posting.at(ten))
#let cham(ten) = so(tang.stages.at(ten).scored.mean, le: 0)
#figure(
  caption: [Các phương án đã cân nhắc cho từng việc. Số đo trên 100.000 văn bản.],
  bang(
    columns: (auto, auto, 1fr), align: (left, left, left),
    dau: ([Việc], [Phương án], [Nhận xét và lựa chọn]),
    [Giao hai danh sách], [Trộn], [Nhanh nhất khi hai cỡ gần nhau. *Dùng khi* $m < 16 n$],
    [], [Nhảy], [Nhanh gấp #lech(16) lần trộn khi lệch 16 lần, #lech(4096) lần khi lệch 4.096 lần. *Dùng khi* $m >= 16 n$],
    [], [Xâu bit], [1,4 µs bất kể mật độ, nhưng giữ sẵn mọi xâu thì tốn gấp #so(ds.compression.all.lists * 100000 / 8 / ket-qua("lucene").bytes.ViSearch, le: 0) lần cả chỉ mục. *Dùng cho* phần bù, hợp nhiều tập],
    vach[Lưu danh sách], [Elias–Fano], [#bit("elias_fano") bit mỗi phần tử, tìm được mà không giải nén. *Được chọn*],
    [], [VByte, Roaring], [#bit("vbyte") và #bit("roaring") bit mỗi phần tử],
    vach[Tìm top-10], [Vét cạn], [Chấm trung bình #so(dung.ranked.bm25.mean_documents_matching, le: 0) tài liệu một truy vấn],
    [], [WAND], [Chấm trung bình #cham("có biên dịch") tài liệu với một cận cho cả kho, #cham("cận theo cửa sổ") với cận theo cửa sổ. *Được chọn*],
    vach[Tìm từ gần giống], [Quét từ điển], [#so(mo.lookup.at("delta 1").scan_ms.median, le: 0) ms một từ],
    [], [Cây BK], [#so(mo.lookup.at("delta 1").tree_ms.median, le: 1) ms với $delta = 1$ và #so(mo.lookup.at("delta 2").tree_ms.median, le: 1) ms với $delta = 2$. *Được chọn*],
    vach[Tìm từ khớp mẫu], [Quét từ điển], [#so(mau.patterns.at("*đuôi").scan_ms.median, le: 1) ms một mẫu dạng `*đuôi`],
    [], [Chỉ mục FM], [#so(mau.patterns.at("*đuôi").index_ms.median) ms, và nhỏ hơn chính từ điển. *Được chọn*],
    vach[Thêm một tài liệu], [Dựng lại chỉ mục], [#so(cn.build.steps.last().seconds, le: 0) giây],
    [], [Gộp logarit], [#so(cn.changes.add_ms.median, le: 1) ms, chỉ mục luôn có $O(log n)$ đoạn. *Được chọn*],
  ),
) <bang-phuong-an>

== Hình thức hóa bằng Lean 4 <lean>

Chứng minh trên giấy có thể sai ở một bước không ai để ý. Phần tính đúng của cả sáu bài toán và của phần mở rộng vì vậy được viết lại bằng Lean 4 @lean4 để máy kiểm từng bước (@bang-lean). Thư mục `lean/` có 43 định lý chính trong khoảng 5.100 dòng, không dùng thư viện ngoài và không có `sorry` nào.

Mỗi vòng lặp được viết thành một hàm gọi lại chính nó, và bất biến của chứng minh trên giấy trở thành giả thiết quy nạp. Kiểu dữ liệu của kế hoạch không có phép bù, nên "không còn NOT" đúng ngay theo kiểu. Với WAND, "$k$ kết quả tốt nhất của một tập" là một vị từ mà chỉ đúng một danh sách thỏa, nên chỉ cần chứng minh WAND và vét cạn cùng thỏa nó.

#figure(
  caption: [Các định lý chính đã được Lean kiểm tra.],
  bang(
    columns: (auto, auto, 1fr), align: (left, left, left),
    dau: ([Tên trong Lean], [Ứng với], [Nội dung]),
    [`intersectMerge_correct`, \ `intersectSteps_le`], [1.1–1.3], [Giao trộn cho đúng $A inter B$, tăng ngặt, sau không quá $abs(A) + abs(B)$ vòng lặp. Hợp và hiệu cũng vậy],
    [`Gallop.intersect_correct`, \ `Gallop.intersect_count`], [1.4a, 1.4], [Giao nhảy cho đúng $A inter B$ sau không quá $n (2 ceil(log_2 (1 + m\/n)) + 4)$ phép so sánh],
    [`toSorted_ofSorted`, \ `inter_eq_merge`], [2.1], [Ghi vào xâu bit rồi đọc ra được đúng danh sách cũ. Phép toán trên từ máy trùng với phép trộn, sau đúng $ceil(N\/64)$ phép tính],
    [`Phrase.mem_search`], [2.2], [Giao các tập địa chỉ đã dời cho đúng những chỗ khớp],
    [`optimize_correct`, \ `search_correct`], [3.1], [Kế hoạch có đúng nghĩa của truy vấn. Tính nó bằng các phép trộn thì được đúng $⟦q⟧$],
    [`bits_le`, `decode_encode`, \ `nextGeq_correct`], [4.1–4.3], [Cận số bit của Elias–Fano. Giải nén ra đúng dãy cũ. Tìm đúng phần tử nhỏ nhất $>= x$ trên dữ liệu nén],
    [`search_eq_exhaustive`], [5.2], [WAND và vét cạn cho cùng tài liệu, điểm và thứ tự],
    [`lev_triangle`, `program_eq_lev`, \ `search_words`], [6.1, 6.2], [$"ed"$ là một metric, quy hoạch động tính đúng nó, và cây BK trả về đúng các từ trong bán kính],
    [`FMIndex.mem_find`], [8.1, 8.3], [Tìm theo mẫu trả về đúng những từ khớp mẫu],
  ),
) <bang-lean>

Có những điều trên giấy chỉ cần một câu mà ở đây phải làm kỹ. Lean đòi chứng minh mọi hàm đều dừng, nên vòng lặp WAND phải kèm một đại lượng giảm dần là số phần tử mà các con trỏ chưa đi qua. Riêng chi phí của giao nhảy phải chứng minh theo cách khác. Bản trên giấy cần bất đẳng thức Jensen cho hàm log, còn bản Lean dùng một bất đẳng thức trên số tự nhiên: với mọi $c$ và $y >= 1$ có $ell$ thỏa $y <= 2^ell$ và $2^c ell <= 2^c c + y$. Vế phải tuyến tính theo $y$ nên cộng được qua các lần nhảy.

Lệnh `lean/check.py` dựng lại mọi chứng minh rồi hỏi Lean xem từng định lý dựa trên tiên đề nào, và chỉ chấp nhận ba tiên đề chuẩn. Nhưng chứng minh đúng về một mô hình sai thì vô nghĩa. Vì thế `lean/compare.py` đưa cùng dữ liệu ngẫu nhiên vào mô hình Lean và mã Python. Hai bên trả lời giống nhau ở cả 22.200 ca, gồm phép giao và số phép so sánh của nó, xâu bit, cụm từ, truy vấn trên chỉ mục có xóa tài liệu, từng bit của mã nén, top-$k$, khoảng cách, cây BK và mẫu.

Lean chứng minh trên danh sách và số nguyên của Lean, không phải trên mảng NumPy hay mã máy. Chi phí của WAND và cây BK, AND và OR gộp nhiều vế, sai số của số thực, cách xếp bit vào từ máy và cách sắp hậu tố đều nằm ngoài mô hình, chỉ dựa vào chứng minh trên giấy và kiểm thử.
