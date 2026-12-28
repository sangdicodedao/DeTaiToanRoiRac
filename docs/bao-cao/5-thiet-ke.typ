= Thiết kế và cài đặt phần mềm <thiet-ke>

== Kiến trúc và các thành phần <kien-truc>

Mã nguồn chia ba lớp (@hinh-kien-truc). Dưới cùng là _lõi_, một thư viện độc lập nhận số hiệu và văn bản, trả về danh sách số hiệu có điểm. Nó không biết tới tệp PDF, cơ sở dữ liệu hay web, nên kiểm thử và đo tốc độ được mà không cần chạy máy chủ. Lớp _dịch vụ_ đọc tệp, giữ kho và mở cổng REST. Lớp _giao diện_ chỉ nói chuyện với dịch vụ qua các cổng ấy. Ca kiểm thử `test_layers.py` bảo đảm không tệp nào của lõi nhập gì từ hai lớp trên hoặc từ thư viện ngoài NumPy và Numba.

Một lượt tìm đi qua hầu hết các mô-đun trong hình. `app` nhận truy vấn và lấy _ảnh chụp_ hiện tại của chỉ mục. Đó là một đối tượng bất biến, nên lượt tìm luôn thấy đúng một phiên bản của kho dù có người đang thêm tài liệu. `query` phân tích cú pháp, rồi `resolver` đổi mỗi lá thành tập biến thể và danh sách của nó. Truy vấn có toán tử thì `optimizer` và `evaluator` tính tập kết quả. Truy vấn thường thì `ranking` chạy WAND, còn `titles` cộng điểm thưởng tên bài. Sau cùng `snippet` chọn đoạn trích cho mười kết quả, và `app` trả về JSON gồm kết quả, cây truy vấn và điểm của từng từ.

#hinh("kien-truc", [Các thành phần của ViSearch. Mũi tên chỉ chiều gọi hoặc chiều đọc ghi.]) <hinh-kien-truc>

== Mô hình dữ liệu

Tài liệu, truy vấn đánh giá và nhãn nằm trong một tệp SQLite, còn chỉ mục nằm trong các tệp riêng bên cạnh (@bang-du-lieu). Bảng `documents` là nguồn sự thật, chỉ mục luôn dựng lại được từ đó.

Máy có thể tắt đúng lúc đang ghi, khiến hai bên lệch nhau. Mọi thay đổi vì vậy theo một thứ tự cố định là ghi cơ sở dữ liệu, cập nhật chỉ mục trong bộ nhớ, rồi lưu chỉ mục. Khi lưu, đoạn mới được ghi ra tệp riêng, tệp kê khai được thay bằng một phép đổi tên nguyên tử, sau cùng mới xóa đoạn cũ. Máy tắt ở bước nào thì trên đĩa cũng còn một bộ đầy đủ. Lúc mở lại, chương trình so tập số hiệu của hai bên và chỉ bù phần chênh lệch. Chỉ mục hỏng, khác phiên bản hoặc thuộc kho khác thì được dựng lại.

Chỉ một luồng được ghi tại một thời điểm, và một khóa của hệ điều hành ngăn hai tiến trình cùng mở một kho. Người đọc không phải chờ khóa nào vì họ dùng ảnh chụp.

#figure(
  caption: [Dữ liệu trên đĩa. Bốn bảng đầu nằm trong một tệp SQLite.],
  bang(
    columns: (auto, 1.35fr, 1fr), align: (left, left, left),
    dau: ([Nơi lưu], [Các trường], [Ràng buộc]),
    [`documents`], [`id`, `title`, `source`, `added_at`, `sha256`, `text`], [`id` không dùng lại; `sha256` duy nhất nên không nạp trùng],
    [`topics`], [`id`, `query`, `description`], [`query` duy nhất],
    [`judgments`], [`topic_id`, `doc_id`, `annotator`, `grade`, `judged_at`], [Khóa là ba trường đầu; `grade` từ 0 tới 2],
    [`store`], [`identity`], [Để nhận ra chỉ mục của kho khác],
    vach[`index/`, `titles/`], [Tệp kê khai; mỗi đoạn một tệp gồm từ điển, ba dãy Elias–Fano của từng từ, bảng cận theo cửa sổ và độ dài tài liệu], [Tệp đoạn không bao giờ bị sửa; có mã kiểm],
  ),
) <bang-du-lieu>

