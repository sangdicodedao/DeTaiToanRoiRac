#import "mau.typ": *

#let den(q) = $bracket.l.stroked #q bracket.r.stroked$
#let dung = ket-qua("correctness")

= Cơ sở toán học và thuật toán <thuat-toan>

Mỗi mục dưới đây trả lời một yêu cầu T1–T6 của đề tài theo cùng trình tự: thuật toán, phát biểu và chứng minh tính đúng, độ phức tạp, rồi cận dưới hoặc lý do không thể làm tốt hơn. Mã trích trong báo cáo được đọc thẳng từ tệp nguồn khi dựng tài liệu, nên các biến $i$, $j$, $k$ trong chứng minh chính là các biến của chương trình đang chạy. Số hiệu của định lý cũng là số hiệu được nhắc trong chú thích của mã nguồn và của các ca kiểm thử.

== T1. Giao, hợp, hiệu trên danh sách tăng ngặt

=== Giao trộn

#trich-ma("visearch/core/setops.py", "intersect_merge", [Giao trộn hai danh sách tăng ngặt])

Viết $A[0..i)$ cho $i$ phần tử đầu của $A$, và $A[i..)$ cho phần còn lại.

#dinh-ly("1.1", ten: [giao trộn])[Với $a$, $b$ tăng ngặt, `intersect_merge` trả về đúng các phần tử của $A inter B$ theo thứ tự tăng ngặt, sau nhiều nhất $|A| + |B|$ vòng lặp.]

#chung-minh[
  Xét bất biến sau ở đầu mỗi vòng lặp:

  (i) `out[0..k)` tăng ngặt và là danh sách các phần tử của $A[0..i) inter B[0..j)$;

  (ii) mọi phần tử của $A[0..i)$ nhỏ hơn mọi phần tử của $B[j..)$, và mọi phần tử của $B[0..j)$ nhỏ hơn mọi phần tử của $A[i..)$.

  _Khởi tạo._ Khi $i = j = k = 0$, các tập đứng trước con trỏ đều rỗng.

  _Duy trì._ Giả sử bất biến đúng và $i < |A|$, $j < |B|$.

  - Nếu $a_i = b_j = x$: theo (ii), $x$ lớn hơn mọi phần tử của $A[0..i)$ và của $B[0..j)$, nên $x$ là phần tử chung mới duy nhất, và ghi $x$ vào cuối `out` vẫn giữ thứ tự tăng ngặt. Vì $a_i = b_j < b_(j+1) < ...$ và $b_j = a_i < a_(i+1) < ...$ nên (ii) đúng với $i + 1$, $j + 1$.
  - Nếu $a_i < b_j$: $a_i$ nhỏ hơn mọi phần tử của $B[j..)$, và theo (ii) lớn hơn mọi phần tử của $B[0..j)$. Vậy $a_i in.not B$, bỏ qua $a_i$ không làm mất phần tử chung nào, và (ii) đúng với $i + 1$.
  - Nếu $a_i > b_j$: đối xứng.

  _Kết thúc._ Mỗi vòng tăng $i + j$ ít nhất 1, mà $i + j <= |A| + |B|$, nên vòng lặp dừng sau nhiều nhất $|A| + |B|$ vòng. Khi dừng, giả sử $i = |A|$. Theo (ii), mọi phần tử của $B[j..)$ lớn hơn mọi phần tử của $A$ nên không phải phần tử chung. Vậy $A inter B = A[0..i) inter B[0..j)$, đúng bằng nội dung của `out`. Trường hợp $j = |B|$ đối xứng.
]

=== Hợp và hiệu

Hợp trộn (`union_merge`) đi hai con trỏ giống hệt, nhưng ghi phần tử nhỏ hơn ở mỗi vòng, rồi chép nốt phần đuôi. Hiệu trộn (`difference_merge`) duyệt $A$ bằng vòng `for` và đẩy con trỏ trên $B$ bằng vòng `while` bên trong.

#dinh-ly("1.2", ten: [hợp trộn])[`union_merge` trả về $A union B$ tăng ngặt sau nhiều nhất $|A| + |B|$ lần ghi.]

#chung-minh[
  Bất biến: `out[0..k)` tăng ngặt, bằng $A[0..i) union B[0..j)$, và mọi phần tử của nó nhỏ hơn mọi phần tử chưa đọc của cả hai dãy. Mỗi vòng ghi $x = min(a_i, b_j)$. Phần tử $x$ lớn hơn mọi phần tử đã ghi (theo bất biến) nên thứ tự được giữ. Khi $a_i = b_j$ cả hai con trỏ cùng tiến, nên $x$ chỉ được ghi một lần. Sau khi ghi, mọi phần tử chưa đọc đều lớn hơn $x$ vì hai dãy tăng ngặt. Khi một dãy đã hết, phần đuôi của dãy kia gồm toàn phần tử lớn hơn những gì đã ghi, nên hai vòng chép đuôi giữ nguyên bất biến. Kết thúc với $i = |A|$, $j = |B|$ thì `out` là $A union B$. Mỗi lần ghi làm $i + j$ tăng ít nhất 1.
]

#dinh-ly("1.3", ten: [hiệu trộn])[`difference_merge` trả về $A without B$ tăng ngặt sau nhiều nhất $|A| + |B|$ bước.]

#chung-minh[
  Ở đầu vòng `for` thứ $i$: `out[0..k)` là $A[0..i) without B$, tăng ngặt; mọi phần tử của $B[0..j)$ nhỏ hơn mọi phần tử của $A[i..)$. Vòng `while` tăng $j$ tới khi $j = |B|$ hoặc $b_j >= a_i$; lúc đó mọi phần tử của $B[0..j)$ nhỏ hơn $a_i$ còn mọi phần tử của $B[j..)$ không nhỏ hơn $a_i$. Vậy $a_i in B$ khi và chỉ khi $j < |B|$ và $b_j = a_i$, đúng điều kiện mà chương trình kiểm tra. Vì $a_i < a_(i+1)$ nên bất biến đúng cho vòng sau. Vòng `for` chạy $|A|$ lần; tổng số lần tăng $j$ trên mọi vòng không quá $|B|$.
]

Cả ba thuật toán dùng thời gian $Theta(|A| + |B|)$ trong trường hợp xấu nhất và không cần bộ nhớ nào ngoài mảng kết quả. Ba định lý này đã được hình thức hóa và kiểm bằng Lean 4 (@lean).

=== Giao nhảy khi hai danh sách lệch cỡ

Từ "của" có trong gần như toàn kho, còn một tên riêng chỉ có trong vài bài. Đọc hết danh sách của "của" để giao với danh sách ngắn kia là lãng phí. Tìm kiếm nhảy (Bentley và Yao @bentley-yao) dò xem đích ở gần hay xa bằng những bước 1, 2, 4, ... rồi mới tìm nhị phân.

#trich-ma("visearch/core/setops.py", "gallop_geq", [Tìm kiếm nhảy: chỉ số nhỏ nhất $j >= "start"$ có $b_j >= x$])

#bo-de("1.4a", ten: [chi phí một lần nhảy])[`gallop_geq(b, start, x)` trả về $j^* = min({j >= "start" : b_j >= x} union {|b|})$ sau nhiều nhất $2 ceil(log_2 (g + 1)) + 1$ phép so sánh với phần tử của $b$, trong đó $g = j^* - "start"$.]

