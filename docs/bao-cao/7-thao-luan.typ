= Thảo luận <thao-luan>

== Đã chứng minh, đã đo, và mới chỉ là nhận định (M5)

Không phải câu nào trong báo cáo cũng chắc chắn như nhau. @bang-m5 xếp các khẳng định thành ba loại. Điều đã chứng minh đúng với mọi kho và mọi truy vấn. Số đo thì chỉ đúng với kho, bộ truy vấn và máy đã nêu. Loại cuối là những điều còn phải kiểm chứng.

Có những câu hỏi mà chứng minh không trả lời được. Theo Định lý 1.4, giao nhảy thắng khi hai danh sách lệch nhau nhiều. Lệch bao nhiêu thì bắt đầu thắng lại phụ thuộc vào giá của một lần bộ xử lý đoán nhầm nhánh rẽ, và phải đo mới biết ngưỡng ấy nằm giữa 8 và 16 lần.

#figure(
  caption: [Các khẳng định của báo cáo, xếp theo mức độ chắc chắn.],
  bang(
    columns: (1fr, 4.6fr), align: (left, left),
    dau: ([Loại], [Khẳng định]),
    [(a) Đã chứng minh], [Định lý 1.1–1.4, 3.1, 4.1, 5.2, 6.1, 6.2, 8.1; Bổ đề 1.4a, 5.1, 8.3; Mệnh đề 1.5, 2.1, 2.2, 3.2–3.5, 4.2–4.4, 5.3, 5.4, 7.1, 7.2, 8.2, 8.4. Phần tính đúng của T1–T6 và của phần mở rộng được Lean 4 kiểm lại (@lean).],
    [(b) Kết quả tính toán], [Mọi con số về thời gian, dung lượng, số tài liệu phải chấm, tỷ lệ trùng vét cạn, độ phủ và nDCG\@10 ở @thuc-nghiem.],
    [(c) Nhận định cần kiểm chứng], [WAND bỏ được phần lớn tài liệu trên truy vấn của người dùng thật; cộng điểm tên bài làm thứ hạng tốt hơn với họ; các ngưỡng 16 (nhảy), 16 (cửa sổ) và 32 (số cửa sổ xét trước) chọn trên một máy vẫn hợp lý trên máy khác.],
  ),
) <bang-m5>

Trường hợp xấu nhất cũng có thể khác xa trường hợp thường gặp. Có kho mà WAND phải chấm mọi tài liệu. Trên kho thật, nó chỉ chấm trung bình #so(ket-qua("speedup").stages.at("cận theo cửa sổ").scored.mean, le: 0) trong khoảng #so(calc.round(ket-qua("correctness").ranked.bm25.mean_documents_matching / 1000) * 1000, le: 0) tài liệu có ít nhất một từ của truy vấn. Con số này thuộc loại (b). Điều đã chứng minh là dù bỏ qua bao nhiêu, câu trả lời vẫn đúng.

Khó xếp loại nhất là chất lượng tìm kiếm. E11 và E13 lấy truy vấn từ chính các bài Wikipedia. E16 dùng câu hỏi do người viết, nhưng đáp án có sẵn từ trước chứ không do hai người đọc và chấm từng kết quả như N4 đòi.#if co-nhan [ N4 có nhãn của hai người, đổi lại chỉ có #so(ket-qua("quality").n_topics) truy vấn soạn sẵn.] Vì vậy kết luận về chất lượng thuộc loại (b) với các bộ câu hỏi đã thử, và mới là loại (c) với người dùng của ứng dụng.

== Hạn chế

Hạn chế lớn nhất là ViSearch tìm theo từ, không theo nghĩa. Truy vấn "xe hơi" không ra bài chỉ viết "ô tô", và E17 cho thấy vectơ dựng từ chính kho chưa đủ tốt để sửa điều đó.

Hai tính năng dành cho người gõ vội cũng có mặt trái. Truy vấn không dấu mà ngắn thì khớp nhiều chữ khác nghĩa, và xếp hạng giảm bớt sự nhầm lẫn này chứ không khử hết. Chịu lỗi hai chữ với từ ngắn trả về hàng nghìn biến thể, vừa chậm vừa nhiễu, nên xếp hạng chỉ dùng 64 biến thể gần nhất.

Lean không chứng minh mã đang chạy, chỉ chứng minh mô hình của nó. Phép đối chiếu ngẫu nhiên thu hẹp khoảng cách giữa hai bên chứ không khép lại được. Phần thử cũng chưa phủ hết môi trường. Tệp thử phần lớn do chương trình tạo ra, ít tệp thật từ Word và máy quét. iPhone mới thử trên máy giả lập. Khả năng tiếp cận mới kiểm bằng công cụ, chưa có người dùng trình đọc màn hình thử.

== Rủi ro khi áp dụng thực tế

Đáng ngại nhất là dòng đầu của @bang-rui-ro, vì tìm không thấy thì ai cũng dễ kết luận là kho không có.

#figure(
  caption: [Những rủi ro khi đưa vào dùng thật và cách giảm.],
  bang(
    columns: (1fr, 1.3fr, 1.6fr), align: (left, left, left),
    dau: ([Rủi ro], [Vì sao xảy ra], [Cách giảm]),
    ["Không thấy" bị hiểu là "không có"], [Tài liệu là ảnh quét, hoặc dùng từ đồng nghĩa], [Tệp không có lớp chữ được báo ngay khi nạp; kết quả rỗng kèm cách tìm khác],
    [Lộ tài liệu nội bộ], [Mở cổng mạng khi ứng dụng chưa có đăng nhập], [Mặc định chỉ máy cục bộ truy cập được; dùng chung thì đặt sau cổng đăng nhập],
    [Mất kho], [Hỏng đĩa; ở bản trực tuyến là xóa dữ liệu duyệt web], [Sao lưu một thư mục là đủ, chỉ mục dựng lại được],
    [Kho lớn gấp nhiều lần kho đã đo], [Boole chậm theo độ dài danh sách, cây BK lớn theo từ điển], [Đo lại bằng `run_all.py` trước khi dùng; chia kho theo chủ đề],
  ),
) <bang-rui-ro>