== Giao diện lập trình (API)

Trang web không có đường riêng nào tới dữ liệu. Nó dùng đúng các cổng REST mà @bang-api tóm tắt, nên việc gì làm được trên trang web thì chương trình khác cũng gọi được.

#figure(
  caption: [Các cổng REST. Mô tả đầy đủ theo chuẩn OpenAPI ở `/openapi.json`.],
  bang(
    columns: (auto, 1fr), align: (left, left),
    dau: ([Cổng], [Việc]),
    [`GET /api/search`], [Tham số `q`, `mode`, `model`, `fold`, `delta`, `page`, `size`],
    [`GET /api/suggest`, `/api/titles`], [Gợi ý câu đúng chính tả; gợi ý tên tài liệu],
    [`GET /api/documents`, `/api/documents/{id}`], [Danh sách, lọc theo tên; toàn văn kèm chỗ khớp],
    [`POST /api/documents`], [Nạp tối đa 50 tệp, mỗi tệp tối đa 50 MB],
    [`DELETE /api/documents/{id}`], [Xóa một tài liệu],
    [`GET /api/stats`, `POST /api/compact`], [Dung lượng, thời gian truy vấn; gộp các đoạn],
    [`/api/topics`, `…/pool`, `…/judgments`], [Truy vấn đánh giá; tài liệu cần gán nhãn; ghi nhãn],
    [`GET /api/evaluation`, `/api/judgments.csv`], [Precision\@k, MAP, nDCG\@k, kappa; bảng nhãn],
  ),
) <bang-api>

Cổng nào cũng kiểm tra kiểu và khoảng giá trị tham số. Mọi lệnh SQL dùng tham số ràng buộc, nên chữ người dùng gõ không bao giờ lẫn vào câu lệnh. Lỗi luôn trả về JSON kèm một câu tiếng Việt nói giá trị nào sai. Máy chủ chỉ nghe ở máy cục bộ, từ chối yêu cầu có tên máy lạ (chống DNS rebinding) và lệnh ghi từ trang web khác. Chính sách nội dung (CSP) chỉ cho chạy mã của ứng dụng.

== Giao diện người dùng <giao-dien>

Giao diện lấy hai chất liệu của lớp học. Chỗ hỏi và chỗ trình bày cách tính là _bảng_, nền xanh chữ trắng. Tài liệu là _giấy_, nền trắng chữ đen. Màu vàng chỉ dùng cho chỗ khớp, nên thấy vàng là thấy câu trả lời. Trang vừa điện thoại, có chế độ tối, dùng được bằng bàn phím và trình đọc màn hình.

#hinh("tim-boole", [Truy vấn Boole và cây sau khi tối ưu: NOT đã thành phép hiệu, vế ít tài liệu đứng trước.]) <hinh-boole>

Mọi cách tìm dùng chung một ô. Gõ vài từ thì kết quả được xếp hạng, có AND, OR, NOT hoặc ngoặc kép thì thành tìm Boole. Dấu \* thay cho phần chưa nhớ của một từ, như `*egger`, và ứng dụng cho biết mẫu đã khớp những từ nào. Người không quen viết toán tử mở khung "Ghép điều kiện" rồi điền ba ô "Phải có", "Có ít nhất một", "Không được có". Trong lúc gõ có gợi ý tên bài để mở thẳng.

Người dùng xem được máy đã tính thế nào. @hinh-boole vẽ cây người dùng viết hoặc cây đã tối ưu, kèm từng bước tính với thuật toán đã chọn và thời gian. Mỗi kết quả có mục "Vì sao" ghi từng từ xuất hiện mấy lần, có trong mấy bài và góp mấy điểm (@hinh-tim, trái), cộng lại đúng bằng điểm xếp hạng.