#chung-minh[
  _Pha nhân đôi._ Sau $r >= 1$ vòng thì $"high" = "start" + 2^r - 1$, $"low" = "start" + 2^(r-1)$, và mọi phần tử của $b$ từ start tới trước low đều nhỏ hơn $x$, vì phần tử vừa thử $b["low" - 1]$ nhỏ hơn $x$ và dãy tăng. Vòng thứ $r$ được chạy khi và chỉ khi $j^* > "start" + 2^(r-1) - 1$, tức $g >= 2^(r-1)$. Vậy số vòng là $R = 0$ nếu $g = 0$, và $R = floor(log_2 g) + 1 = ceil(log_2 (g + 1))$ nếu $g >= 1$. Pha này tốn nhiều nhất $R + 1$ phép so sánh, tính cả lần thử làm dừng vòng lặp.

  _Pha chia đôi._ Đầu pha, $"low" <= j^* <= "high"$ và khoảng này dài không quá $2^(R-1) - 1$. Bất biến ghi trong mã giữ $j^*$ luôn nằm trong khoảng. Mỗi vòng thay độ dài $ell$ bằng một số không quá $floor(ell\/2)$, nên từ $2^(R-1) - 1$ xuống 0 cần nhiều nhất $R - 1$ vòng. Khi $"low" = "high"$ thì đó là $j^*$. Tổng cộng không quá $(R + 1) + (R - 1) = 2R$ phép so sánh nếu $R >= 1$, và 1 nếu $R = 0$.
]

#dinh-ly("1.4", ten: [giao nhảy])[Với $n = |A| <= m = |B|$, `intersect_gallop` trả về đúng $A inter B$ sau $O(n log(1 + m\/n))$ phép so sánh.]

#chung-minh[
  _Tính đúng._ Bất biến: trước khi xét $a_i$, `out` là $A[0..i) inter B$ và mọi phần tử của $B[0..j)$ nhỏ hơn $a_i$. Theo Bổ đề 1.4a, `gallop_geq` đưa $j$ tới phần tử đầu tiên không nhỏ hơn $a_i$, nên $a_i in B$ khi và chỉ khi $b_j = a_i$. Nếu $j = |B|$ thì mọi phần tử của $B$ nhỏ hơn $a_i$, do đó nhỏ hơn mọi phần tử còn lại của $A$, nên dừng là đúng.

  _Chi phí._ Gọi $g_i$ là quãng $j$ đi được ở lần nhảy thứ $i$. Con trỏ $j$ chỉ tiến nên $sum g_i <= m$. Hàm $log_2(1 + x)$ lõm và tăng, nên theo bất đẳng thức Jensen, tổng chi phí các lần nhảy không quá
  $ sum_(i=1)^n (2 ceil(log_2(1 + g_i)) + 1) <= 3n + 2 sum_(i=1)^n log_2(1 + g_i) <= 3n + 2n log_2(1 + m/n). $
  Cộng thêm một phép thử bằng cho mỗi $a_i$ được $4n + 2n log_2(1 + m\/n)$. Vì $m >= n$ nên $log_2(1 + m\/n) >= 1$, và tổng này là $O(n log(1 + m\/n))$.
]

Hàm `intersect` chọn giao nhảy khi $16|A| <= |B|$; ngưỡng 16 lấy từ thực nghiệm E1.

=== Cận dưới: không thể làm tốt hơn về bậc

#menh-de("1.5", ten: [cận dưới của phép giao])[Mọi thuật toán tính $A inter B$ chỉ bằng cách so sánh hai phần tử (kết quả $<$, $=$ hoặc $>$) cần ít nhất $log_3 binom(n + m, n) >= n log_3 (1 + m\/n)$ phép so sánh trong trường hợp xấu nhất.]

#chung-minh[
  Một thuật toán như vậy phải đúng trên mọi tập nền sắp thứ tự; ta lấy các phần tử là số hữu tỉ. Nó là một cây quyết định tam phân. Gọi $M = {(i, j) : a_i = b_j}$ là tập các cặp trùng nhau của một dữ liệu vào.

  _Lá quyết định $M$._ Xét dữ liệu vào đi tới một lá. Mỗi cặp $(i, j) in M$ phải được so sánh trực tiếp trên đường đi. Thật vậy, nếu không, ta tăng $a_i$ lên một lượng nhỏ hơn khoảng cách giữa hai giá trị khác nhau bất kỳ. Mọi phép so sánh trên đường đi cho kết quả như cũ, nên thuật toán đi tới cùng lá và trả lời như cũ, trong khi $a_i$ không còn thuộc $B$; câu trả lời đó sai với một trong hai dữ liệu vào. Vậy $M$ đúng bằng tập các phép so sánh cho kết quả "$=$" trên đường đi tới lá.

  _Đếm._ Chọn $k$ chỉ số của $A$, $k$ chỉ số của $B$ rồi ghép theo thứ tự luôn cho một $M$ có thật, nên số lá ít nhất là $sum_k binom(n, k) binom(m, k) = binom(n + m, n)$ (đồng nhất thức Vandermonde). Cây tam phân có $L$ lá thì cao ít nhất $log_3 L$. Cuối cùng, $binom(n + m, n) = product_(i=1)^n (m + i) / i >= ((m + n) / n)^n$ vì $(m + i)\/i$ giảm theo $i$.
]

Giao nhảy đạt cận dưới này sai khác một hằng số nhân, nên tối ưu tiệm cận trong mô hình so sánh. Khi $m = Theta(n)$, cận dưới là $Omega(n)$ và giao trộn cũng tối ưu về bậc.

== T2. Xâu bit và tìm cụm từ

=== Xâu bit

Ánh xạ $chi : 2^({0, ..., N-1}) -> {0, 1}^N$ gửi tập $A$ tới xâu có bit thứ $d$ bằng 1 khi và chỉ khi $d in A$ (giáo trình 1.5.6).

#menh-de("2.1", ten: [tập hợp là xâu bit])[$chi$ là một đẳng cấu đại số Boole: nó là song ánh, và $chi(A inter B) = chi(A) and chi(B)$, $chi(A union B) = chi(A) or chi(B)$, $chi(A without B) = chi(A) and not chi(B)$ với các phép bên phải tính theo từng bit. Trên máy 64 bit, mỗi phép tốn $ceil(N\/64)$ phép tính từ máy, không phụ thuộc $|A|$, $|B|$.]

#chung-minh[Bit thứ $d$ của $chi(A inter B)$ bằng 1 khi và chỉ khi $d in A$ và $d in B$, tức khi bit thứ $d$ của cả hai xâu bằng 1; hai đẳng thức còn lại tương tự. $chi$ là song ánh vì đọc lại được tập từ xâu bit. Mỗi từ máy chứa 64 bit, và mỗi phép $and$, $or$, $and not$ trên hai từ máy là một lệnh.]

Danh sách số 32 bit chiếm $32|A|$ bit còn xâu bit luôn chiếm $N$ bit, nên xâu bit gọn hơn khi mật độ $|A|\/N > 1\/32$. Về thời gian, giao trộn tỷ lệ với $|A| + |B|$ còn xâu bit cố định ở $N\/64$ bước, vì thế ở mật độ đủ cao thì xâu bit thắng; E2 đo xem "đủ cao" là bao nhiêu. ViSearch dùng xâu bit ở ba chỗ mà nó chắc chắn có lợi: tập tài liệu còn sống (dày đặc), phần bù ở gốc kế hoạch, và hợp của từ ba danh sách trở lên (đánh dấu rồi đọc lại, tốn $O(sum |A_i| + N\/64)$ thay vì trộn nhiều lượt).

=== Tìm cụm từ bằng phép giao

Trong mỗi đoạn chỉ mục, các tài liệu được xếp nối tiếp trên một trục số: âm tiết thứ $i$ của tài liệu $d$ có *địa chỉ* $sigma(d) + i$, với $sigma(d) = sum_(d' < d) (|d'| + 1)$. Số 1 cộng thêm để lại một ô trống sau mỗi tài liệu. Gọi $A_r$ là tập địa chỉ của mọi chỗ xuất hiện của các biến thể trong $V(t_r)$, và $A_r - r = {p - r : p in A_r}$.

#menh-de("2.2", ten: [cụm từ là một phép giao])[Cụm từ $t_0 t_1 ... t_m$ khớp tại vị trí $i$ của tài liệu $d$ khi và chỉ khi $sigma(d) + i in inter.big_(r=0)^m (A_r - r)$. Ngược lại, mỗi phần tử của tập giao này là $sigma(d) + i$ của đúng một chỗ khớp.]

