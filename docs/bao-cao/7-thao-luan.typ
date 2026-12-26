= Thảo luận <thao-luan>

== Đã chứng minh, đã đo, và mới chỉ là nhận định (M5)

#figure(
  caption: [Các khẳng định của báo cáo, xếp theo mức độ chắc chắn.],
  bang(
    columns: (auto, 1fr), align: (left, left),
    dau: ([Loại], [Khẳng định]),
    [(a) Đã chứng minh], [Định lý 1.1–1.4, 3.1, 4.1, 5.2, 6.1, 6.2; Bổ đề 1.4a, 5.1; Mệnh đề 1.5, 2.1, 2.2, 3.2–3.5, 4.2–4.4, 5.3, 5.4, 7.1, 7.2. Phần cốt lõi của 1.1–1.3, 3.1 và 6.2 được Lean 4 kiểm lại (@lean). Chúng đúng với mọi kho và mọi truy vấn.],
    [(b) Kết quả tính toán], [Mọi con số về thời gian, dung lượng, số tài liệu phải chấm, tỷ lệ trùng vét cạn, độ phủ và nDCG\@10 ở @thuc-nghiem. Chúng đúng với kho, bộ truy vấn và máy đã nêu.],
    [(c) Nhận định cần kiểm chứng], [WAND bỏ được phần lớn tài liệu trên truy vấn của người dùng thật; cộng điểm tên bài làm thứ hạng tốt hơn với họ; các ngưỡng 16 (nhảy), 16 (cửa sổ) và 32 (số cửa sổ xét trước) chọn trên một máy vẫn hợp lý trên máy khác.],
  ),
) <bang-m5>

*Chứng minh cho biết hình dạng, phép đo cho biết hằng số.* Theo Định lý 1.4, giao nhảy thắng khi hai danh sách lệch nhau nhiều; lệch bao nhiêu thì bắt đầu thắng phụ thuộc vào giá của một lần đoán nhầm nhánh rẽ, và chỉ phép đo mới trả lời được: từ 8 tới 16 lần trên máy này. Tương tự, Mệnh đề 4.4 bảo đảm Elias–Fano không vượt cận dưới quá 3 bit; phép đo cho thấy khoảng cách thật nhỏ hơn nhiều.

*Trường hợp xấu nhất khác xa trường hợp thường gặp.* Mệnh đề 5.3 dựng được kho mà WAND phải chấm mọi tài liệu, và không định lý nào ở đây hứa cây BK nhanh hơn quét hết từ điển. Trên kho thật, WAND chỉ chấm trung bình #so(ket-qua("speedup").stages.at("cận theo cửa sổ").scored.mean, le: 0) tài liệu trong khoảng #so(calc.round(ket-qua("correctness").ranked.bm25.mean_documents_matching / 1000) * 1000, le: 0) tài liệu có chứa ít nhất một từ của truy vấn. Đó là kết quả loại (b). Phần được chứng minh là dù bỏ qua bao nhiêu tài liệu, câu trả lời vẫn đúng.

*Chất lượng tìm kiếm là loại (b) với truy vấn tự sinh, loại (c) với người dùng thật.* E11 và E13 lấy truy vấn từ chính các bài Wikipedia. Người dùng thật hỏi mơ hồ hơn và chấp nhận nhiều câu trả lời, nên chỉ nhãn của người (N4) mới cho phép nói rộng hơn.

== Hạn chế

- *Tìm theo từ, không theo nghĩa.* Truy vấn "xe hơi" không ra bài chỉ viết "ô tô".
- *Bỏ dấu làm tăng nhầm lẫn.* Truy vấn không dấu ngắn khớp nhiều chữ khác nghĩa. Xếp hạng giảm bớt nhưng không khử hết.
- *Chịu lỗi hai chữ với từ ngắn* trả về hàng nghìn biến thể, nên vừa chậm vừa nhiễu. Xếp hạng chỉ dùng 64 biến thể gần nhất, và giao diện nói rõ điều đó.
- *Lean không chứng minh mã đang chạy*, chỉ chứng minh mô hình của nó. Khoảng cách giữa hai bên được thu hẹp bằng phép đối chiếu ngẫu nhiên, không khép lại hoàn toàn.
- *Chưa thử hết môi trường.* Tệp thử phần lớn do chương trình tạo ra, chưa có nhiều tệp thật từ Word và máy quét. iPhone mới được thử trên máy giả lập, trình đọc màn hình mới được kiểm qua cấu trúc trang.

== Rủi ro khi áp dụng thực tế

#figure(
  caption: [Những rủi ro khi đưa vào dùng thật và cách giảm.],
  bang(
    columns: (1fr, 1.25fr, 1.45fr), align: (left, left, left),
    dau: ([Rủi ro], [Vì sao xảy ra], [Cách giảm]),
    ["Không thấy" bị hiểu là "không có"], [Tài liệu là ảnh quét, hoặc dùng từ đồng nghĩa], [Tệp không có lớp chữ được báo ngay khi nạp; kết quả rỗng kèm gợi ý cách tìm khác],
    [Lộ tài liệu nội bộ], [Mở cổng mạng cho nhiều người trong khi ứng dụng chưa có đăng nhập], [Mặc định chỉ máy cục bộ truy cập được, muốn mở phải khai từng tên máy; dùng chung thì đặt sau một cổng có đăng nhập],
    [Mất kho], [Hỏng đĩa; với bản trực tuyến là xóa dữ liệu duyệt web], [Sao lưu một thư mục là đủ, chỉ mục dựng lại được; kho cần giữ lâu thì dùng bản cài],
    [Thứ hạng lệch], [Tên tệp vô nghĩa ("scan0012") hoặc cố ý đặt tên để được cộng điểm], [Mục "Vì sao" ghi riêng phần điểm của tên bài],
    [Kho lớn gấp nhiều lần kho đã đo], [Thời gian Boole tăng theo độ dài danh sách, cây BK chiếm bộ nhớ theo cỡ từ điển], [Đo lại bằng `run_all.py` trước khi dùng; chia kho theo chủ đề],
  ),
) <bang-rui-ro>
