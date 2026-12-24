#import "mau.typ": *

= Cài đặt lõi <cai-dat>

Chương trước chứng minh thuật toán trên các đối tượng toán học. Chương này nói về những chỗ mà mã nguồn phải thêm điều gì đó để chạy đúng và chạy nhanh trên máy thật. Lời giải thích đi theo từng hàm, từng dòng nằm ở tệp `docs/giai-thich-ma.md` nộp kèm.

#figure(
  caption: [Các mô-đun của lõi và phần toán học tương ứng.],
  bang(
    columns: (auto, 1fr, auto), align: (left, left, left),
    dau: ([Mô-đun], [Việc phải làm], [Cơ sở]),
    [`textproc`], [Chuẩn hóa Unicode, đặt lại dấu thanh, tách âm tiết], [@mo-hinh],
    [`setops`, `bitset`], [Giao, hợp, hiệu trên danh sách và trên xâu bit], [T1, T2],
    [`bits`, `elias_fano`, `vbyte`], [Đọc ghi từng bit; nén và tìm trên dữ liệu nén], [T4],
    [`segment`, `index`], [Đoạn bất biến, gộp, xóa, ảnh chụp, lưu ra tệp], [T4, @cap-nhat],
    [`query`, `optimizer`, `evaluator`], [Phân tích cú pháp, khử NOT, tính theo thứ tự rẻ nhất trước], [T3],
    [`fuzzy`, `resolver`], [Cây BK; đổi mỗi từ thành tập biến thể và danh sách của nó], [T6],
    [`ranking`, `titles`], [BM25, TF-IDF, WAND, điểm thưởng tên bài], [T5],
    [`snippet`, `engine`], [Đoạn trích, tô sáng, giải thích điểm, gợi ý chính tả], [mục này],
    [`metrics`], [Precision\@k, AP, nDCG\@k, kappa của Cohen], [@thuc-nghiem],
  ),
) <bang-mo-dun>

== Từ ký tự tới âm tiết

Hai người cùng gõ chữ "hòa" có thể lưu hai chuỗi byte khác nhau. Nếu không xử lý, tìm chuỗi này sẽ không ra chuỗi kia dù mắt thường không phân biệt được. @bang-chuan-hoa liệt kê các trường hợp thật mà lõi quy về một dạng.

#figure(
  caption: [Cùng một chữ, nhiều cách viết. Cột giữa là từ nằm trong chỉ mục.],
  bang(
    columns: (auto, auto, 1fr), align: (left, left, left),
    dau: ([Trong tệp], [Trong chỉ mục], [Vì sao khác nhau]),
    [Hoà, hòa, HÒA], [hòa], [Hai kiểu đặt dấu thanh; chữ hoa],
    [e, dấu mũ, dấu sắc], [ế], [Dấu lưu thành ký tự rời (NFD), hay gặp trong tệp từ macOS],
    [Ðà Nẵng], [đà, nẵng], [Chữ Eth (U+00D0) của tiếng Iceland trông giống Đ (U+0110)],
    [trư-ờng], [trường], [Gạch nối mềm không hiện ra nhưng cắt đôi âm tiết, hay gặp trong PDF],
    [50 m²], [50, m2], [Số mũ không có trên bàn phím],
  ),
) <bang-chuan-hoa>

Đặt lại dấu thanh cần biết cấu tạo âm tiết. Hàm `tone_position` tách âm đầu, cụm nguyên âm và âm cuối rồi áp dụng quy tắc chính tả: nguyên âm có dấu phụ (ă, â, ê, ô, ơ, ư) được ưu tiên; có âm cuối thì đặt ở nguyên âm cuối cùng; nếu không thì đặt ở nguyên âm áp chót. Hai âm đầu "qu" và "gi" phải xét riêng, vì chữ u và i ở đó không thuộc vần: "quý" nhưng "gìn". Chữ không có vần tiếng Việt, như "señor", được giữ nguyên.

Chuẩn hóa NFC của Python trên Windows chậm theo bình phương độ dài với văn bản vài triệu ký tự. Lõi cắt văn bản thành khúc và chuẩn hóa từng khúc. Phép cắt an toàn vì chỉ cắt ngay trước một ký tự ASCII: ký tự ASCII không bao giờ ghép với ký tự đứng trước nó, nên không có cặp chữ và dấu nào bị tách ra hai khúc.

== Dựng một đoạn chỉ mục

`SegmentBuilder` đánh số tạm cho từng từ lần đầu gặp, rồi khi dựng thì xếp từ điển theo thứ tự chữ cái. Các lần xuất hiện (từ, tài liệu, vị trí) được đưa về đúng nhóm bằng *sắp xếp đếm*: biết từ $t$ xuất hiện $"cf"(t)$ lần thì biết ngay ô đầu tiên của nhóm $t$; quét kho đúng một lượt theo thứ tự tài liệu và vị trí, mỗi lần xuất hiện được đặt vào ô kế tiếp của nhóm nó. Vì lượt quét có thứ tự nên trong từng nhóm dữ liệu tự tăng dần, không cần sắp xếp lại. Tổng thời gian là $O(n_"âm tiết" + |T| log |T|)$.