#chung-minh[
  ($=>$) Nếu $d[i + r] in V(t_r)$ thì $sigma(d) + i + r in A_r$ với mọi $r$.

  ($arrow.l.double$) Lấy $p$ trong tập giao. Vì $p in A_0$ nên $p = sigma(d) + i$ với $0 <= i < |d|$ và $d[i] in V(t_0)$; cặp $(d, i)$ là duy nhất vì các khoảng $[sigma(d), sigma(d) + |d|)$ rời nhau. Ta chứng minh $p + r < sigma(d) + |d|$ với mọi $r <= m$. Nếu không, lấy $r$ nhỏ nhất vi phạm; khi đó $p + r = sigma(d) + |d|$ đúng là ô trống sau $d$, không phải địa chỉ của âm tiết nào, trái với $p + r in A_r$. Vậy $p + r$ là địa chỉ của $d[i + r]$, và $p + r in A_r$ nghĩa là $d[i + r] in V(t_r)$.
]

Không có ô trống thì âm tiết cuối của tài liệu này và âm tiết đầu của tài liệu kế tiếp sẽ bị coi là đứng liền nhau. Nhờ Mệnh đề 2.2, tìm cụm từ dùng lại nguyên thuật toán giao của T1. Trước khi đọc vị trí, chương trình giao các danh sách tài liệu để chỉ đọc trong những tài liệu có đủ mọi âm tiết, và đọc âm tiết hiếm nhất trước.

== T3. Tối ưu truy vấn

=== Đưa phép NOT ra ngoài

Phép NOT là phép duy nhất đụng tới những tài liệu không chứa từ nào của truy vấn. Hàm `optimize` nhận cây $q$ và trả về một *kế hoạch* $(p, c)$: $p$ là cây chỉ gồm giao, hợp, hiệu; $c in {0, 1}$ cho biết có phải lấy phần bù ở gốc hay không. Ý nghĩa của kế hoạch là #den[$(p, 0)$] $=$ #den[$p$] và #den[$(p, 1)$] $= D without$ #den[$p$].

#trich-ma("visearch/core/optimizer.py", "visit", [Khử phép NOT bằng luật De Morgan], dat: auto) <ma-toi-uu>

#dinh-ly("3.1", ten: [bộ tối ưu giữ nguyên ngữ nghĩa])[Với mọi truy vấn $q$, `optimize(q)` dừng, trả về $(p, c)$ trong đó $p$ không chứa NOT, và với mọi kho $D$ ta có #den[$q$] $=$ #den[$(p, c)$].]

#chung-minh[
  Quy nạp theo cấu trúc của $q$; hàm `visit` (@ma-toi-uu) chỉ gọi đệ quy trên cây con nên dừng.

  _Lá._ $(q, 0)$ hiển nhiên đúng.

  _$q = "NOT" q_1$._ Gọi $(p_1, c_1)$ là kế hoạch của $q_1$. Nếu $c_1 = 0$ thì #den[$q$] $= D without$ #den[$p_1$], tức kế hoạch $(p_1, 1)$. Nếu $c_1 = 1$ thì #den[$q$] $= D without (D without$ #den[$p_1$]$) =$ #den[$p_1$] vì #den[$p_1$] $subset.eq D$, tức $(p_1, 0)$. Cả hai là $(p_1, 1 - c_1)$.

  _$q$ là AND của các $q_i$._ Chia các kế hoạch con thành nhóm dương ($c_i = 0$) và nhóm âm ($c_i = 1$). Đặt $X = inter.big_"dương" den(p_i)$ và $Y = union.big_"âm" den(p_i)$. Theo luật De Morgan,
  $ den(q) = inter.big_"dương" den(p_i) inter inter.big_"âm" (D without den(p_i)) = X inter (D without Y) = X without Y. $
  Không có nhóm dương thì kết quả là $D without Y$, tức kế hoạch gồm hợp của nhóm âm với $c = 1$. Không có nhóm âm thì là $X$. Còn lại là hiệu $X without Y$, không cần phần bù.

  _$q$ là OR của các $q_i$._ Đặt $U = union.big_"dương" den(p_i)$ và $W = inter.big_"âm" den(p_i)$. Khi đó
  $ den(q) = U union union.big_"âm" (D without den(p_i)) = U union (D without W) = D without (W without U), $
  vì một phần tử của $D$ nằm ngoài $W without U$ khi và chỉ khi nó không thuộc $W$ hoặc thuộc $U$. Hai trường hợp thiếu một nhóm là $(U, 0)$ và $(W, 1)$.

  _Khử lồng, khử trùng và đổi thứ tự_ chỉ dùng tính kết hợp, lũy đẳng và giao hoán của $inter$ và $union$, nên không đổi giá trị của $p$.
]

Phần đại số của định lý (với AND, OR hai ngôi) và tính bất biến của phép giao khi đổi thứ tự đã được chứng minh lại trong Lean.

#menh-de("3.2", ten: [nhiều nhất một phần bù])[Khi tính một kế hoạch, phép lấy phần bù được thực hiện nhiều nhất một lần, ở gốc. Mọi tập trung gian khác đều nằm trong hợp các danh sách của những từ có trong truy vấn.]

#chung-minh[Theo Định lý 3.1, $p$ không chứa NOT, nên phần bù chỉ xuất hiện ở gốc khi $c = 1$. Gọi $R$ là hợp các danh sách của mọi lá. Mỗi lá là tập con của $R$, và giao, hợp, hiệu của các tập con của $R$ vẫn là tập con của $R$.]

Ví dụ, `NOT a AND NOT b` nếu tính thẳng theo cây cần hai phần bù và một phép giao của hai tập gần bằng $D$. Kế hoạch là $D without (I(a) union I(b))$: một phép hợp của hai danh sách ngắn và một phần bù.

=== Giao theo thứ tự nào

Khi giao nhiều danh sách, chương trình xếp chúng theo cỡ tăng dần; với cụm từ và cây con chưa tính, cỡ được thay bằng cận trên suy ra từ $"df"$.

#menh-de("3.3", ten: [thứ tự tăng dần tốt nhất trong trường hợp xấu nhất])[Cho $m >= 2$ danh sách có độ dài $s_1 <= s_2 <= ... <= s_m$. Với thứ tự giao $pi$, gọi $C(pi)$ là tổng độ dài hai danh sách vào của cả $m - 1$ phép giao trộn, lấy lớn nhất trên mọi bộ tập có đúng các độ dài ấy. Khi đó thứ tự tăng dần có $C$ nhỏ nhất.]

#chung-minh[
  Sau khi giao $i - 1$ danh sách đầu, kết quả có nhiều nhất $min_(j < i) s_(pi_j)$ phần tử, và khi các tập lồng nhau thì mọi cận này cùng đạt được. Do đó
  $ C(pi) = sum_(i=2)^m (min_(j<i) s_(pi_j) + s_(pi_i)). $
  Đặt $s = sum s_i$. Tổng các số hạng thứ hai là $s - s_(pi_1)$. Trong các số hạng thứ nhất, số hạng $i = 2$ bằng $s_(pi_1)$, còn $m - 2$ số hạng sau đều không nhỏ hơn $s_1$. Vậy $C(pi) >= s + (m - 2) s_1$. Thứ tự tăng dần có mọi $min$ bằng $s_1$ nên $C = (m - 1) s_1 + s - s_1 = s + (m - 2) s_1$, đúng bằng cận dưới.
]

=== Vì sao không tối ưu đến cùng

#menh-de("3.4", ten: [giới hạn của việc tối ưu])[Bài toán "truy vấn $q$ có rỗng trên mọi kho hay không" là co-NP-đầy đủ. Do đó, nếu $"P" != "NP"$, không có thuật toán thời gian đa thức nào luôn tìm được kế hoạch rẻ nhất.]

