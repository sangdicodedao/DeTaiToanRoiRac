= Thiết kế và cài đặt phần mềm <thiet-ke>

== Kiến trúc và các thành phần <kien-truc>

Mã nguồn chia ba lớp (@hinh-kien-truc). _Lõi_ là một thư viện độc lập: nhận số hiệu và văn bản, trả về danh sách số hiệu có điểm, không biết tới tệp PDF, cơ sở dữ liệu hay web. Nhờ vậy nó được kiểm thử, đo tốc độ và so với Lucene mà không cần chạy máy chủ. _Dịch vụ_ đọc tệp, giữ kho và mở cổng REST. _Giao diện_ chỉ nói chuyện với dịch vụ qua REST. Ca kiểm thử `test_layers.py` bảo đảm không tệp nào của lõi nhập gì từ hai lớp trên hoặc từ thư viện ngoài NumPy và Numba.

#hinh("kien-truc", [Các thành phần của ViSearch. Mũi tên chỉ chiều gọi hoặc chiều đọc ghi; lớp dưới không biết gì về lớp trên.]) <hinh-kien-truc>

Một lượt tìm đi qua các thành phần theo thứ tự sau. `app` nhận truy vấn và lấy _ảnh chụp_ hiện tại của chỉ mục, một đối tượng bất biến, nên lượt tìm luôn thấy đúng một phiên bản của kho dù có người đang thêm tài liệu. `query` phân tích cú pháp. `resolver` đổi mỗi lá thành tập biến thể và danh sách của nó. Truy vấn có toán tử thì `optimizer` và `evaluator` tính tập kết quả, truy vấn thường thì `ranking` chạy WAND; `titles` cộng điểm thưởng tên bài. Với mười tài liệu của trang kết quả, `snippet` chọn đoạn trích và chỗ tô sáng từ chỉ mục vị trí. `app` trả JSON gồm kết quả, cây truy vấn, phần điểm của từng từ và thời gian đã dùng.

== Mô hình dữ liệu

Tài liệu, truy vấn đánh giá và nhãn nằm trong một tệp SQLite, chỉ mục nằm trong các tệp riêng bên cạnh (@bang-du-lieu). Bảng `documents` là nguồn sự thật; chỉ mục luôn dựng lại được từ đó. Mọi thay đổi theo một thứ tự cố định: ghi cơ sở dữ liệu, cập nhật chỉ mục trong bộ nhớ, rồi lưu chỉ mục. Khi lưu, đoạn mới được ghi ra tệp riêng, sau đó tệp kê khai được thay bằng một phép đổi tên nguyên tử, cuối cùng mới xóa đoạn cũ. Máy tắt ở bước nào thì trên đĩa cũng còn một bộ đầy đủ. Nạp nhiều tệp một lượt thì chỉ mục được lưu một lần sau cùng, vì mỗi lần lưu phải chờ đĩa ghi xong. Lúc mở lại, chương trình so tập số hiệu của hai bên và chỉ bù phần chênh lệch; chỉ mục hỏng, khác phiên bản hoặc thuộc kho khác thì được dựng lại. Chỉ một luồng được ghi tại một thời điểm, và một khóa của hệ điều hành ngăn hai tiến trình cùng mở một kho. Người đọc không phải chờ khóa nào vì họ dùng ảnh chụp.

#figure(
  caption: [Dữ liệu trên đĩa. Bốn bảng đầu nằm trong một tệp SQLite.],
  bang(
    columns: (auto, 1.35fr, 1fr), align: (left, left, left),
    dau: ([Nơi lưu], [Các trường], [Ràng buộc]),
    [`documents`], [`id`, `title`, `source`, `added_at`, `sha256`, `text`], [`id` không dùng lại; `sha256` duy nhất nên không nạp trùng],
    [`topics`], [`id`, `query`, `description`], [`query` duy nhất],
    [`judgments`], [`topic_id`, `doc_id`, `annotator`, `grade`, `judged_at`], [Khóa là ba trường đầu; `grade` từ 0 tới 2],
    [`store`], [`identity`], [Mã nhận dạng để không ghép nhầm chỉ mục của kho khác],
    vach[`index/`, `titles/`], [Tệp kê khai; mỗi đoạn một tệp gồm từ điển, ba dãy Elias–Fano của từng từ, bảng cận theo cửa sổ và độ dài tài liệu], [Tệp đoạn không bao giờ bị sửa; có mã kiểm],
  ),
) <bang-du-lieu>