Với câu hỏi không dấu, ứng dụng nói rõ nó đã tìm những chữ có dấu nào. Gặp chữ gõ nhầm, dòng "Có phải bạn muốn tìm" đề nghị câu đúng (@hinh-tim, phải) chứ không tự ý sửa câu của người dùng.

Bấm vào một kết quả thì toàn văn mở ra ở chỗ khớp đầu tiên, có nút tới chỗ khớp trước và sau. Tệp kéo thả vào, nạp xong là tìm được ngay. Khi gán nhãn, mỗi người chỉ thấy nhãn của mình, tài liệu được xáo trộn và không ghi hệ thống nào tìm ra (@hinh-kho, trái). Trang Quản trị cho biết dung lượng từng phần của chỉ mục (@hinh-kho, phải) và phân bố thời gian truy vấn.

#hai-hinh("tim-khong-dau", "tim-go-sai", [Trái: gõ không dấu, mở mục giải thích điểm. Phải: gõ nhầm một chữ, có câu gợi ý.]) <hinh-tim>

#hai-hinh("gan-nhan", "quan-tri", [Trái: gán nhãn cho một truy vấn. Phải: dung lượng từng phần của chỉ mục.]) <hinh-kho>

Tệp thật thường không sạch như tệp thử. Gặp dữ liệu sai, ứng dụng nói rõ chuyện gì xảy ra và nên làm gì, và một tệp hỏng không kéo theo tệp khác (@bang-dau-vao-sai).

#figure(
  caption: [Cách ứng dụng trả lời dữ liệu sai (R6). Mỗi dòng có kiểm thử tự động.],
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

== Cài đặt lõi <cai-dat>

Mục này nói về những gì mã nguồn phải thêm vào thuật toán để chạy đúng và nhanh trên máy thật. Lời giải thích theo từng hàm nằm ở `docs/giai-thich-ma.md`.

Trước hết phải đọc cho đúng chữ. Hàm $kappa$ cần biết cấu tạo âm tiết mới đặt lại được dấu thanh, nên nó tách âm đầu, cụm nguyên âm và âm cuối rồi áp dụng quy tắc chính tả. Âm đầu "qu" và "gi" phải xét riêng. Chữ u của "quý" thuộc âm đầu nên dấu nằm ở y, chữ i của "già" cũng vậy, nhưng trong "gìn" thì i là nguyên âm nên mang dấu. Tệp thật còn có dấu lưu thành ký tự rời (từ macOS), chữ Ð của tiếng Iceland gõ thay cho Đ, và gạch nối mềm cắt đôi âm tiết trong PDF. Lõi đưa hết về một dạng.

Để dựng một đoạn, lõi đưa các lần xuất hiện (từ, tài liệu, vị trí) về đúng nhóm bằng _sắp xếp đếm_. Kho được quét một lượt theo thứ tự tài liệu và vị trí, nên trong từng nhóm dữ liệu tự tăng dần, đúng dạng mà Elias–Fano cần. Thời gian là $O(n + abs(T) log abs(T))$ với $n$ là số âm tiết.

Chỗ tốn thời gian nhất là vòng lặp đọc số từ dữ liệu nén, vì mỗi truy vấn đọc hàng trăm nghìn số. Một số có thể nằm vắt qua hai từ máy 64 bit, và cách viết tự nhiên là kiểm tra rồi mới đọc từ thứ hai. Viết như vậy thì giải nén danh sách của "đại" lâu gấp sáu lần danh sách của "của", dù nó chỉ dài bằng một phần ba. Mã trung gian do Numba sinh ra cho thấy nguyên nhân. Nhánh rẽ khiến trình biên dịch giữ lại bộ đếm số nơi đang tham chiếu tới mảng, và mỗi lần đếm là một lệnh khóa. Bản hiện tại luôn đọc cả hai từ máy, không rẽ nhánh (E7). Các vòng lặp này còn nhả khóa toàn cục của trình thông dịch, nên nhiều truy vấn chạy song song thật sự.