#chung-minh[
  Coi mỗi từ của $q$ là một biến mệnh đề. Nếu công thức $q$ không thỏa được thì không tài liệu nào, với tư cách một phép gán chân trị, làm $q$ đúng, nên #den[$q$] rỗng trên mọi kho. Nếu $q$ thỏa được bởi phép gán $phi$, lấy kho chỉ gồm một tài liệu chứa đúng các từ được $phi$ gán đúng; khi đó #den[$q$] khác rỗng. Vậy bài toán đang xét chính là bài toán "công thức không thỏa được", co-NP-đầy đủ theo định lý Cook–Levin. Kế hoạch rẻ nhất của một truy vấn luôn rỗng là kế hoạch rỗng, không phải đọc danh sách nào, và truy vấn thỏa được thì không thể có kế hoạch rỗng. Vậy thuật toán luôn tìm được kế hoạch rẻ nhất sẽ giải được bài toán co-NP-đầy đủ này.
]

Vì vậy `optimize` chỉ dùng các phép biến đổi cục bộ luôn có lợi. Mỗi nút được viết lại một lần, và việc tính cỡ để sắp xếp tốn thêm $O(|q| dot h)$ với $h$ là chiều cao cây (bộ phân tích cú pháp chặn ở 40 tầng).

== T4. Nén danh sách

=== Mã Elias–Fano

Cho dãy $0 <= x_0 < x_1 < ... < x_(n-1) < u$, $n >= 1$ (nên $u >= n$). Đặt $l = floor(log_2 (u\/n))$ và cắt mỗi số thành hai phần:

- *phần thấp*: $l$ bit cuối của từng số, xếp liền nhau, tổng cộng $n l$ bit;
- *phần cao*: $h_i = floor(x_i \/ 2^l)$, ghi vào một xâu bit $H$ bằng cách đặt bit thứ $p_i = h_i + i$ bằng 1 (@hinh-ef).

