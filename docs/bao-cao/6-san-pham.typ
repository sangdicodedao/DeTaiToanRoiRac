#import "mau.typ": *

#let ich = ket-qua("features")
#let goi-y = ket-qua("suggest")
#let man-hinh(ten) = box(stroke: 0.5pt + luma(190), image("../hinh/" + ten + ".png", width: 100%))
#let hai-man-hinh(trai, phai) = grid(columns: (1fr, 1fr), column-gutter: 0.6cm, man-hinh(trai), man-hinh(phai))

= Sản phẩm <san-pham>

Ứng dụng có bốn trang: Tìm kiếm, Tài liệu, Đánh giá, Quản trị. Chương này xét từng tính năng từ phía người dùng: nó giải quyết việc gì, và đo được là có ích tới đâu.

== Tìm kiếm

#figure(
  kind: image,
  caption: [Truy vấn Boole trên kho 100 000 bài, với cây truy vấn sau khi tối ưu.],
  man-hinh("tim-boole"),
) <hinh-boole>

*Một ô nhập cho mọi cách tìm.* Gõ vài từ thì được xếp hạng; có AND, OR, NOT hoặc ngoặc kép thì ứng dụng tự chuyển sang tìm Boole. Ô tùy chọn chỉ cần tới khi muốn đổi cách tính điểm hoặc bật chịu lỗi.

*Cây truy vấn (F2).* Cột phải của @hinh-boole vẽ cây như người dùng viết hoặc cây sau khi tối ưu, ghi số tài liệu ở từng nút, rồi liệt kê từng bước tính với thuật toán đã chọn và thời gian. Khi đổi giữa hai cây, các nút dời tới chỗ mới, nên thấy được phép NOT đã thành phép hiệu và vế nhỏ đã lên trước. Người học Toán rời rạc có thể dùng nó để xem luật De Morgan và các phép tập hợp chạy trên dữ liệu thật.

*Vì sao kết quả này đứng trên (F3).* Mỗi kết quả có bảng giải thích: từng từ xuất hiện mấy lần, có trong bao nhiêu bài, góp bao nhiêu điểm, và được cộng bao nhiêu vì khớp tên bài (@hinh-tim, trái). Tổng các ô đúng bằng điểm dùng để xếp hạng.

*Gõ không dấu, gõ sai (F1, F4).* Truy vấn "chien dich dien bien phu" cho ra đúng bài cần tìm, và ứng dụng kể ra những dạng có dấu mà nó đã tìm thay. Khi có từ gõ nhầm, dòng "Có phải bạn muốn tìm" đề nghị câu đúng (@hinh-tim, phải). Câu gõ của người dùng không bao giờ bị tự ý thay đổi. Người muốn chủ động thì bật chịu lỗi cho cả truy vấn, hoặc viết `~1` sau riêng một từ.

*Đọc ngay tại chỗ khớp.* Bấm vào một kết quả thì toàn văn mở ra ở chỗ khớp đầu tiên. Hai nút Trước, Sau đi qua từng chỗ khớp, và một dải bên lề đánh dấu vị trí của tất cả, nên với bài dài vẫn biết từ khóa nằm dày ở đoạn nào.

#figure(
  kind: image,
  caption: [Trái: gõ không dấu, mở bảng giải thích điểm. Phải: gõ nhầm một từ, có câu gợi ý.],
  hai-man-hinh("tim-khong-dau", "tim-go-sai"),
) <hinh-tim>

== Kho tài liệu, đánh giá và quản trị

*Nạp và xóa (F1, F5).* Chọn hoặc kéo thả nhiều tệp một lúc. Tài liệu tìm được ngay khi nạp xong, trong lúc người khác vẫn đang tìm. Xóa có hỏi lại, và tài liệu biến mất khỏi mọi kết quả ngay sau đó.

*Đánh giá (F6).* Mỗi người gán nhãn chỉ thấy nhãn của mình; danh sách trộn kết quả của mọi hệ thống theo thứ tự ngẫu nhiên và không ghi hệ thống nào tìm ra (@hinh-kho, trái). Có thể gán bằng ba phím 0, 1, 2; trang tự chuyển sang tài liệu kế tiếp. Đủ nhãn thì trang tự tính Precision\@10, MAP, nDCG\@10 và hệ số kappa.

*Quản trị (F6).* Trang này cho biết từng phần của chỉ mục chiếm bao nhiêu, mấy bit cho mỗi mục, so với khi không nén (@hinh-kho, phải), cùng phân bố thời gian của các truy vấn từ lúc khởi động. Trên kho thử, vị trí của từ chiếm ba phần tư dung lượng: đó là cái giá của tìm cụm từ và tô sáng.

#figure(
  kind: image,
  caption: [Trái: gán nhãn cho một truy vấn. Phải: dung lượng từng phần của chỉ mục.],
  hai-man-hinh("gan-nhan", "quan-tri"),
) <hinh-kho>

