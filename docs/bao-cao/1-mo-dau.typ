= Mở đầu <mo-dau>

== Bài toán thực tiễn

Một phòng ban, một lớp học hay một thư viện nhỏ thường giữ vài trăm tới vài chục nghìn tệp PDF, Word và văn bản thuần. Tìm lại một thông tin trong đó bằng ô tìm kiếm của hệ điều hành không dễ, nhất là với tiếng Việt. Nhiều người quen gõ không dấu. Cùng một chữ lại có nhiều cách mã hóa và hai kiểu đặt dấu thanh, nên hai tệp cùng viết "hòa" mà máy có thể coi là hai chữ khác nhau. Gõ nhầm một phím thì có khi không ra gì. Còn khi ra nhiều tệp, chúng thường không xếp theo mức liên quan.

Nhìn bằng Toán rời rạc, mỗi từ ứng với _tập hợp_ các tài liệu chứa nó. Tìm tài liệu có "đại học" mà không có "cao đẳng" là lấy hiệu của hai tập. Truy vấn dài hơn là một _cây biểu thức_ trên các phép tập hợp. Định nghĩa chỉ có vậy, cái khó nằm ở cỡ dữ liệu. Kho dùng trong báo cáo có 100.000 tài liệu với hơn bảy trăm nghìn từ khác nhau. Phải lưu chừng ấy tập cho gọn, tính biểu thức cho nhanh, rồi chứng minh rằng cách tính nhanh cho đúng kết quả của cách hiển nhiên là đọc lần lượt từng tài liệu.

== Người dùng mục tiêu

ViSearch dành cho người hay phải tìm lại tài liệu của mình (@bang-nguoi-dung). F1–F6 là mã chức năng.

#figure(
  caption: [Bốn nhóm người dùng và những gì ViSearch làm cho họ.],
  bang(
    columns: (1fr, 1.45fr, 1.7fr), align: (left, left, left),
    dau: ([Người dùng], [Việc cần làm], [ViSearch đáp ứng]),
    [Nhân viên văn phòng], [Tìm lại quy định, biên bản; hay gõ vội, gõ không dấu], [Gõ không dấu vẫn ra chữ có dấu; gợi ý câu đúng khi gõ nhầm (F1, F4)],
    [Giảng viên, sinh viên, thủ thư], [Lọc theo điều kiện chặt chẽ, tới đúng câu cần trích], [AND, OR, NOT, cụm từ, cây truy vấn; mở tài liệu ngay tại chỗ khớp (F2, F3)],
    [Người giữ kho tài liệu], [Thêm, xóa tệp; biết kho và chỉ mục lớn cỡ nào], [Nạp nhiều tệp một lúc, tìm được ngay; trang Quản trị (F1, F5, F6)],
    [Người đánh giá chất lượng], [So các công thức xếp hạng bằng nhãn của người], [Gán nhãn trong ứng dụng, tính nDCG\@10, MAP, kappa (F6)],
  ),
) <bang-nguoi-dung>

== Phạm vi và giới hạn

Sản phẩm có đủ sáu chức năng F1–F6 và giải sáu bài toán T1–T6 của đề tài. Chỉ mục, các phép tập hợp, mã nén, xếp hạng và khoảng cách chuỗi đều được cài từ đầu. Thư viện ngoài chỉ lo việc xung quanh như đọc tệp, làm máy chủ và vẽ giao diện. Lucene và Roaring chỉ dùng để đối chứng khi đo.

Có những việc ViSearch không làm, và giới hạn này được chọn từ đầu. Mỗi kho nằm trên một máy và do một người quản lý, nên ứng dụng không có đăng nhập hay phân quyền. Nó không nhận dạng chữ trong ảnh quét, và tìm theo từ chứ không theo nghĩa. Đề tài gợi ý hai phần mở rộng. Chỉ mục FM được làm trọn vẹn (@mau-fm), còn xếp hạng lai với vectơ chỉ dừng ở mức thử và đo (E17).

== Đóng góp của nhóm

Thuật toán nào trong lõi cũng có chứng minh, và chứng minh gắn thẳng với mã nguồn. Biến trong chứng minh là biến của chương trình. Bộ kiểm thử dừng ở từng vòng lặp để kiểm đúng bất biến đã phát biểu (@kiem-thu), còn Lean 4 kiểm lại phần tính đúng của cả sáu bài toán (@lean). Phần thực nghiệm đo trên 100.000 văn bản, lấy Lucene làm đối chứng, và chạy lại được bằng một lệnh.

Thứ tự giao các danh sách có hai cận. Giao danh sách ngắn trước là cách tốt nhất trong trường hợp xấu nhất (Mệnh đề 3.3), và trên dữ liệu nào nó cũng không tốn quá hai lần thứ tự tốt nhất (Mệnh đề 3.5). Với xếp hạng, thêm hay xóa tài liệu không buộc phải tính lại các cận điểm. Bổ đề 5.1 cho biết cách hiệu chỉnh để phép cắt tỉa vẫn đúng.

Tiếng Việt cần một khoảng cách chuỗi riêng. ViSearch tính sai dấu thanh bằng nửa sai chữ, và khoảng cách ấy vẫn là một metric (Định lý 6.1) nên dùng được cây BK. Ví dụ 6.3 nêu một cách cho giá thoạt nhìn tự nhiên hơn, nhưng làm phép tìm bỏ sót. Với những mẫu như `*đuôi` hay `đầu*đuôi`, Định lý 8.1 cho phép tìm trên chính bộ mã nén của chỉ mục mà không đọc từ điển.