#figure(
  kind: image, placement: auto,
  caption: [Mã Elias–Fano của dãy tám số trong $[0, 44)$: $l = floor(log_2 (44\/8)) = 2$. Phần thấp tốn 16 bit, phần cao 18 bit, tổng cộng 34 bit so với 256 bit của tám số 32 bit.],
  {
    let day = (3, 4, 7, 13, 14, 15, 21, 43)
    let bit(x, so) = range(so).rev().map(i => str(calc.rem(calc.quo(x, calc.pow(2, i)), 2))).join("")
    set text(size: 9.4pt)
    table(
      columns: (auto,) + (auto,) * 8, align: (left,) + (center,) * 8, inset: (x: 7pt, y: 3pt),
      [$x_i$], ..day.map(x => [#x]),
      [phần cao $h_i$], ..day.map(x => [#calc.quo(x, 4)]),
      [phần thấp], ..day.map(x => raw(bit(calc.rem(x, 4), 2))),
      [$p_i = h_i + i$], ..day.enumerate().map(((i, x)) => [#(calc.quo(x, 4) + i)]),
    )
    v(2pt)
    let mot = day.enumerate().map(((i, x)) => calc.quo(x, 4) + i)
    grid(
      columns: (auto,) + (17pt,) * 18, align: center + horizon, row-gutter: 2pt,
      [$H$ #h(5pt)],
      ..range(18).map(i => box(
        width: 16pt, height: 15pt, stroke: 0.5pt + luma(120), fill: if i in mot { luma(215) } else { white },
        align(center + horizon, if i in mot [1] else [0]),
      )),
      [], ..range(18).map(i => text(7.5pt, luma(90))[#i]),
    )
  },
) <hinh-ef>

#dinh-ly("4.1", ten: [kích thước Elias–Fano])[Biểu diễn trên dùng đúng $n l + n + floor((u - 1) \/ 2^l)$ bit, và số này không vượt quá $2n + n ceil(log_2 (u\/n)) - 1$.]

#chung-minh[
  Vì $h_i <= h_(i+1)$ nên $p_(i+1) - p_i >= 1$: các bit 1 nằm ở những chỗ khác nhau. Bit 1 cuối cùng ở vị trí $p_(n-1) <= floor((u-1)\/2^l) + n - 1$, nên $H$ dài $n + floor((u - 1)\/2^l)$ bit là đủ. Cộng $n l$ bit phần thấp được công thức. Đặt $lambda = log_2(u\/n) >= 0$.

  - Nếu $lambda$ nguyên thì $l = lambda$, $u = n 2^l$ và $floor((u - 1)\/2^l) = n - 1$. Tổng bằng $n l + 2n - 1$, tức $2n + n ceil(lambda) - 1$.
  - Nếu $lambda$ không nguyên thì $ceil(lambda) = l + 1$ và $u\/2^l < 2n$, nên $floor((u - 1)\/2^l) <= 2n - 1$. Tổng không quá $n l + 3n - 1 = 2n + n(l + 1) - 1$, và số này bằng $2n + n ceil(lambda) - 1$.
]

#menh-de("4.2", ten: [đọc và tìm trên dữ liệu nén])[Với một thư mục phụ dùng 32 bit cho mỗi 512 bit của $H$, đọc được phần tử thứ $i$ và tìm được phần tử nhỏ nhất không nhỏ hơn $x$ trong thời gian $O(log n)$ trường hợp xấu nhất, không phải giải nén danh sách.]

#chung-minh[
  Trước vị trí $p_i$ của $H$ có đúng $i$ bit 1, do đó có $p_i - i = h_i$ bit 0. Hệ quả:

  (a) $x_i$ bằng $(p_i - i) 2^l$ cộng phần thấp thứ $i$, nên đọc $x_i$ quy về tìm vị trí bit 1 thứ $i + 1$.

  (b) $h_i < h$ khi và chỉ khi $p_i$ đứng trước bit 0 thứ $h$. Vậy nếu $q$ là vị trí ngay sau bit 0 thứ $h$ thì $q - h$ là số phần tử có phần cao nhỏ hơn $h$.

  Để tìm phần tử nhỏ nhất không nhỏ hơn $x < u$, đặt $h = floor(x \/ 2^l)$. Theo (b), hai lần tìm bit 0 (thứ $h$ và thứ $h + 1$) cho hai đầu của nhóm phần tử có phần cao đúng bằng $h$; không có bit 0 thứ $h + 1$ thì nhóm kéo tới hết dãy. Phần tử trước nhóm có phần cao nhỏ hơn $h$ nên nhỏ hơn $x$; phần tử sau nhóm lớn hơn $x$. Trong nhóm, thứ tự của các số là thứ tự của phần thấp, nên tìm nhị phân ra phần tử đầu tiên có phần thấp không nhỏ hơn $x mod 2^l$; nếu cả nhóm đều nhỏ hơn $x$ thì đáp án là phần tử ngay sau nhóm.

  _Thời gian._ Theo Định lý 4.1, $H$ dài dưới $3n$ bit. Thư mục ghi số bit 1 trước mỗi mốc 512 bit; tìm nhị phân trên thư mục tốn $O(log n)$ và chỉ còn phải đếm trong 8 từ máy bằng phép đếm bit. Tìm nhị phân trong nhóm tốn $O(log n)$.
]

Bên trong chỉ mục, các danh sách chỉ được duyệt tiến nên không cần thư mục: `ef_next_geq` giữ một con trỏ và nhảy qua phần cao bằng cách đếm bit theo từng từ máy. Cả một lượt gồm $m$ lần gọi với $x$ tăng dần tốn $O(m + n)$ trong trường hợp xấu nhất, vì mỗi bit của $H$ chỉ đi qua một lần.

=== VByte làm đối chứng

VByte thay dãy bằng các khoảng cách $g_i = x_i - x_(i-1) - 1 >= 0$ (với $x_(-1) = -1$) rồi ghi mỗi $g_i$ theo cơ số 128, chữ số thấp trước. Bit cao nhất của mỗi byte cho biết còn byte tiếp theo hay không.

#menh-de("4.3")[Mã VByte giải mã được duy nhất và dùng $sum_i max(1, ceil(log_128 (g_i + 1)))$ byte. Với một mốc nhảy cho mỗi 128 phần tử, tìm phần tử nhỏ nhất không nhỏ hơn $x$ tốn $O(log n + 128)$ bước.]

#chung-minh[
  Chỉ byte cuối của mỗi số có bit cao bằng 0, nên ranh giới giữa các số được xác định. Số $g$ có $max(1, ceil(log_128 (g + 1)))$ chữ số trong cơ số 128. Mốc nhảy của một khối ghi phần tử đứng ngay trước khối và chỗ bắt đầu của khối. Lấy khối cuối cùng có mốc nhỏ hơn $x$, bằng tìm kiếm nhị phân: mọi phần tử trước khối này nhỏ hơn $x$, còn mốc của khối kế tiếp, tức phần tử cuối của khối này, không nhỏ hơn $x$. Vậy đáp án nằm trong khối, hoặc không tồn tại nếu đây là khối cuối; chỉ phải giải nén nhiều nhất 128 phần tử.
]

VByte luôn tốn ít nhất 8 bit mỗi phần tử, còn Elias–Fano tốn khoảng $2 + log_2(u\/n)$ bit. Vì vậy Elias–Fano gọn hơn với danh sách dày ($u\/n < 64$), nơi tập trung phần lớn các phần tử của chỉ mục.

=== Cận dưới của lý thuyết thông tin

#menh-de("4.4")[Với $n$, $u$ cho trước, mọi mã tiền tố cho các tập con $n$ phần tử của $[0, u)$ đều dùng ít nhất $log_2 binom(u, n) >= n log_2 (u\/n)$ bit cho một tập nào đó. Elias–Fano không vượt quá cận này 3 bit mỗi phần tử.]

#chung-minh[
  Nếu mọi từ mã dài không quá $b$ bit thì theo bất đẳng thức Kraft $binom(u, n) 2^(-b) <= 1$, tức $b >= log_2 binom(u, n)$. Tiếp theo, $binom(u, n) = product_(i=0)^(n-1) (u - i)/(n - i) >= (u\/n)^n$ vì $(u - i)\/(n - i) >= u\/n$. Theo Định lý 4.1, phần vượt trội không quá $2n + n(ceil(log_2 (u\/n)) - log_2(u\/n)) < 3n$.
]

=== Cả chỉ mục là các dãy tăng ngặt

Theo Vigna @vigna, tần suất và vị trí cũng được đưa về dãy tăng ngặt để dùng chung một mã. Với một từ có mặt trong $d_0 < d_1 < ...$, đoạn chỉ mục lưu ba dãy Elias–Fano nối tiếp nhau: (1) số hiệu tài liệu; (2) $S_i - 1$ với $S_i = "tf"(t, d_0) + ... + "tf"(t, d_i)$; (3) các vị trí, trong đó vị trí ở tài liệu sau được cộng thêm tổng (vị trí cuối $+ 1$) của các tài liệu trước. Từ dãy (2), $"tf"(t, d_i) = S_i - S_(i-1)$, và các vị trí của $t$ trong $d_i$ là đoạn $[S_(i-1), S_i)$ của dãy (3). Kích thước của cả ba dãy tính được từ ba số (số tài liệu, số lần xuất hiện, tổng vị trí) nên không cần lưu con trỏ tới từng danh sách.

== T5. Tìm $k$ kết quả tốt nhất

=== Ý tưởng

Trên 1000 truy vấn thử, một truy vấn trung bình khớp #so(dung.ranked.bm25.mean_documents_matching, le: 0) trong 100 000 tài liệu, nhưng người dùng chỉ xem 10. WAND (Broder và cộng sự @broder) dùng cận trên của phần điểm mà mỗi từ có thể đóng góp để bỏ qua những tài liệu chắc chắn không lọt vào 10 vị trí đầu. ViSearch thêm ý tưởng cận theo khối của Ding và Suel @ding-suel: mỗi đoạn chỉ mục được chia thành các *cửa sổ* gồm $2^s$ số hiệu liền nhau ($s = 4$), và mỗi từ có một cận riêng cho từng cửa sổ (@hinh-wand).

Gọi $b(t, W)$ là một số thỏa $w(t, d) <= b(t, W)$ với mọi $d in W$ chứa $t$; gọi $b(W)$ là tổng các $b(t, W)$ trên những đơn vị $t$ có mặt trong $W$. Gọi $H$ là tập $k$ kết quả tốt nhất tìm được tới lúc này. *Ngưỡng* $theta$ là điểm của phần tử kém nhất của $H$ nếu $|H| = k$, là $-infinity$ nếu $|H| < k$.

#figure(
  placement: auto,
  caption: [Một bước của WAND trong cửa sổ $[32, 48)$ với ngưỡng $theta = 6$. Các đơn vị được xếp theo tài liệu mà con trỏ đang chỉ. Tổng dồn của các cận vượt ngưỡng lần đầu ở "phong", nên trục là tài liệu 40. Tài liệu từ 33 tới 39 chứa nhiều nhất "kẻ" và "bàng", điểm không quá 4,0, nên hai con trỏ đầu nhảy thẳng tới 40.],
  bang(
    columns: 5, align: (left, center, center, center, left),
    dau: ([Đơn vị $r$], [Tài liệu $c_r$], [Cận $b(r, W)$], [Tổng dồn], []),
    [kẻ], [33], [2,1], [2,1], [nhảy tới tài liệu đầu tiên $>= 40$],
    [bàng], [36], [1,9], [4,0], [nhảy tới tài liệu đầu tiên $>= 40$],
    [*phong*], [*40*], [*2,4*], [*6,4*], [*trục, vì $"6,4" >= 6$*],
    [nha], [41], [0,9], [], [chưa cần xét],
  ),
) <hinh-wand>

=== Cận vẫn đúng khi kho thay đổi

Tính sẵn $b(t, W)$ thì tìm nhanh, nhưng với BM25 cận phụ thuộc độ dài trung bình $A$ của cả kho, mà số này đổi mỗi khi thêm hoặc xóa tài liệu. Tính lại mọi cận sau mỗi lần cập nhật thì mất hết ý nghĩa của cập nhật tăng dần. Cách giải quyết: lưu *đỉnh* của độ bão hòa $f_A (d) = "tf"\/("tf" + K_d (A))$ tính theo độ dài trung bình $A_0$ của riêng đoạn chỉ mục (không bao giờ đổi), rồi hiệu chỉnh khi truy vấn.

#bo-de("5.1")[Nếu $A <= A_0$ thì $f_A (d) <= f_(A_0) (d)$. Nếu $A > A_0$ thì $f_A (d) <= min(1, space A/A_0 dot f_(A_0) (d))$.]

#chung-minh[
  Viết $K_d (A) = c_0 + c_1 abs(d) \/ A$ với $c_0 = k_1 (1 - b)$, $c_1 = k_1 b$. $K_d (A)$ giảm theo $A$ nên $f_A (d)$ tăng theo $A$, được trường hợp đầu. Với $A > A_0$, đặt $rho = A \/ A_0 > 1$. Ta có $K_d (A) = c_0 + c_1 abs(d) \/ (rho A_0) >= K_d (A_0) \/ rho$, nên
  $ f_A (d) <= "tf" / ("tf" + K_d (A_0)\/rho) = (rho "tf") / (rho "tf" + K_d (A_0)) <= rho dot "tf" / ("tf" + K_d (A_0)) = rho f_(A_0) (d). $
  Hiển nhiên $f_A (d) < 1$.
]

Gọi đỉnh của $t$ trong $W$ là $m(t, W) = max_(d in W) f_(A_0) (d)$. Khi đó
$ b(t, W) = "idf"(t) dot (k_1 + 1) dot min(1, space max(1, A\/A_0) dot m(t, W)) $
là cận đúng ở mọi thời điểm. Với TF-IDF, đỉnh là tần suất lớn nhất, không phụ thuộc độ dài.

=== Thuật toán và chứng minh

@ma-wand là vòng lặp chính. Mảng `wanted` chứa các cửa sổ cần xét theo thứ tự tăng, `limits[r, w]` là $b(r, W)$ (âm nếu đơn vị $r$ vắng mặt), `totals[w]` là $b(W)$. Mỗi đơn vị $r$ có một con trỏ trên danh sách nén; `cur[r, DOC]` là tài liệu mà con trỏ đang chỉ, ký hiệu $c_r$.

#trich-ma(
  "visearch/core/ranking.py", "_wand", [WAND trên từng cửa sổ], dat: auto, tu: "for w in wanted", den: "size = _offer",
  luoc: (
    ("# Xếp các đơn vị", "order[b + 1] = r", "Xếp chèn trực tiếp: order[0..m) theo cur[r, DOC] tăng dần."),
    ("# Tài liệu nhỏ hơn d", "# Tài liệu nhỏ hơn d", "Tài liệu nhỏ hơn d không thể đạt ngưỡng: cho các con trỏ nhảy tới d."),
  ),
) <ma-wand>

#dinh-ly("5.2", ten: [WAND cho đúng kết quả của vét cạn])[Gọi $M$ là tập tài liệu của $D$ chứa ít nhất một đơn vị của $Q$. Với mọi $k >= 1$, mọi thứ tự xét cửa sổ và mọi cách chia đoạn, `top_k` trả về đúng $"top"_k (M)$ theo thứ tự $prec$ của @xep-hang.]

#chung-minh[
  Gọi $X subset.eq M$ là tập tài liệu đã _xét xong_: đã được chấm, hoặc đã bị bỏ qua. Ta chứng minh bất biến $H = "top"_k (X)$; khi thuật toán dừng thì $X = M$.

  *Nhận xét 1.* Nếu $|H| = k$, $H = "top"_k (X)$ và $S(d) < theta$ thì $"top"_k (X union {d}) = H$, vì cả $k$ phần tử của $H$ đều đứng trước $d$. Điều kiện phải là "$<$", không phải "$<=$": tài liệu có điểm bằng $theta$ nhưng số hiệu nhỏ hơn vẫn có thể chen vào.

  *Nhận xét 2.* Hàm `_offer` thay $H$ bằng $"top"_k (H union {d})$, và $"top"_k ("top"_k (X) union {d}) = "top"_k (X union {d})$. Vì $X$ chỉ lớn lên nên $theta$ không bao giờ giảm.

  *Bỏ cả cửa sổ.* Chương trình bỏ $W$ khi $|H| = k$ và $b(W) < theta$. Mỗi $d in W inter M$ có $S(d) = sum_(t in d) w(t, d) <= sum_(t in d) b(t, W) <= b(W) < theta$. Theo nhận xét 1, thêm cả $W inter M$ vào $X$ không đổi $H$.

  *Bên trong cửa sổ.* Ta giữ thêm bất biến: mọi $d in W inter M$ chưa xét xong đều thỏa $c_r <= d$ với mọi đơn vị $r$ có trong $d$; nói cách khác, chưa con trỏ nào đi quá tài liệu chưa xét. Lúc vào cửa sổ, mọi con trỏ được đưa tới tài liệu đầu tiên không nhỏ hơn đầu cửa sổ, nên bất biến đúng. Xếp các đơn vị sao cho $c_1 <= c_2 <= ... <= c_m$. *Trục* là vị trí nhỏ nhất $p$ có $c_p$ còn trong cửa sổ và $b(1, W) + ... + b(p, W) >= theta$.

  - _Không có trục._ Lấy $d in W inter M$ chưa xét xong. Các đơn vị có trong $d$ đều có con trỏ $<= d$, nên chúng thuộc nhóm đơn vị có con trỏ còn trong cửa sổ, mà tổng cận của cả nhóm nhỏ hơn $theta$. Vậy $S(d) < theta$, và $|H| = k$ vì $theta > -infinity$. Bỏ qua mọi tài liệu còn lại của cửa sổ là đúng.
  - _Có trục, $d^* = c_p$._ Lấy $d < d^*$ chưa xét xong. Các đơn vị có trong $d$ có con trỏ $<= d < d^*$ nên đứng trước trục, và tổng cận của mọi đơn vị đứng trước trục nhỏ hơn $theta$. Vậy bỏ qua mọi $d < d^*$ là đúng.
    - Nếu $c_1 < d^*$, chương trình đưa các con trỏ đứng trước $d^*$ tới tài liệu đầu tiên không nhỏ hơn $d^*$. Chúng chỉ vượt qua những tài liệu vừa được bỏ.
    - Nếu $c_1 = d^*$ thì mọi con trỏ $>= d^*$; đơn vị nào có trong $d^*$ thì con trỏ của nó cũng $<= d^*$, nên đúng bằng $d^*$. Vậy `_score` cộng đủ mọi phần điểm của $d^*$. Tài liệu còn sống được đưa vào `_offer`, và các con trỏ ở $d^*$ bước qua $d^*$. Theo nhận xét 2, bất biến được giữ.

  Mỗi vòng hoặc kết thúc cửa sổ, hoặc đưa ít nhất một con trỏ tiến lên, nên thuật toán dừng.

  *Hai lượt.* Lượt đầu xét $max(32, k)$ cửa sổ có $b(W)$ lớn nhất để $theta$ lên cao sớm. Lượt sau, với các con trỏ đặt lại về đầu, xét mọi cửa sổ chưa xét còn $b(W) >= theta$; các cửa sổ khác bị bỏ theo phần "bỏ cả cửa sổ". Mỗi tài liệu thuộc đúng một cửa sổ của một đoạn, nên cuối cùng $X = M$. Lập luận không dùng gì về thứ tự của các cửa sổ hay các đoạn.

  *Số thực dấu phẩy động.* Điểm của $d$ do cùng một hàm `_score` tính, cộng theo cùng thứ tự, dù chạy WAND hay vét cạn, nên hai bên bằng nhau tới từng bit. Truy vấn có nhiều nhất 32 đơn vị, và tổng của chừng ấy số không âm có sai số tương đối dưới $10^(-14)$, còn mỗi cận được nới thêm $10^(-9)$ lần, nên bất đẳng thức $S(d) <= sum b(t, W)$ vẫn đúng giữa các số đã làm tròn.
]