== Khi đầu vào sai <dau-vao-sai>

@bang-dau-vao-sai liệt kê những trường hợp đã được thử. Nguyên tắc chung: nói rõ chuyện gì xảy ra và người dùng nên làm gì, và một tệp hỏng không bao giờ kéo theo tệp khác.

#figure(
  caption: [Cách ứng dụng trả lời dữ liệu sai (R6). Mỗi dòng có kiểm thử tự động.],
  bang(
    columns: (1fr, 1.45fr), align: (left, left),
    dau: ([Đầu vào], [Ứng dụng trả lời]),
    [PDF là ảnh quét], [Báo tệp không có lớp chữ và khuyên nhận dạng chữ trước],
    [PDF hoặc DOCX có mật khẩu, tệp `.doc` đời cũ], [Nêu đúng lý do, hướng dẫn bỏ mật khẩu hoặc lưu lại thành `.docx`],
    [Tệp hỏng, tệp nén bung ra quá lớn, ảnh đổi đuôi thành `.txt`], [Từ chối riêng tệp đó, các tệp còn lại vẫn được nạp],
    [Văn bản gõ bằng phông TCVN3 (.VnTime)], [Tự chuyển sang Unicode và báo cho người dùng biết],
    [Truy vấn thiếu ngoặc, thừa toán tử], [Nêu lỗi và bôi đen đúng ký tự sai trong ô nhập],
    [Mất kết nối giữa chừng khi nạp nhiều tệp], [Cho biết còn bao nhiêu tệp chưa nạp],
    [Mở cùng một kho ở hai cửa sổ lệnh], [Cửa sổ sau dừng lại và nói kho đang được dùng],
  ),
) <bang-dau-vao-sai>

== Giao diện

Ba nguyên tắc chi phối thiết kế. *Màu có nghĩa:* nền trắng, chữ và nút dùng một màu mực xanh đen; màu vàng rơm chỉ dành cho chỗ khớp với truy vấn, nên mắt thấy vàng là thấy câu trả lời. Không có hình trang trí, bóng đổ hay nhãn in hoa. *Chuyển động có việc:* tên bài vừa bấm dời từ danh sách lên đầu trang đọc, các nút của cây dời khi đổi kế hoạch; mỗi lần dưới nửa giây và không chặn cú bấm tiếp theo. Máy nào tắt hiệu ứng trong hệ điều hành thì hình chỉ mờ dần, và người dùng bật lại được ở chân trang. *Dùng được theo nhiều cách:* mọi thao tác làm được bằng bàn phím, số kết quả được đọc lên cho trình đọc màn hình, và cùng một trang co lại vừa màn hình điện thoại.

== Mỗi tính năng giúp được bao nhiêu <do-huu-dung>

Để trả lời bằng số, E13 dùng lại #so(ich.queries) truy vấn tìm bài đã biết của E11 (@chat-luong) nhưng gõ theo bốn cách, rồi bật và tắt từng tính năng. @bang-e13 cho tỷ lệ truy vấn có bài cần tìm trong mười kết quả đầu, và MRR\@10, tức trung bình của nghịch đảo thứ hạng.

#figure(
  caption: [E13. Tắt và bật từng tính năng trên cùng #so(ich.queries) truy vấn.],
  bang(
    columns: (auto, 1fr, auto, auto, auto, auto), align: (left, left, right, right, right, right),
    dau: ([Truy vấn được gõ], [Tính năng], [Top 10, tắt], [Top 10, bật], [MRR, tắt], [MRR, bật]),
    ..ich.rows.map(h => (
      h.typed, h.feature, phan-tram(h.off.found10), phan-tram(h.on.found10), so(h.off.mrr10, le: 3), so(h.on.mrr10, le: 3),
    )).flatten(),
  ),
) <bang-e13>

#let dong(go, ten) = ich.rows.find(h => h.typed == go and h.feature == ten)
#let khong-dau = dong("không dấu", "tìm cả từ có dấu")
#let thua = dong("đủ dấu", "chịu lỗi gõ, sai 1 chữ")
Ba điều rút ra được. Người gõ không dấu chỉ thiệt chút ít so với người gõ đủ dấu: #phan-tram(khong-dau.on.found10) so với #phan-tram(thua.off.found10). BM25 hơn hẳn TF-IDF, vì TF-IDF không xét độ dài nên thiên về bài dài; do đó BM25 là mặc định. Và chịu lỗi là con dao hai lưỡi: nó giúp truy vấn gõ sai, nhưng làm truy vấn gõ đúng kém đi (MRR từ #so(thua.off.mrr10, le: 3) xuống #so(thua.on.mrr10, le: 3)) vì những từ gần giống chen vào. Vì vậy chịu lỗi được tắt sẵn, còn câu gợi ý, vốn giúp ngang mức đó mà chỉ sửa oan #phan-tram(goi-y.collections.full.wrongly_corrected.native) số câu gõ đúng (E12), thì luôn bật.
