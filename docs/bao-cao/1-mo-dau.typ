= Mở đầu <mo-dau>

== Bài toán thực tiễn

Một phòng ban, một lớp học hay một thư viện nhỏ thường giữ vài trăm tới vài chục nghìn tệp PDF, Word và văn bản thuần. Tìm lại một thông tin bằng ô tìm kiếm của hệ điều hành thì gặp bốn trở ngại với tiếng Việt: nhiều người quen gõ không dấu; cùng một chữ có nhiều cách mã hóa và hai kiểu đặt dấu thanh; gõ nhầm một phím là không ra gì; và kết quả không được xếp theo mức liên quan.

Đằng sau nhu cầu ấy là một bài toán của Toán rời rạc. Mỗi từ ứng với _tập hợp_ các tài liệu chứa nó. Tìm tài liệu có "đại học" mà không có "cao đẳng" là lấy hiệu của hai tập, và cả truy vấn là một _cây biểu thức_ trên các phép tập hợp. Với 100.000 tài liệu và hơn bảy trăm nghìn từ, câu hỏi trở thành: biểu diễn các tập ấy thế nào cho gọn, tính biểu thức theo thứ tự nào cho nhanh, và làm sao chứng minh rằng cách nhanh vẫn cho đúng kết quả của cách hiển nhiên. ViSearch trả lời các câu hỏi đó bằng một ứng dụng dùng được thật.

== Người dùng mục tiêu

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

Sản phẩm có đủ sáu chức năng F1–F6 và giải sáu bài toán T1–T6 của đề tài. Lõi, gồm chỉ mục, phép tập hợp, nén, xếp hạng và khoảng cách chuỗi, được cài từ đầu, không dùng thư viện tìm kiếm nào. Thư viện ngoài chỉ dùng để đọc tệp, làm máy chủ và giao diện, và làm đối chứng khi đo (Lucene, Roaring).

Các giới hạn được chọn từ đầu: một kho trên một máy, do một người quản lý, nên không có đăng nhập và phân quyền; không nhận dạng chữ trong ảnh quét; tìm theo từ, không theo nghĩa. Phần mở rộng tùy chọn của đề tài (tìm theo vectơ, chỉ mục FM) không làm.

== Đóng góp của nhóm

- *Một lõi tìm kiếm mà mọi thuật toán đều có chứng minh gắn với mã.* Các biến trong chứng minh là các biến của chương trình, và bộ kiểm thử dừng ở từng vòng lặp để kiểm đúng bất biến đã phát biểu (@kiem-thu). Ba phần được Lean 4 kiểm lại, kèm phép đối chiếu mô hình Lean với mã đang chạy (@lean).
- *Cắt tỉa vẫn đúng khi kho thay đổi.* Cận điểm theo từng cửa sổ 16 tài liệu được tính sẵn một lần, và Bổ đề 5.1 cho cách hiệu chỉnh khi thêm, xóa tài liệu làm đổi độ dài trung bình, không phải tính lại.
- *Khoảng cách chuỗi hợp với tiếng Việt.* Sai dấu thanh tốn bằng nửa sai chữ, và vẫn là một metric nên cây BK dùng được (Định lý 6.1). Ví dụ 6.3 cho thấy một cách cho giá tự nhiên hơn sẽ làm phép tìm bỏ sót.
- *Hai cận cho thứ tự giao.* Xếp danh sách ngắn trước là tốt nhất trong trường hợp xấu nhất (Mệnh đề 3.3), và không bao giờ tốn quá hai lần thứ tự tốt nhất (Mệnh đề 3.5).
- *Đo ở quy mô thật và chạy ở nơi người dùng cần.* Mọi kết quả đo trên 100.000 văn bản, có Lucene làm đối chứng, chạy lại được bằng một lệnh. Bản trực tuyến dùng cùng mã nguồn, không cần cài gì và không gửi tài liệu của người dùng đi đâu.