#menh-de("5.3", ten: [những tài liệu bắt buộc phải chấm])[Trong một cửa sổ được xét, tài liệu $d$ được chấm khi và chỉ khi $sum_(t in d) b(t, W) >= theta$ tại thời điểm thuật toán đi tới $d$.]

#chung-minh[
  Nếu $d$ được chấm thì $c_1 = ... = c_p = d$ và $b(1, W) + ... + b(p, W) >= theta$, mà các đơn vị $1, ..., p$ đều có trong $d$. Ngược lại, theo chứng minh trên, $d$ chỉ bị bỏ qua khi tổng cận của các đơn vị có trong nó nhỏ hơn $theta$.
]

Mệnh đề 5.3 cho biết muốn chấm ít hơn thì chỉ có hai đường: cận chặt hơn (cửa sổ nhỏ hơn) hoặc ngưỡng lên cao sớm hơn (xét cửa sổ hứa hẹn trước). ViSearch làm cả hai; E7 đo từng bước. Trong trường hợp xấu nhất, khi mọi tài liệu có cùng điểm, WAND phải chấm tất cả như vét cạn. Mỗi lần một con trỏ tiến, xếp chèn đưa nó qua nhiều nhất $m$ đơn vị khác, và tổng số lần tiến không quá $sum_t "df"(t)$, nên phần duyệt tốn $O(m sum_t "df"(t))$; mỗi tài liệu được chấm tốn thêm $O(log k)$ cho đống nhị phân.

=== Điểm thưởng tên bài

