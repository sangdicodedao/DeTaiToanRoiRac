#import "mau.typ": *

= Kiến trúc <kien-truc>

== Ba lớp

#figure(
  placement: auto,
  caption: [Ba lớp của ViSearch. Mũi tên chỉ chiều gọi; lớp dưới không biết gì về lớp trên.],
  khung(
    440, 186,
    mui-ten(220, 24, 220, 56), mui-ten(220, 80, 220, 106),
    mui-ten(62, 80, 62, 164), mui-ten(290, 132, 290, 164),
    nhan(220, 14, box(width: 420pt, align(center)[*Giao diện* (`static/`): Vue 3, không cần bước dựng. Tìm, đọc, quản lý kho, gán nhãn, thống kê]), vien: 0.6pt),
    nhan(220, 68, box(width: 420pt, align(center)[*Dịch vụ* (`service/`): REST bằng FastAPI; đọc tệp; SQLite; giữ kho và chỉ mục nhất quán]), vien: 0.6pt),
    nhan(290, 119, box(width: 280pt, align(center)[*Lõi* (`core/`): chỉ dùng NumPy và Numba. Tách từ, chỉ mục nén, phép toán tập hợp, WAND, cây BK]), vien: 0.6pt),
    nhan(62, 175, [Cơ sở dữ liệu `documents.db`], vien: 0.5pt + luma(140)),
    nhan(290, 175, [Tệp chỉ mục `index/` (toàn văn) và `titles/` (tên bài)], vien: 0.5pt + luma(140)),
    nhan(254, 40, [HTTP, JSON]), nhan(255, 93, [lời gọi hàm]),
  ),
) <hinh-kien-truc>

Mã nguồn chia ba lớp (@hinh-kien-truc). Lõi là một thư viện độc lập: nhận số hiệu và văn bản, trả về danh sách số hiệu có điểm; không biết tới tệp PDF, cơ sở dữ liệu hay web. Nhờ vậy lõi được kiểm thử, đo tốc độ và đối chiếu với Lucene mà không cần chạy máy chủ. Dịch vụ nối lõi với thế giới bên ngoài. Giao diện chỉ nói chuyện với dịch vụ qua REST, nên có thể thay bằng một chương trình khác. Một kiểm thử tự động bảo đảm không tệp nào trong lõi nhập gì từ hai lớp trên hoặc từ thư viện ngoài NumPy và Numba.

== Một lượt tìm

+ Dịch vụ nhận chuỗi truy vấn và các tùy chọn, lấy *ảnh chụp* hiện tại của chỉ mục. Ảnh chụp là một đối tượng bất biến, nên một lượt tìm luôn thấy đúng một phiên bản của kho dù có người đang thêm tài liệu.
+ Lõi phân tích cú pháp. Có toán tử hoặc ngoặc kép thì tìm Boole, nếu không thì tìm xếp hạng.
+ Mỗi lá được đổi thành tập biến thể (@bien-the). Tìm Boole tính cây đã tối ưu rồi chấm điểm các tài liệu khớp; tìm xếp hạng chạy WAND. Cả hai cộng điểm thưởng tên bài.
+ Với mười tài liệu của trang kết quả, lõi đọc vị trí khớp trong chỉ mục, chọn đoạn trích và khoảng cần tô sáng.
+ Dịch vụ trả JSON gồm kết quả, cây truy vấn, phần điểm của từng từ và thời gian đã dùng.

== Thêm, xóa, và khi máy tắt đột ngột

Bảng `documents` trong SQLite là nguồn sự thật; chỉ mục luôn dựng lại được từ đó. Mọi thay đổi đi theo một thứ tự cố định: ghi cơ sở dữ liệu, cập nhật chỉ mục trong bộ nhớ, rồi lưu chỉ mục. Khi lưu, các đoạn mới được ghi ra tệp riêng, sau đó tệp kê khai được thay bằng một phép đổi tên nguyên tử, cuối cùng mới xóa đoạn cũ. Dừng ở bước nào thì trên đĩa cũng còn một bộ đầy đủ. Lúc mở lại, chương trình so tập số hiệu của hai bên:

- tài liệu có trong kho mà chưa có trong chỉ mục thì được thêm;
- tài liệu có trong chỉ mục mà kho đã xóa thì bị loại;
- chỉ mục hỏng (sai mã kiểm), khác phiên bản, hoặc thuộc một kho khác thì được dựng lại.

Chỉ một luồng được ghi tại một thời điểm, và một khóa ở mức hệ điều hành ngăn hai tiến trình cùng mở một kho. Người đọc không phải chờ khóa nào, vì họ dùng ảnh chụp.

== Vì sao Python với Numba

Đề tài gợi ý lõi bằng Rust hoặc C++. Nhóm chọn viết các vòng lặp nóng bằng một tập con của Python rồi để Numba @numba dịch thẳng ra mã máy, vì ba lý do. Người dùng cài bằng `pip` mà không cần trình biên dịch. Cùng một mã nguồn chạy được ở hai chế độ: mã máy khi sử dụng, và Python thường khi đo độ phủ và kiểm thử đột biến, nên thứ được kiểm thử đúng là thứ được chạy. Và tốc độ đủ đạt yêu cầu, như E6 và E8 cho thấy. Cái giá là lần chạy đầu tiên phải chờ biên dịch chừng nửa phút, sau đó mã máy được lưu lại.