Kích thước ba dãy Elias–Fano của một từ chỉ phụ thuộc ba số $"df"$, $"cf"$ và tổng độ dài vị trí. Vì thế lõi không lưu con trỏ tới đầu mỗi danh sách mà cộng dồn lại khi mở tệp. Với hơn bảy trăm nghìn từ, trong đó quá nửa chỉ xuất hiện trong một tài liệu, bỏ được các con trỏ này là đáng kể.

Gộp hai đoạn đi qua từ điển chung hai lượt với cùng một hàm: lượt đầu chỉ đo kích thước mới của từng danh sách sau khi bỏ tài liệu đã xóa, lượt sau mới ghi bit vào đúng vị trí. Nhờ vậy bộ nhớ thêm chỉ bằng danh sách dài nhất, không phải cả chỉ mục giải nén.

== Vòng lặp nóng <vong-lap-nong>

Mỗi truy vấn đọc hàng trăm nghìn số từ dữ liệu nén, nên hàm đọc bit (@ma-doc-bit) quyết định tốc độ của cả lõi.

#trich-ma("visearch/core/bits.py", "read_bits", [Đọc `width` bit từ vị trí `pos`]) <ma-doc-bit>

Số cần đọc có thể nằm vắt qua hai từ máy 64 bit. Cách viết tự nhiên là kiểm tra rồi mới đọc từ thứ hai, và bản đầu tiên viết như vậy. Khi đo thì gặp một điều lý thuyết không giải thích được: giải nén danh sách của "đại" lâu gấp sáu lần danh sách của "của", dù ngắn hơn ba lần. Đọc mã trung gian LLVM do Numba sinh ra mới thấy nguyên nhân. Numba đếm tham chiếu tới mảng bằng lệnh khóa của bộ xử lý; bình thường các cặp tăng giảm triệt tiêu nhau, nhưng nhánh rẽ làm trình biên dịch không chứng minh được điều đó, nên mỗi lần đọc một số phải trả thêm hai lệnh khóa. Danh sách của "của" gần kín kho nên không có bit thấp nào để đọc, và thoát được khoản phí này. Bản hiện tại luôn đọc cả hai từ máy, không rẽ nhánh. Viết `(w << 1) << (63 - shift)` thay cho `w << (64 - shift)` vì khi `shift = 0`, phép dịch đúng 64 bit không được định nghĩa. Đổi lại, mảng phải có ít nhất một từ máy đệm ở cuối; bộ kiểm thử chạy thêm một lượt ở chế độ kiểm tra biên mảng để bảo đảm điều đó. Mức tăng tốc được đo ở E7.

Hai cạm bẫy khác đáng ghi lại. Trong Numba, một phép tính trộn số nguyên có dấu và không dấu 64 bit cho ra số thực, làm mất các bit thấp mà không báo lỗi; vì vậy mọi hằng số trong lõi đều được ép kiểu tường minh. Và các hạt nhân nhả khóa toàn cục của trình thông dịch (`nogil`), nên nhiều truy vấn chạy song song thật sự trên nhiều nhân.

== Đoạn trích và tô sáng

Chỗ khớp lấy thẳng từ chỉ mục vị trí nên không phải dò lại từ khóa trong toàn văn, và chỗ được tô luôn đúng là chỗ làm tài liệu khớp, kể cả khi khớp nhờ biến thể không dấu hay gõ sai. Đoạn trích dài 45 âm tiết được chọn sao cho chứa nhiều từ khóa *khác nhau* nhất, rồi tới nhiều chỗ khớp nhất.

Chỉ cần xét các cửa sổ có mép phải trùng với cuối một chỗ khớp: từ một cửa sổ bất kỳ, dời sang trái tới khi mép phải chạm chỗ khớp cuối cùng bên trong thì không mất chỗ khớp nào. Vậy có nhiều nhất $h$ cửa sổ với $h$ chỗ khớp, và hai con trỏ chỉ tiến duyệt hết chúng trong $O(h log h)$, kể cả phần sắp xếp. Cuối cùng cửa sổ được nới ra để bắt đầu ở đầu câu nếu gần đó có đầu câu.

== Gợi ý "Có phải bạn muốn tìm" <goi-y>

Tìm chịu lỗi (T6) trả lời câu hỏi "từ nào gần giống từ này". Gợi ý phải trả lời câu khó hơn: "người dùng có gõ nhầm không". Từ điển không đủ để kết luận, vì hai lý do. Kho nhỏ thiếu rất nhiều từ đúng. Còn kho lớn chứa sẵn đủ loại lỗi gõ, và sai dấu tiếng Việt thường cho ra một từ có nghĩa khác, như "chiên tranh".

Lõi dùng *ngữ cảnh* làm bằng chứng. Với từ thứ $i$ của truy vấn, gọi $e(x)$ là số tài liệu trong đó $x$ đứng ngay cạnh từ thứ $i - 1$ hoặc $i + 1$; số này đếm được nhờ chỉ mục vị trí. Một từ có $e(x) >= 30$ được coi là gõ đúng. Nếu không, lõi xét tối đa sáu biến thể cách một lần gõ nhầm (sai, thiếu, thừa một chữ; đảo hai chữ; sai dấu; quên bật bộ gõ) và chỉ đề nghị biến thể $y$ khi $e(y)$ gấp ít nhất 30 lần (khác dấu thanh) hoặc 300 lần (khác một chữ) so với $e(x) + 1$. Các ngưỡng được chọn trên một bộ câu thử rồi kiểm ở E12, trên năm cỡ kho từ 9 tới 100 000 tài liệu.