#menh-de("5.4")[Gọi $C$ là tập tài liệu có tên thỏa truy vấn. Khi đó $"top"_k (M)$ theo $F$ nằm trong $"top"_k (M)$ theo $S$ hợp với $C$.]

#chung-minh[
  Đặt $H = "top"_k (M)$ theo $S$ và lấy $d in M$ ngoài $H union C$. Vì $d in.not H$ nên $|H| = k$, và mỗi $d' in H$ đứng trước $d$ theo $S$. Vì $d in.not C$ nên $F(d) = S(d) <= S(d') <= F(d')$. Nếu $F(d') = F(d)$ thì cả hai dấu bằng xảy ra, khi đó $S(d') = S(d)$ và $d' < d$. Vậy cả $k$ phần tử của $H$ đứng trước $d$ theo $F$, và $d$ không thuộc top-$k$.
]

Chỉ cần chạy WAND một lần rồi chấm lại điểm $F$ trên tập nhỏ $H union C$.

== T6. Tìm chịu lỗi chính tả

=== Khoảng cách có trọng số

Gõ sai dấu thanh ("trưởng" thay cho "trường") là lỗi thường gặp trong tiếng Việt và nhẹ hơn gõ sai chữ. Gọi $Gamma$ là tập chữ cái đã kèm dấu thanh, $epsilon$ là ký hiệu rỗng. Chi phí tính theo nửa đơn vị để luôn là số nguyên:
$ c(x, y) = cases(
  0 & "nếu" x = y,
  1 quad & "nếu" x != y "và chỉ khác nhau ở dấu thanh (kể cả có và không có dấu)",
  2 & "nếu không, kể cả khi một bên là" epsilon.
) $
Một *phép gióng* của hai xâu $x$, $y$ là dãy cột $(a_i, b_i)$, mỗi cột khác $(epsilon, epsilon)$, sao cho nối các $a_i$ được $x$ và nối các $b_i$ được $y$. Khoảng cách $"ed"(x, y)$ là một nửa tổng chi phí nhỏ nhất của các phép gióng.

#dinh-ly("6.1")[$"ed"$ là một metric trên $Gamma^*$.]

#chung-minh[
  _Trước hết, $c$ là một metric trên $Gamma union {epsilon}$._ Không âm, đối xứng, và $c(x, y) = 0$ khi và chỉ khi $x = y$ đều hiển nhiên. Giả sử $c(x, z) > c(x, y) + c(y, z)$. Vì $c <= 2$ nên vế phải không quá 1, tức một trong hai số hạng bằng 0; khi đó $y = x$ hoặc $y = z$ và hai vế bằng nhau, mâu thuẫn.

  _Đồng nhất và đối xứng._ Tổng các số không âm bằng 0 thì mọi cột có $a_i = b_i$, nên $"ed"(x, y) = 0$ khi và chỉ khi $x = y$. Đổi chỗ hai hàng của phép gióng cho tính đối xứng.

  _Bất đẳng thức tam giác._ Lấy phép gióng tối ưu $alpha$ của $(x, y)$ và $beta$ của $(y, z)$. Hàng dưới của $alpha$ và hàng trên của $beta$, sau khi bỏ $epsilon$, cùng là $y$. Trộn hai phép gióng từ trái sang phải: cột $(a, epsilon)$ của $alpha$ cho bộ ba $(a, epsilon, epsilon)$; cột $(epsilon, e)$ của $beta$ cho $(epsilon, epsilon, e)$; hai cột $(a, y_k)$ và $(y_k, e)$ cùng ứng với chữ thứ $k$ của $y$ cho $(a, y_k, e)$. Bỏ thành phần giữa và bỏ các cột $(epsilon, epsilon)$ thì được một phép gióng của $(x, z)$. Theo bất đẳng thức tam giác của $c$ trên từng bộ ba, chi phí của nó không quá chi phí của $alpha$ cộng chi phí của $beta$.
]

Hàm `_distance` tính $"ed"$ bằng quy hoạch động của Wagner và Fischer @wagner-fischer: cột cuối của phép gióng tối ưu chỉ có ba dạng (thay, xóa, chèn), nên
$ E[i, j] = min(E[i-1, j-1] + c(x_i, y_j), space E[i-1, j] + 2, space E[i, j-1] + 2). $
Thời gian là $O(abs(x) abs(y))$; chỉ nhớ một hàng nên bộ nhớ là $O(abs(y))$. Dưới giả thuyết thời gian mũ mạnh (SETH), không có thuật toán nào chạy trong $O((abs(x) abs(y))^(1 - eta))$ với $eta > 0$ @backurs-indyk, nên việc giảm số lần tính khoảng cách mới là hướng đáng làm.

=== Cây BK

Cây Burkhard–Keller @burkhard-keller lưu từ điển sao cho mọi từ trong cây con theo cạnh nhãn $k$ của nút $v$ đều cách $v$ đúng $k$. Để tìm các từ cách $q$ không quá $delta$, tại nút $v$ tính $n = "ed"(q, v)$ rồi chỉ đi vào những con có nhãn $k$ thỏa $|n - k| <= delta$ (@hinh-bk).

#figure(
  placement: auto,
  caption: [Tìm "tưởng" với $delta = 1\/2$ trên cây BK. Khoảng cách tới gốc là $"1,5"$ (thừa "r" và sai dấu), nên chỉ đi vào các cạnh có nhãn từ 1 tới 2. Hai từ ở nhánh $1\/2$ bị bỏ mà không phải tính khoảng cách.],
  khung(
    380, 112,
    doan-thang(190, 14, 70, 58, net: (paint: luma(150), thickness: 0.6pt, dash: "dashed")),
    doan-thang(190, 14, 200, 58), doan-thang(190, 14, 315, 58),
    doan-thang(70, 58, 70, 100, net: (paint: luma(150), thickness: 0.6pt, dash: "dashed")),
    nhan(190, 12, [trường], vien: 0.6pt), nhan(70, 58, [trương], vien: 0.6pt + luma(150)),
    nhan(200, 58, [*tường*], vien: 0.6pt), nhan(315, 58, [*tượng*], vien: 0.6pt),
    nhan(70, 100, [trưởng], vien: 0.6pt + luma(150)),
    nhan(128, 36, [$1\/2$]), nhan(195, 37, [$1$]), nhan(254, 36, [$"1,5"$]), nhan(70, 79, [$1\/2$]),
  ),
) <hinh-bk>

#dinh-ly("6.2", ten: [cắt tỉa không bỏ sót])[Phép tìm trên trả về đúng ${w in T : "ed"(q, w) <= delta}$.]

#chung-minh[
  Từ nào được trả về cũng đã được tính khoảng cách nên không có kết quả thừa. Ngược lại, lấy $w in T$ với $"ed"(q, w) <= delta$ và xét đường đi từ gốc tới $w$. Tại một nút $v != w$ trên đường đi, $w$ nằm trong cây con theo cạnh nhãn $k = "ed"(v, w)$. Theo bất đẳng thức tam giác và tính đối xứng,
  $ |n - k| = |"ed"(q, v) - "ed"(v, w)| <= "ed"(q, w) <= delta, $
  nên phép tìm đi vào đúng cạnh đó. Theo quy nạp, phép tìm tới được $w$.
]

#vi-du("6.3", ten: [không phải metric thì cây BK sai])[Một phương án tự nhiên là cho "thêm hoặc bỏ dấu" giá 0,5 nhưng "đổi dấu này thành dấu khác" giá 1,5. Khi đó từ "á" tới "à" tốn 1,5, trong khi đi vòng qua "a" chỉ tốn 1: bất đẳng thức tam giác hỏng. Xét cây có gốc "á" và con "à" (nhãn 1,5). Hỏi "a" với bán kính 0,5 thì khoảng cách tới gốc là 0,5 nên chỉ xét các nhãn từ 0 tới 1, và bỏ sót "à" dù "à" cách "a" đúng 0,5. Vì vậy mọi thay đổi về dấu thanh trong ViSearch đều có cùng giá.]

