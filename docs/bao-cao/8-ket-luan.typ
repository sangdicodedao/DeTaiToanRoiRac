#let tre = ket-qua("latency")
#let hoi = ket-qua("questions").sets

= Kết luận và hướng phát triển <ket-luan>

Đề tài đặt câu hỏi: biểu diễn hàng trăm nghìn tập hợp thế nào cho gọn, tính biểu thức trên chúng thế nào cho nhanh, và làm sao biết cách nhanh vẫn đúng. ViSearch trả lời bằng một chỉ mục ngược nén Elias–Fano, một bộ tối ưu truy vấn dựa trên luật De Morgan, phép tìm $k$ kết quả tốt nhất có cắt tỉa, cây BK trên một metric dành cho dấu tiếng Việt, và chỉ mục FM để tìm theo mẫu. Mỗi thành phần có định lý về tính đúng, có phân tích độ phức tạp, và có kiểm thử nối định lý với mã nguồn; mọi bài toán trừ T2 còn được Lean 4 kiểm lại.

Trên 100.000 văn bản, truy vấn Boole có trung vị #so(tre.library.at("Boole, 10 kết quả đầu").median, le: 1) ms, tìm mười kết quả tốt nhất #so(tre.library.at("xếp hạng BM25").median, le: 1) ms, chỉ mục nhỏ hơn của Lucene, và mọi câu trả lời được đối chứng đều trùng với vét cạn. Trên #so(hoi.XQuAD.questions + hoi.MKQA.questions) câu hỏi do người viết, thứ hạng không kém Lucene, và trùng hệt Lucene khi làm tròn độ dài như nó. Sản phẩm cài bằng một lệnh hoặc dùng ngay trên web. #if co-nhan [
  #let cl = ket-qua("quality")
  Trên #so(cl.n_topics) truy vấn có nhãn của hai người, với kappa #so(cl.agreement.first().kappa), nDCG\@10 của ViSearch trừ đi của Lucene là #so(cl.ndcg_minus_lucene.mean, le: 3), khoảng tin cậy 95% từ #so(cl.ndcg_minus_lucene.low, le: 3) tới #so(cl.ndcg_minus_lucene.high, le: 3).
] else [Việc còn thiếu là nhãn đánh giá của hai người: công cụ và danh sách đã sẵn sàng, nhưng chừng nào chưa gán xong thì chưa thể kết luận về nDCG\@10 so với Lucene trên nhu cầu tìm thật.]

Các hướng phát triển, theo thứ tự ích lợi dự kiến:

+ *Tìm theo nghĩa.* E17 cho thấy vectơ dựng từ chính kho lợi cho kiểu câu hỏi này mà hại cho kiểu khác. Bước tiếp theo là vectơ câu của một mô hình ngôn ngữ đã huấn luyện trên tiếng Việt, và đồ thị HNSW khi kho lớn tới mức không quét hết được.
+ *Tìm chuỗi ký tự bất kỳ trong toàn văn.* Chỉ mục FM hiện lập trên từ điển. Lập trên toàn văn thì tìm được cả ký hiệu và công thức, đổi lại chỉ mục lớn theo số ký tự của kho.
+ *Nhiều người dùng.* Đăng nhập, phân quyền theo tài liệu, và chia chỉ mục ra nhiều máy; phép gộp top-$k$ của các phần vẫn đúng vì điểm của mỗi tài liệu không phụ thuộc cách chia, miễn là các thống kê chung được gửi kèm.
+ *Hình thức hóa thêm.* Đưa xâu bit (T2) và chi phí của cả lượt giao nhảy vào Lean, là những phần hiện chỉ có chứng minh trên giấy và kiểm thử.