== Giao diện lập trình (API)

#figure(
  caption: [Các cổng REST. Mô tả đầy đủ theo chuẩn OpenAPI ở `/openapi.json`.],
  bang(
    columns: (auto, 1fr), align: (left, left),
    dau: ([Cổng], [Việc]),
    [`GET /api/search`], [Tìm. Tham số: `q`, `mode`, `model` (BM25, TF-IDF), `fold`, `delta` (0–2), `page`, `size`],
    [`GET /api/suggest`, `/api/titles`], [Gợi ý câu đúng chính tả; gợi ý tên tài liệu trong lúc gõ],
    [`GET /api/documents`, `/api/documents/{id}`], [Danh sách tài liệu, lọc theo tên; toàn văn kèm chỗ khớp],
    [`POST /api/documents`], [Nạp tối đa 50 tệp, mỗi tệp tối đa 50 MB; trả kết quả riêng cho từng tệp],
    [`DELETE /api/documents/{id}`], [Xóa một tài liệu],
    [`GET /api/stats`, `POST /api/compact`], [Dung lượng, thời gian truy vấn; dọn và gộp các đoạn],
    [`/api/topics`, `/api/topics/{id}/pool`, \ `/api/topics/{id}/judgments`], [Truy vấn đánh giá; tài liệu cần gán nhãn; ghi nhãn],
    [`GET /api/evaluation`, `/api/judgments.csv`], [Precision\@k, MAP, nDCG\@k, kappa; tải bảng nhãn],
  ),
) <bang-api>

Mọi tham số được kiểm kiểu và khoảng giá trị ở cổng, và mọi lệnh SQL dùng tham số ràng buộc. Lỗi luôn trả về JSON kèm một câu tiếng Việt nói giá trị nào sai. Máy chủ chỉ nghe ở máy cục bộ, từ chối yêu cầu có tên máy lạ (chống DNS rebinding) và lệnh ghi đến từ trang web khác; chính sách nội dung (CSP) chỉ cho chạy mã của chính ứng dụng.

== Giao diện người dùng <giao-dien>

Giao diện dựa trên hai chất liệu của lớp học. Chỗ hỏi và chỗ máy trình bày cách tính là _bảng_, nền xanh chữ trắng; tài liệu nằm trên _giấy_, nền trắng chữ đen. Màu vàng chỉ có một việc là chỉ ra chỗ khớp, nên mắt thấy vàng là thấy câu trả lời. Không có hình trang trí hay bóng đổ. Trang co lại vừa điện thoại, dùng được bằng bàn phím và trình đọc màn hình, và theo chế độ tối của máy.

#hinh("tim-boole", [Truy vấn Boole trên kho 100.000 bài. Bên phải là cây sau khi tối ưu: NOT đã thành phép hiệu, vế ít tài liệu đứng trước, mỗi nút ghi số tài liệu.]) <hinh-boole>

*Một ô cho mọi cách tìm.* Gõ vài từ thì kết quả được xếp hạng; có AND, OR, NOT hoặc ngoặc kép thì ứng dụng chuyển sang tìm Boole. Người không quen viết toán tử mở khung "Ghép điều kiện" và điền ba ô "Phải có", "Có ít nhất một", "Không được có"; truy vấn được viết dần vào ô tìm. Đang gõ thì có gợi ý tên tài liệu để mở thẳng.

*Thấy được cách tính.* @hinh-boole vẽ cây người dùng viết hoặc cây đã tối ưu, kèm từng bước tính với thuật toán đã chọn và thời gian. Mỗi kết quả có mục "Vì sao" ghi từng từ xuất hiện mấy lần, có trong bao nhiêu bài và góp bao nhiêu điểm (@hinh-tim, trái); tổng các dòng đúng bằng điểm xếp hạng.

*Gõ không dấu, gõ nhầm.* Ứng dụng nói rõ nó đã tìm thay những chữ có dấu nào. Khi có chữ gõ nhầm, dòng "Có phải bạn muốn tìm" đề nghị câu đúng (@hinh-tim, phải), còn câu của người dùng không bao giờ bị tự ý thay đổi.

