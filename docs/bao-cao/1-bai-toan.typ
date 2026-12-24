#import "mau.typ": *

= Bài toán và phạm vi

== Nhu cầu

Một phòng ban, một lớp học hay một thư viện nhỏ thường có vài trăm tới vài chục nghìn tệp PDF, Word và văn bản thuần. Tìm bằng ô tìm kiếm của hệ điều hành gặp bốn trở ngại với tiếng Việt: người dùng quen gõ không dấu; cùng một chữ có nhiều cách mã hóa và hai kiểu đặt dấu thanh; gõ nhầm một phím là không ra gì; và kết quả không được xếp theo mức liên quan. ViSearch là ứng dụng web chạy trên một máy, nhận những tệp đó và trả lời truy vấn trong vài mili giây, kèm lời giải thích vì sao mỗi kết quả được chọn.

== Yêu cầu và cách đáp ứng

#figure(
  caption: [Các yêu cầu chức năng của đề tài và nơi trình bày.],
  bang(
    columns: (auto, 1.4fr, 1.6fr, auto), align: (left, left, left, left),
    dau: ([Mã], [Yêu cầu], [Trong ViSearch], [Xem]),
    [F1], [Nạp PDF, DOCX, TXT; tách âm tiết; chuẩn hóa dấu và Unicode; tìm có dấu, không dấu], [Đọc cả phông cũ TCVN3 và báo cho người dùng; không dấu là một tập biến thể], [@bien-the, @cai-dat],
    [F2], [AND, OR, NOT, ngoặc, cụm từ chính xác; hiển thị cây truy vấn], [Cây gõ vào và cây đã tối ưu, có số tài liệu ở từng nút], [T2, T3],
    [F3], [TF-IDF, BM25; top-$k$ có cắt tỉa; trích đoạn, tô sáng], [WAND trên từng cửa sổ 16 tài liệu, cho đúng kết quả của vét cạn], [T5],
    [F4], [Chịu lỗi $delta in {1, 2}$; lỗi dấu thanh là phép sửa rẻ], [Levenshtein có trọng số trên cây BK; thêm gợi ý "Có phải bạn muốn tìm"], [T6, @goi-y],
    [F5], [Cập nhật tăng dần khi thêm, xóa], [Đoạn bất biến, gộp logarit; tìm được trong lúc đang ghi], [@cap-nhat],
    [F6], [Precision\@k, MAP, nDCG\@k; trang quản trị], [Gán nhãn ngay trong ứng dụng, tính cả hệ số kappa; thống kê dung lượng và thời gian], [@san-pham],
  ),
) <bang-chuc-nang>

== Phạm vi

Lõi (chỉ mục, thuật toán tập hợp, nén, xếp hạng, khoảng cách chuỗi) được cài từ đầu, không dùng thư viện tìm kiếm nào. Thư viện ngoài chỉ dùng để đọc tệp, làm máy chủ và giao diện, và làm đối chứng khi đo (Lucene, Roaring). Ứng dụng phục vụ một kho trên một máy, không có đăng nhập và phân quyền, không quét ảnh thành chữ. Phần mở rộng tùy chọn của đề tài (tìm theo vectơ, chỉ mục FM) chưa làm.
