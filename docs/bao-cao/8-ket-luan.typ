#let tre = ket-qua("latency")
#let lu = ket-qua("lucene")

= Kết luận và hướng phát triển <ket-luan>

Đề tài đặt câu hỏi: biểu diễn hàng trăm nghìn tập hợp thế nào cho gọn, tính biểu thức trên chúng thế nào cho nhanh, và làm sao biết cách nhanh vẫn đúng. ViSearch trả lời bằng một chỉ mục ngược nén Elias–Fano, một bộ tối ưu truy vấn dựa trên luật De Morgan, phép tìm $k$ kết quả tốt nhất có cắt tỉa, và cây BK trên một metric dành cho dấu tiếng Việt. Mỗi thành phần có định lý về tính đúng, có phân tích độ phức tạp, và có kiểm thử nối định lý với mã nguồn.

Trên 100.000 văn bản, truy vấn Boole có trung vị #so(tre.library.at("Boole, 10 kết quả đầu").median, le: 1) ms, tìm mười kết quả tốt nhất #so(tre.library.at("xếp hạng BM25").median, le: 1) ms, chỉ mục nhỏ hơn của Lucene, và mọi câu trả lời được đối chứng đều trùng với vét cạn. Sản phẩm cài bằng một lệnh hoặc dùng ngay trên web. Việc còn thiếu là nhãn đánh giá của hai người: công cụ và danh sách đã sẵn sàng, nhưng chừng nào chưa gán xong thì chưa thể kết luận về nDCG\@10 so với Lucene trên nhu cầu tìm thật.

Các hướng phát triển, theo thứ tự ích lợi dự kiến:

+ *Tìm theo nghĩa.* Trộn điểm BM25 với độ gần của vectơ câu để "xe hơi" ra cả "ô tô". Phần toán cần thêm là tìm láng giềng gần đúng trên đồ thị (HNSW).
+ *Tìm chuỗi con bất kỳ.* Chỉ mục FM cho phép tìm một phần của từ hay một dãy ký tự lẫn ký hiệu, thứ mà chỉ mục theo âm tiết không làm được.
+ *Nhiều người dùng.* Đăng nhập, phân quyền theo tài liệu, và chia chỉ mục ra nhiều máy; phép gộp top-$k$ của các phần vẫn đúng vì điểm của mỗi tài liệu không phụ thuộc cách chia, miễn là các thống kê chung được gửi kèm.
+ *Hình thức hóa thêm.* Đưa giao nhảy và WAND vào Lean, là hai thuật toán hiện chỉ có chứng minh trên giấy và kiểm thử.