Đoạn trích dưới mỗi kết quả dài 45 âm tiết, lấy ở chỗ có nhiều từ khóa khác nhau nhất. Nhiều chỗ ngang nhau thì ưu tiên chỗ các từ khóa nối liền nhau đúng thứ tự gõ, rồi tới chỗ sớm nhất. Chỉ cần xét cửa sổ có mép phải là một chỗ khớp, vì dời một cửa sổ sang trái tới chỗ khớp cuối cùng bên trong thì không mất chỗ khớp nào. Với $h$ chỗ khớp và $m$ từ khóa, thời gian là $O(abs(d) + h log h + h m)$.

Câu gợi ý khó hơn, vì từ điển không đủ để kết luận người dùng gõ nhầm. Kho lớn chứa sẵn đủ loại lỗi gõ, và sai dấu thường cho ra một từ có nghĩa khác, như "chiên tranh". Lõi lấy ngữ cảnh làm bằng chứng. Gọi $e(x)$ là số tài liệu trong đó $x$ đứng ngay cạnh từ trước hoặc từ sau của nó trong truy vấn. Từ có $e(x) >= 30$ được coi là gõ đúng. Nếu không, biến thể $y$ chỉ được đề nghị khi $e(y)$ gấp ít nhất 30 lần (khác dấu thanh) hoặc 300 lần (khác một chữ) so với $e(x) + 1$. Các ngưỡng này được chọn trên một bộ câu và kiểm trên bộ câu khác (E12).

Cả câu được sửa hết lượt này tới lượt khác cho tới khi đứng yên, nên "dicj" sai hai chỗ vẫn thành "dich" rồi thành "dịch". Quá trình ấy luôn dừng, vì mỗi lần thay thì hoặc số từ không có trong kho giảm đi, hoặc tổng bằng chứng của cả câu tăng lên.

== Bản trực tuyến <ban-truc-tuyen>

Bản ở #link("https://sangdicodedao.github.io/DeTaiToanRoiRac/") không có máy chủ. Cả ba lớp chạy trong trình duyệt, bằng cùng mã nguồn với bản cài trên máy. Lõi và dịch vụ chạy trên Python biên dịch sang WebAssembly (Pyodide), còn 71 vòng lặp nóng được chính Numba và LLVM dịch từ mã Python của lõi sang một tệp WebAssembly 57 KB.

Kho và chỉ mục nặng 332 MB. Không thể bắt người dùng tải hết chừng ấy, nên chúng được cắt thành các tệp tĩnh. Tìm trên dãy nén chỉ đụng tới vài chỗ của nó (Mệnh đề 4.2), nhờ vậy mỗi truy vấn chỉ tải những trang chỉ mục 4 KB và bài viết mà nó cần. Tệp người dùng thêm vào thì ở lại trong trình duyệt.

== Các quyết định kỹ thuật và lý do

Bốn quyết định ở @bang-quyet-dinh ảnh hưởng nhiều nhất tới sản phẩm, và quyết định nào cũng có giá.

#figure(
  caption: [Những quyết định kỹ thuật chính.],
  bang(
    columns: (1fr, 1.7fr, 1.1fr), align: (left, left, left),
    dau: ([Quyết định], [Lý do], [Cái giá]),
    [Lõi viết bằng Python, vòng lặp nóng do Numba @numba dịch ra mã máy], [Cài bằng `pip`, không cần trình biên dịch. Cùng một mã chạy được ở chế độ mã máy, chế độ Python để đo độ phủ, và trong trình duyệt], [Lần chạy đầu chờ biên dịch chừng mười giây],
    [Đơn vị chỉ mục là âm tiết], [Không phụ thuộc bộ tách từ ghép và sai số của nó. Từ ghép tìm bằng cụm từ], [Chỉ mục vị trí chiếm ba phần tư dung lượng],
    [Đoạn bất biến và ảnh chụp], [Đọc không cần khóa, tắt máy giữa chừng không hỏng, chứng minh được Mệnh đề 7.2], [Phải gộp đoạn định kỳ],
    [SQLite là nguồn sự thật], [Chỉ mục hỏng thì dựng lại được, không mất tài liệu], [Văn bản lưu hai lần: trong kho và trong chỉ mục],
  ),
) <bang-quyet-dinh>
