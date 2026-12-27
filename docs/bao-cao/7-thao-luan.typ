= Thảo luận <thao-luan>

== Đã chứng minh, đã đo, và mới chỉ là nhận định (M5)

@bang-m5 xếp các khẳng định của báo cáo thành ba loại. Ba điểm sau cho thấy vì sao cần tách.

*Chứng minh cho biết hình dạng, phép đo cho biết hằng số.* Theo Định lý 1.4, giao nhảy thắng khi hai danh sách lệch nhau nhiều; lệch bao nhiêu thì bắt đầu thắng phụ thuộc vào giá của một lần đoán nhầm nhánh rẽ, và chỉ phép đo mới trả lời được: từ 8 tới 16 lần trên máy này.

*Trường hợp xấu nhất khác xa trường hợp thường gặp.* Có kho mà WAND phải chấm mọi tài liệu. Trên kho thật, nó chỉ chấm trung bình #so(ket-qua("speedup").stages.at("cận theo cửa sổ").scored.mean, le: 0) trong khoảng #so(calc.round(ket-qua("correctness").ranked.bm25.mean_documents_matching / 1000) * 1000, le: 0) tài liệu có ít nhất một từ của truy vấn. Đó là kết quả loại (b); điều đã chứng minh là dù bỏ qua bao nhiêu, câu trả lời vẫn đúng.

*Chất lượng tìm kiếm là loại (b) với các bộ câu hỏi đã thử, loại (c) với người dùng của ứng dụng.* E11 và E13 lấy truy vấn từ chính các bài Wikipedia. E16 dùng câu hỏi do người viết, và cho thấy ViSearch xếp hạng không kém Lucene; nhưng đáp án ở đó có sẵn từ trước, không phải do hai người đọc và chấm từng kết quả như N4 đòi.#if co-nhan [ N4 có nhãn của hai người, đổi lại chỉ có #so(ket-qua("quality").n_topics) truy vấn soạn sẵn.]

#figure(
  caption: [Các khẳng định của báo cáo, xếp theo mức độ chắc chắn.],
  bang(
    columns: (auto, 1fr), align: (left, left),
    dau: ([Loại], [Khẳng định]),
    [(a) Đã chứng minh], [Định lý 1.1–1.4, 3.1, 4.1, 5.2, 6.1, 6.2, 8.1; Bổ đề 1.4a, 5.1, 8.3; Mệnh đề 1.5, 2.1, 2.2, 3.2–3.5, 4.2–4.4, 5.3, 5.4, 7.1, 7.2, 8.2, 8.4. Phần tính đúng của T1–T6 và của phần mở rộng được Lean 4 kiểm lại (@lean). Chúng đúng với mọi kho và mọi truy vấn.],
    [(b) Kết quả tính toán], [Mọi con số về thời gian, dung lượng, số tài liệu phải chấm, tỷ lệ trùng vét cạn, độ phủ và nDCG\@10 ở @thuc-nghiem. Chúng đúng với kho, bộ truy vấn và máy đã nêu.],
    [(c) Nhận định cần kiểm chứng], [WAND bỏ được phần lớn tài liệu trên truy vấn của người dùng thật; cộng điểm tên bài làm thứ hạng tốt hơn với họ; các ngưỡng 16 (nhảy), 16 (cửa sổ) và 32 (số cửa sổ xét trước) chọn trên một máy vẫn hợp lý trên máy khác.],
  ),
) <bang-m5>

== Hạn chế

- *Tìm theo từ, không theo nghĩa.* Truy vấn "xe hơi" không ra bài chỉ viết "ô tô", và E17 cho thấy vectơ dựng từ chính kho chưa đủ tốt để sửa điều đó.
- *Bỏ dấu làm tăng nhầm lẫn.* Truy vấn không dấu ngắn khớp nhiều chữ khác nghĩa; xếp hạng giảm bớt nhưng không khử hết.
- *Chịu lỗi hai chữ với từ ngắn* trả về hàng nghìn biến thể, nên vừa chậm vừa nhiễu; xếp hạng chỉ dùng 64 biến thể gần nhất, và giao diện nói rõ điều đó.
- *Lean không chứng minh mã đang chạy*, chỉ chứng minh mô hình của nó. Khoảng cách giữa hai bên được thu hẹp bằng phép đối chiếu ngẫu nhiên, không khép lại hoàn toàn.
- *Chưa thử hết môi trường.* Tệp thử phần lớn do chương trình tạo ra, còn ít tệp thật từ Word và máy quét. iPhone mới thử trên máy giả lập; khả năng tiếp cận mới kiểm bằng công cụ, chưa có người dùng trình đọc màn hình nào thử.

== Rủi ro khi áp dụng thực tế

#figure(
  caption: [Những rủi ro khi đưa vào dùng thật và cách giảm.],
  bang(
    columns: (1fr, 1.3fr, 1.6fr), align: (left, left, left),
    dau: ([Rủi ro], [Vì sao xảy ra], [Cách giảm]),
    ["Không thấy" bị hiểu là "không có"], [Tài liệu là ảnh quét, hoặc dùng từ đồng nghĩa], [Tệp không có lớp chữ được báo ngay khi nạp; kết quả rỗng kèm gợi ý cách tìm khác],
    [Lộ tài liệu nội bộ], [Mở cổng mạng khi ứng dụng chưa có đăng nhập], [Mặc định chỉ máy cục bộ truy cập được; dùng chung thì đặt sau một cổng có đăng nhập],
    [Mất kho], [Hỏng đĩa; ở bản trực tuyến là xóa dữ liệu duyệt web], [Sao lưu một thư mục là đủ, chỉ mục dựng lại được],
    [Kho lớn gấp nhiều lần kho đã đo], [Boole chậm theo độ dài danh sách, cây BK lớn theo từ điển], [Đo lại bằng `run_all.py` trước khi dùng; chia kho theo chủ đề],
  ),
) <bang-rui-ro>