*Đọc, nạp, đánh giá, quản trị.* Bấm vào kết quả thì toàn văn mở ra ở chỗ khớp đầu tiên, có nút tới chỗ khớp trước và sau. Tệp được chọn hoặc kéo thả nhiều cái một lúc, nạp xong là tìm được ngay. Khi gán nhãn, mỗi người chỉ thấy nhãn của mình, tài liệu được xáo trộn và không ghi hệ thống nào tìm ra (@hinh-kho, trái). Trang Quản trị cho biết từng phần của chỉ mục chiếm bao nhiêu so với khi không nén (@hinh-kho, phải) và phân bố thời gian truy vấn.

*Khi dữ liệu vào sai (R6).* Ứng dụng nói rõ chuyện gì xảy ra và nên làm gì, và một tệp hỏng không kéo theo tệp khác (@bang-dau-vao-sai).

#figure(
  caption: [Cách ứng dụng trả lời dữ liệu sai. Mỗi dòng có kiểm thử tự động.],
  bang(
    columns: (1fr, 1.15fr), align: (left, left),
    dau: ([Dữ liệu vào], [Ứng dụng trả lời]),
    [PDF là ảnh quét], [Báo không có lớp chữ, khuyên nhận dạng chữ trước],
    [Tệp có mật khẩu, tệp `.doc` đời cũ], [Nêu lý do, chỉ cách bỏ mật khẩu hoặc lưu thành `.docx`],
    [Tệp hỏng, bung ra quá lớn, ảnh đổi đuôi], [Từ chối riêng tệp đó, các tệp còn lại vẫn được nạp],
    [Văn bản gõ bằng phông cũ .VnTime (TCVN3)], [Tự chuyển sang Unicode và báo cho người dùng biết],
    [Truy vấn thiếu ngoặc, thừa toán tử], [Nêu lỗi và bôi đen đúng ký tự sai trong ô nhập],
    [Mất kết nối khi đang nạp nhiều tệp], [Cho biết còn bao nhiêu tệp chưa nạp],
  ),
) <bang-dau-vao-sai>

#hai-hinh("tim-khong-dau", "tim-go-sai", [Trái: gõ không dấu, mở mục giải thích điểm. Phải: gõ nhầm một chữ, có câu gợi ý.]) <hinh-tim>

#hai-hinh("gan-nhan", "quan-tri", [Trái: gán nhãn cho một truy vấn. Phải: dung lượng từng phần của chỉ mục.]) <hinh-kho>

== Cài đặt lõi <cai-dat>

Chứng minh ở @thuat-toan nói về thuật toán. Mục này nói những gì mã nguồn phải thêm để chạy đúng và nhanh trên máy thật; lời giải thích theo từng hàm nằm ở `docs/giai-thich-ma.md`.

*Từ ký tự tới âm tiết.* Hàm $kappa$ phải biết cấu tạo âm tiết để đặt lại dấu thanh: tách âm đầu, cụm nguyên âm và âm cuối, rồi áp dụng quy tắc chính tả. Hai âm đầu "qu" và "gi" được xét riêng vì chữ u và i ở đó không thuộc vần: "quý" nhưng "gìn". Ngoài hai kiểu đặt dấu, lõi còn quy về một dạng các trường hợp gặp trong tệp thật: dấu lưu thành ký tự rời (tệp từ macOS), chữ Ð của tiếng Iceland gõ thay cho Đ, và gạch nối mềm cắt đôi âm tiết trong PDF.

*Dựng một đoạn.* Các lần xuất hiện (từ, tài liệu, vị trí) được đưa về đúng nhóm bằng _sắp xếp đếm_: biết mỗi từ xuất hiện bao nhiêu lần thì biết ngay ô đầu tiên của nhóm nó. Kho được quét một lượt theo thứ tự tài liệu và vị trí, nên trong từng nhóm dữ liệu tự tăng dần, đúng dạng mà Elias–Fano cần. Thời gian là $O(n + abs(T) log abs(T))$ với $n$ là số âm tiết.

*Vòng lặp nóng.* <vong-lap-nong> Mỗi truy vấn đọc hàng trăm nghìn số từ dữ liệu nén. Một số có thể nằm vắt qua hai từ máy 64 bit, và cách viết tự nhiên là kiểm tra rồi mới đọc từ thứ hai. Khi đo, bản viết như vậy giải nén danh sách của "đại" lâu gấp sáu lần danh sách của "của" dù ngắn hơn ba lần. Mã trung gian do Numba sinh ra cho thấy nguyên nhân: nhánh rẽ khiến trình biên dịch không bỏ được các lệnh khóa dùng để đếm tham chiếu tới mảng. Bản hiện tại luôn đọc cả hai từ máy, không rẽ nhánh; mức tăng tốc đo ở E7. Các hạt nhân nhả khóa toàn cục của trình thông dịch nên nhiều truy vấn chạy song song thật sự.