Trong trường hợp xấu nhất phép tìm xét cả cây, tốn $O(|T| dot L^2)$ với $L$ là độ dài từ. Hiệu quả của phép cắt tỉa là một nhận định thực nghiệm, đo ở E4.

== Cập nhật tăng dần <cap-nhat>

Chỉ mục là một dãy *đoạn* bất biến phủ các khoảng số hiệu rời nhau, kèm xâu bit các tài liệu còn sống. Thêm tài liệu thì tạo một đoạn mới ở cuối; rồi chừng nào đoạn áp chót không lớn hơn hai lần đoạn chót (tính theo số âm tiết) thì gộp hai đoạn đó. Xóa tài liệu thì tắt bit của nó và ghi lại số tài liệu đã xóa của từng từ.

#menh-de("7.1", ten: [gộp logarit])[Sau mỗi lần thêm, chỉ mục có $n >= 1$ âm tiết gồm không quá $2 + log_2 n$ đoạn. Nếu chỉ thêm, tổng chi phí gộp là $O(log n)$ cho mỗi âm tiết, tính trung bình.]

#chung-minh[
  _Số đoạn._ Vòng gộp chỉ dừng khi đoạn áp chót lớn hơn hai lần đoạn chót; các cặp phía trước đã thỏa điều kiện này từ trước. Gọi $e$ là số đoạn. Đoạn áp chót có ít nhất 1 âm tiết, và mỗi bước ngược lên đầu cỡ đoạn tăng hơn gấp đôi, nên đoạn đầu có ít nhất $2^(e-2)$ âm tiết. Vậy $2^(e-2) <= n$.

  _Chi phí._ Giả sử lô mới có $s$ âm tiết và kéo theo việc gộp các đoạn cũ cỡ $b_1 < b_2 < ... < b_m$, với $b_(i+1) > 2 b_i$. Tổng số âm tiết phải chép là
  $ sum_(i=1)^m (s + b_1 + ... + b_i) <= m s + sum_(i=1)^m 2 b_i <= m s + 4 b_m. $
  Phần $m s$ chia cho $s$ âm tiết mới, mỗi âm tiết chịu $m = O(log n)$, một lần duy nhất. Phần $4 b_m$ chia cho các âm tiết của đoạn $b_m$, mỗi âm tiết chịu 4. Lần gộp cuối xảy ra vì $b_m <= 2y$ với $y$ là cỡ của phần gộp vào, nên đoạn chứa các âm tiết ấy lớn lên ít nhất $1 + 1\/2$ lần; mỗi âm tiết chịu phí này không quá $log_("1,5") n$ lần.
]

#menh-de("7.2", ten: [tương đương với dựng lại])[Sau mọi chuỗi thêm, xóa và gộp, mọi truy vấn cho cùng kết quả và cùng điểm với chỉ mục dựng lại từ đầu trên các tài liệu còn sống, giữ nguyên số hiệu.]

#chung-minh[
  Kết quả và điểm chỉ phụ thuộc $D$, $I$, $P$, $N$ và $A$. Các đại lượng này được giữ đúng sau từng thao tác: xâu bit còn sống là $D$; danh sách của từ $t$ trong các đoạn, lọc qua xâu bit, là $I(t)$, vì các đoạn phủ những khoảng số hiệu rời nhau và đoạn không bao giờ bị sửa; tổng $"df"$ của các đoạn trừ số tài liệu đã xóa chứa $t$ là $|I(t)|$; $N$ và tổng độ dài được cộng trừ khi thêm, xóa. Phép gộp chỉ chép lại các lần xuất hiện của tài liệu còn sống theo đúng thứ tự, đồng thời trừ số tài liệu bị loại khỏi bộ đếm đã xóa, nên không đổi đại lượng nào.
]

== Tổng hợp độ phức tạp <do-phuc-tap>

#figure(
  caption: [Độ phức tạp trong trường hợp xấu nhất. $n$, $m$: độ dài hai danh sách; $N$: số tài liệu; $h$: số chỗ khớp; $L$: độ dài từ; $r$: số đơn vị của truy vấn.],
  bang(
    columns: (1.1fr, 1.55fr, 1.05fr, 1.15fr), align: (left, left, left, left),
    dau: ([Thao tác], [Thời gian], [Bộ nhớ thêm], [Cận dưới]),
    [Giao, hợp, hiệu trộn], [$Theta(n + m)$], [kết quả], [$Omega(n)$ khi $m = Theta(n)$],
    [Giao nhảy], [$O(n log(1 + m\/n))$], [kết quả], [$Omega(n log(1 + m\/n))$],
    [Phép toán xâu bit], [$Theta(N\/64)$], [$N$ bit], [],
    [Tối ưu truy vấn], [$O(|q|)$ nhân chiều cao cây], [$O(|q|)$], [tối ưu tuyệt đối: co-NP-khó],
    [Elias–Fano: đọc, tìm], [$O(log n)$], [32 bit mỗi 512 bit phần cao], [lưu trữ: $n log_2(u\/n)$ bit],
    [VByte: tìm], [$O(log n + 128)$], [64 bit mỗi 128 phần tử], [],
    [WAND], [$O(r sum_t "df"(t))$, cộng $O(log k)$ mỗi tài liệu chấm], [$O(k + r N\/2^s)$], [Mệnh đề 5.3],
    [Khoảng cách có trọng số], [$O(L^2)$], [$O(L)$], [không $O(L^(2 - eta))$ theo SETH],
    [Tìm trên cây BK], [$O(|T| L^2)$], [$O(|T|)$], [],
    [Thêm tài liệu], [$O(log n)$ mỗi âm tiết, khấu hao], [đoạn đang gộp], [],
    [Đoạn trích], [$O(abs(d) + h log h)$], [$O(abs(d))$], [$Omega(abs(d))$ để đọc văn bản],
  ),
) <bang-do-phuc-tap>

*Chất lượng nghiệm.* Hai bài toán tối ưu trong đề tài được xử lý khác nhau. Bài toán top-$k$ được giải chính xác (Định lý 5.2), không phải xấp xỉ. Bài toán chọn kế hoạch truy vấn thì khó về mặt lý thuyết (Mệnh đề 3.4), nên chương trình chọn thứ tự giao theo quy tắc tham lam và chỉ bảo đảm tối ưu theo nghĩa trường hợp xấu nhất (Mệnh đề 3.3).

== Đã chứng minh, đã đo, và mới chỉ là nhận định

#figure(
  caption: [Phân loại các khẳng định của báo cáo theo mức độ chắc chắn.],
  bang(
    columns: (auto, 1fr), align: (left, left),
    dau: ([Loại], [Khẳng định]),
    [(a) Đã chứng minh], [Định lý 1.1–1.4, 3.1, 4.1, 5.2, 6.1, 6.2; Bổ đề 1.4a, 5.1; Mệnh đề 1.5, 2.1, 2.2, 3.2–3.4, 4.2–4.4, 5.3, 5.4, 7.1, 7.2. Trong đó phần cốt lõi của 1.1–1.3, 3.1 và 6.2 được Lean 4 kiểm lại.],
    [(b) Kết quả tính toán], [Mọi con số thời gian, dung lượng, số tài liệu phải chấm, tỷ lệ trùng với vét cạn, độ phủ và tỷ lệ đột biến ở @kiem-thu và @thuc-nghiem. Chúng đúng với kho, bộ truy vấn và máy đã nêu.],
    [(c) Nhận định cần kiểm chứng], [WAND bỏ được phần lớn tài liệu trên truy vấn của người dùng thật; cây BK chỉ xét một phần nhỏ từ điển; cộng điểm tên bài làm thứ hạng tốt hơn với người dùng thật; các ngưỡng 16, $2^4$, 32 chọn trên một máy vẫn hợp lý trên máy khác.],
  ),
) <bang-m5>
