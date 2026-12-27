# Hướng dẫn gán nhãn cho hai người (yêu cầu N4)

Đề tài yêu cầu ít nhất 50 truy vấn được **hai người gán nhãn độc lập**, báo cáo hệ số kappa, và nDCG@10 không thấp hơn Lucene
quá 0,02. Phần này không ai làm thay được: nhãn do máy hoặc do một người tự làm hai lần đều không có giá trị. Mọi thứ khác đã
chuẩn bị xong: 60 truy vấn, danh sách tài liệu cần gán, kết quả của Lucene, trang gán nhãn và tập lệnh tính toán. Hai người chỉ
cần mở [trang Đánh giá](https://sangdicodedao.github.io/DeTaiToanRoiRac/#/danh-gia), không phải cài gì.

## Khối lượng

60 truy vấn, mỗi truy vấn khoảng 11 tài liệu, tổng cộng 651 tài liệu. Mỗi nhãn mất 10 đến 20 giây (đọc tên bài và đoạn trích là
đủ với đa số). Nhãn được lưu ngay khi bấm; đóng máy lúc nào cũng được.

| Cách chia | Mỗi người gán | Thời gian mỗi người |
|---|---|---|
| **Bốn người, hai cặp (nên chọn)** | 30 truy vấn: 314 hoặc 337 nhãn | khoảng 1 đến 2 giờ |
| Hai người, đủ 60 truy vấn | 651 nhãn | khoảng 2 đến 4 giờ |
| Hai người, vừa đủ 50 truy vấn đầu danh sách | 530 nhãn | khoảng 1,5 đến 3 giờ |

**Bốn người thì chia thế này.** Mỗi truy vấn vẫn có nhãn của đúng hai người độc lập, và báo cáo ghi kappa của từng cặp.

- *Cặp thứ nhất* gán 30 truy vấn đầu: bấm **Bắt đầu gán nhãn** rồi làm lần lượt. Dừng khi nút cuối trang ghi "Truy vấn kế tiếp:
  “số nguyên tố”".
- *Cặp thứ hai* gán 30 truy vấn sau: bấm vào truy vấn "số nguyên tố" trong danh sách rồi làm lần lượt. Dừng khi nút cuối trang ghi
  "Truy vấn kế tiếp: “nguyên nhân chiến tranh thế giới thứ nhất”".

Trang Đánh giá vẫn đếm cả phần của cặp kia vào số truy vấn chưa gán, nên con số ấy không về 0. Bảng phân công của báo cáo đang ghi
theo cách này; chia cách khác thì sửa trong `docs/nhom.toml`.

Tập lệnh chỉ tính những truy vấn có nhãn của hai người, và đề tài cần ít nhất 50 truy vấn như vậy. Truy vấn nào cả hai cùng thấy
không rõ nghĩa thì có thể bỏ, nhưng phải bỏ **trước** khi gán, không phải sau khi đã xem kết quả.

## Thang điểm

| Mức | Ý nghĩa | Ví dụ với truy vấn "trồng lúa nước" |
|---|---|---|
| 2. Rất liên quan | Người đang tìm đọc bài này là đủ, hoặc gần đủ | Bài "Lúa nước", có phần kỹ thuật canh tác |
| 1. Có liên quan | Có thông tin đúng chủ đề, nhưng chỉ là một phần nhỏ của bài | Bài về một tỉnh, có một đoạn nói về nghề trồng lúa ở đó |
| 0. Không liên quan | Chỉ trùng chữ, hoặc chỉ nhắc tên | Bài về một ca khúc có chữ "lúa" |

Mỗi truy vấn có một dòng mô tả ngay dưới tên. **Mô tả quyết định**, không phải suy đoán của người gán. Ví dụ mô tả của "nguyên
nhân chiến tranh thế giới thứ nhất" ghi rõ: bài chỉ kể một trận đánh thì không tính.

Phân vân giữa hai mức thì mở bài ra đọc (bấm vào tên bài). Vẫn phân vân thì chọn mức thấp hơn, và giữ quy tắc ấy tới cuối.

## Quy tắc để hai người thật sự độc lập

1. Không hỏi nhau, không xem màn hình của nhau cho tới khi cả hai làm xong. Trang gán nhãn chỉ hiện nhãn của chính người đang gán.
2. Trước khi bắt đầu, làm chung **hai truy vấn thử không nằm trong bộ 60** để hiểu thang điểm giống nhau. Thêm chúng ở cuối trang
   Đánh giá, gán xong thì xóa đi.
3. Danh sách đã được xáo trộn và không ghi tài liệu nào do hệ thống nào tìm ra. Đừng thử tìm lại truy vấn trên trang Tìm kiếm để
   xem thứ hạng trước khi gán.
4. Làm xong rồi thì không sửa nhãn để kappa đẹp hơn. Kappa thấp cũng là một kết quả, và phải được báo cáo đúng như thế.

## Các bước

**1. Mở trang Đánh giá** tại <https://sangdicodedao.github.io/DeTaiToanRoiRac/#/danh-gia>, ghi tên của mình, bấm **Bắt đầu gán
nhãn**. Mỗi người làm trên máy của mình, điện thoại cũng được, và luôn ghi đúng một tên. Nhận link qua Zalo hay Messenger thì mở
nó bằng Chrome hoặc Safari: cửa sổ web nằm trong các ứng dụng ấy có thể không giữ nhãn và không cho tải tệp về. Truy vấn và danh
sách cần gán ở đây trùng khít với bản cài trên máy, đủ 651 tài liệu.

**2. Gán nhãn.** Bấm một trong ba mức, hoặc chọn tài liệu rồi gõ phím `0`, `1`, `2`; trang tự chuyển sang tài liệu kế tiếp. Gán
đủ thì bấm **Truy vấn kế tiếp**. Buổi sau, nút **Bắt đầu gán nhãn** mở lại truy vấn bỏ dở, rồi đi tiếp từ chỗ đã gán tới.

Nhãn nằm trong trình duyệt đang dùng, không gửi đi đâu. Vì vậy hãy làm từ đầu tới cuối trên cùng một trình duyệt, không dùng cửa
sổ ẩn danh, và không xóa dữ liệu duyệt web khi chưa tải bảng nhãn về. Riêng Safari, là lõi của mọi trình duyệt trên iPhone và
iPad, tự xóa dữ liệu của trang nào bảy ngày không được mở, nên ở đó đừng nghỉ lâu giữa chừng.

**3. Tải nhãn.** Cuối mỗi buổi, vào trang Đánh giá, bấm **Tải bảng nhãn (CSV)**. Hãy bấm thử một lần ngay sau truy vấn đầu tiên
để chắc rằng máy mình tải được; trên iPhone, Safari hỏi lại một câu rồi cất tệp vào thư mục Tải về của ứng dụng Tệp. Tệp mới
nhất chứa mọi nhãn từ đầu, nên chỉ cần giữ tệp đó. Khi mọi truy vấn thuộc phần mình đều có nhãn và không truy vấn nào ghi "còn
thiếu" thì đó là bản cuối.

**4. Ghép các bảng.** Đổi tên cho khác nhau, ví dụ `judgments-an.csv` và `judgments-binh.csv`, rồi đặt tất cả vào
`experiments/queries/`. Tập lệnh đọc mọi tệp CSV có chữ `judgments` trong tên, nên mỗi người chỉ để lại tệp mới nhất.

Lỡ mất nhãn trong trình duyệt thì không phải làm lại: mở tệp CSV của buổi trước xem đã gán tới truy vấn nào, chọn truy vấn kế sau
trên trang Đánh giá rồi gán tiếp, và để cả tệp cũ lẫn tệp mới vào thư mục. Tập lệnh gộp chúng lại, và dừng nếu hai tệp trái nhau.

**5. Tính kết quả và dựng lại báo cáo.** Không cần kho 100 000 bài: thứ hạng mà các hệ thống cho từng truy vấn đã ghi sẵn trong
`experiments/queries/`. Máy cần các gói kiểm thử, thực nghiệm (cách cài ghi trong README) và Word hoặc LibreOffice:

```
python experiments/quality.py report
python docs/build.py
```

Tập lệnh in ra kappa, Precision@10, MAP, nDCG@10 của từng hệ thống, và hiệu nDCG@10 so với Lucene kèm khoảng tin cậy 95%. Ai còn
sót tài liệu nào thì nó cũng nói ra. Báo cáo tự điền các con số này vào tóm tắt, chương 6, chương 8 và phụ lục, thay cho những câu
ghi là chưa gán xong.

**6. Đưa lên GitHub** các tệp nhãn, `experiments/results/quality.json` và báo cáo mới bằng một pull request. Một thành viên khác
đọc, rồi ở thẻ Files changed bấm Review changes và chọn Approve (yêu cầu R9; người mở không tự duyệt được). Mọi mục kiểm của CI
đạt thì hợp nhất.

## Gán trên bản cài ở máy

Không có mạng thì chạy `python run.py --data data/viwiki` rồi làm như trên. Lần đầu khởi động mất chừng nửa phút. Người thứ hai có
ba cách:

- *Cùng một máy*: đổi tên ở trang Đánh giá rồi làm.
- *Hai máy cùng mạng*: trên máy có kho, chạy với địa chỉ của máy đó, ví dụ
  `python run.py --data data/viwiki --host 0.0.0.0 --allow-host 192.168.1.20`; người kia mở `http://192.168.1.20:8000`. Chỉ làm
  thế trong mạng tin cậy, vì ứng dụng không có đăng nhập.
- *Hai máy rời nhau*: chép nguyên thư mục `data/viwiki` sang máy kia, rồi ghép hai bảng như ở bước 4. Số hiệu tài liệu của hai bản
  giống nhau nên ghép được.

## Đọc kết quả thế nào

**Kappa** đo mức đồng thuận đã trừ phần trùng nhau do ngẫu nhiên. Theo cách hiểu thông thường, trên 0,6 là khá cao, 0,4 đến 0,6 là
trung bình. Dưới 0,4 thì nên xem lại vài truy vấn lệch nhau nhiều nhất để biết mô tả mơ hồ ở đâu, và ghi điều đó vào báo cáo.

**Hiệu nDCG@10 so với Lucene** là số phải so với −0,02. Hai hệ thống dùng chung công thức BM25, nên khi tắt điểm tên bài thì hiệu
gần bằng 0. Khoảng tin cậy rộng là bình thường với 60 truy vấn: nó nói rằng chừng ấy truy vấn chưa đủ để phân biệt hai hệ thống.

**Tỷ lệ top 10 đã có nhãn** phải là 100% với mọi hệ thống có trong danh sách gán. Thấp hơn nghĩa là chỉ mục hoặc công thức đã đổi
sau khi lập danh sách; khi đó chạy lại `quality.py prepare` rồi gán thêm các tài liệu còn thiếu.