*Đoạn trích.* Đoạn dài 45 âm tiết được chọn sao cho chứa nhiều từ khóa khác nhau nhất, rồi tới nhiều chỗ khớp nhất. Chỉ cần xét các cửa sổ có mép phải trùng với một chỗ khớp: dời một cửa sổ bất kỳ sang trái tới khi mép phải chạm chỗ khớp cuối cùng bên trong thì không mất chỗ khớp nào. Vì vậy chỉ có $h$ cửa sổ với $h$ chỗ khớp.

*Câu gợi ý.* <goi-y> Từ điển không đủ để kết luận người dùng gõ nhầm: kho lớn chứa sẵn đủ loại lỗi gõ, và sai dấu thường cho ra một từ có nghĩa khác, như "chiên tranh". Lõi dùng ngữ cảnh làm bằng chứng. Gọi $e(x)$ là số tài liệu trong đó $x$ đứng ngay cạnh từ trước hoặc từ sau của nó trong truy vấn. Từ có $e(x) >= 30$ được coi là gõ đúng. Nếu không, biến thể $y$ chỉ được đề nghị khi $e(y)$ gấp ít nhất 30 lần (khác dấu thanh) hoặc 300 lần (khác một chữ) so với $e(x) + 1$. Các ngưỡng được chọn trên một bộ câu và kiểm trên bộ câu khác (E12).

== Bản trực tuyến <ban-truc-tuyen>

Bản ở #link("https://sangdicodedao.github.io/DeTaiToanRoiRac/") không có máy chủ: cả ba lớp chạy trong trình duyệt, bằng cùng mã nguồn. Lõi và dịch vụ chạy trên Python biên dịch sang WebAssembly (Pyodide); 61 vòng lặp nóng được chính Numba và LLVM dịch từ mã Python của lõi sang một tệp WebAssembly 49 KB. Kho và chỉ mục, tổng cộng 253 MB, được cắt thành các tệp tĩnh. Nhờ Mệnh đề 4.2, tìm trên dãy nén chỉ đụng tới vài chỗ của nó, nên mỗi truy vấn chỉ tải những trang chỉ mục 4 KB và những bài viết mà nó cần. Tệp người dùng thêm vào nằm trong bộ nhớ của trình duyệt, không gửi đi đâu. Bộ kiểm thử gửi cùng một dãy yêu cầu cho bản này và bản cài trên máy rồi so từng câu trả lời.

== Các quyết định kỹ thuật và lý do

#figure(
  caption: [Những quyết định ảnh hưởng nhiều nhất tới sản phẩm.],
  bang(
    columns: (1fr, 1.7fr, 1.1fr), align: (left, left, left),
    dau: ([Quyết định], [Lý do], [Cái giá]),
    [Lõi viết bằng Python, vòng lặp nóng do Numba @numba dịch ra mã máy], [Cài bằng `pip`, không cần trình biên dịch; cùng một mã chạy được ở chế độ mã máy, chế độ Python để đo độ phủ, và trong trình duyệt], [Lần chạy đầu chờ biên dịch chừng mười giây],
    [Đơn vị chỉ mục là âm tiết], [Không phụ thuộc bộ tách từ ghép và sai số của nó; từ ghép tìm bằng cụm từ], [Chỉ mục vị trí chiếm ba phần tư dung lượng],
    [Đoạn bất biến và ảnh chụp], [Đọc không cần khóa; tắt máy giữa chừng không hỏng; chứng minh được Mệnh đề 7.2], [Phải gộp đoạn định kỳ],
    [Elias–Fano cho cả ba dãy], [Gọn nhất trong ba mã đã đo, tìm được khi còn nén, một bộ mã dùng cho mọi dãy], [Giải nén tuần tự chậm hơn mảng thường],
    [SQLite là nguồn sự thật], [Chỉ mục hỏng thì dựng lại được, không mất tài liệu], [Văn bản lưu hai lần: trong kho và trong chỉ mục],
    [Giao diện Vue không có bước dựng], [Tải mã về là chạy, không cần Node.js], [Khuôn mẫu được dịch trong trình duyệt],
  ),
) <bang-quyet-dinh>
