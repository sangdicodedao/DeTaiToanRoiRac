#let tre = ket-qua("latency")
#let hoi = ket-qua("questions").sets

= Kết luận và hướng phát triển <ket-luan>

Đề tài đặt ra ba câu hỏi. Biểu diễn hàng trăm nghìn tập hợp thế nào cho gọn, tính biểu thức trên chúng thế nào cho nhanh, và làm sao biết cách nhanh vẫn đúng? Chỉ mục ngược nén bằng Elias–Fano trả lời câu đầu. Với câu thứ hai, ViSearch có bộ tối ưu truy vấn dựa trên luật De Morgan, phép tìm $k$ kết quả tốt nhất có cắt tỉa, cây BK trên một metric dành cho dấu tiếng Việt, và chỉ mục FM để tìm theo mẫu. Còn câu thứ ba là việc của chứng minh. Thành phần nào cũng có định lý về tính đúng, phân tích độ phức tạp và kiểm thử nối định lý với mã nguồn. Lean 4 kiểm lại phần tính đúng.

Trên 100.000 văn bản, truy vấn Boole có trung vị #so(tre.library.at("Boole, 10 kết quả đầu").median, le: 1) ms, tìm mười kết quả tốt nhất #so(tre.library.at("xếp hạng BM25").median, le: 1) ms. Chỉ mục nhỏ hơn của Lucene, và mọi câu trả lời được đối chứng đều trùng với vét cạn. Trên #so(hoi.XQuAD.questions + hoi.MKQA.questions) câu hỏi do người viết, thứ hạng không kém Lucene, và trùng hệt Lucene khi làm tròn độ dài như nó. #if co-nhan [
  #let cl = ket-qua("quality")
  Trên #so(cl.n_topics) truy vấn có nhãn của hai người (kappa #kappa-nguoi(cl)), nDCG\@10 trừ của Lucene là #so(cl.ndcg_minus_lucene.mean, le: 3).
] else [Việc còn thiếu là nhãn của hai người. Chưa gán xong thì chưa thể so nDCG\@10 với Lucene trên nhu cầu thật.]

Nếu làm tiếp, việc đáng làm trước là tìm theo nghĩa. Vectơ dựng từ chính kho chưa đủ tốt (E17), nên bước tiếp theo là vectơ câu của một mô hình ngôn ngữ đã huấn luyện trên tiếng Việt, và đồ thị HNSW khi kho lớn tới mức không quét hết được. Chỉ mục FM hiện chỉ lập trên từ điển. Lập trên toàn văn thì tìm được cả ký hiệu và công thức, đổi lại chỉ mục lớn theo số ký tự của kho.

Muốn nhiều người cùng dùng thì phải thêm đăng nhập, phân quyền theo tài liệu, và khi cần thì chia chỉ mục ra nhiều máy. Phép gộp top-$k$ của các phần vẫn đúng vì điểm của mỗi tài liệu không phụ thuộc cách chia, miễn là các thống kê chung được gửi kèm. Về phần chứng minh, việc nên làm tiếp là đưa vào Lean chi phí của WAND, của cây BK và sai số khi cộng số thực.
