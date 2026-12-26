# Hướng dẫn gán nhãn cho hai người (yêu cầu N4)

Đề tài yêu cầu ít nhất 50 truy vấn được **hai người gán nhãn độc lập**, báo cáo hệ số kappa, và nDCG@10 không thấp hơn Lucene
quá 0,02. Phần này không ai làm thay được: nhãn do máy hoặc do một người tự làm hai lần đều không có giá trị. Mọi thứ khác đã
chuẩn bị xong: 60 truy vấn, danh sách tài liệu cần gán, kết quả của Lucene, trang gán nhãn và tập lệnh tính toán. Hai người chỉ
cần mở [trang Đánh giá](https://sangdicodedao.github.io/DeTaiToanRoiRac/#/danh-gia), không phải cài gì.

## Khối lượng

60 truy vấn, mỗi truy vấn khoảng 20 tài liệu, tổng cộng 1 178 nhãn cho mỗi người. Mỗi nhãn mất 10 đến 20 giây (đọc tên bài và
đoạn trích là đủ với đa số), nên mỗi người cần khoảng 3 đến 6 giờ. Nên chia thành nhiều buổi, mỗi buổi 10 truy vấn. Nhãn được
lưu ngay khi bấm; đóng máy lúc nào cũng được.

Đề tài chỉ cần 50 truy vấn. Muốn làm vừa đủ thì cả hai cùng gán 50 truy vấn đầu danh sách: tập lệnh chỉ tính những truy vấn có
nhãn của cả hai người. Truy vấn nào cả hai cùng thấy không rõ nghĩa thì có thể bỏ, nhưng phải bỏ **trước** khi gán, không phải
sau khi đã xem kết quả.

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
nhãn**. Mỗi người làm trên máy của mình, điện thoại cũng được, và luôn ghi đúng một tên. Truy vấn và danh sách cần gán ở đây
trùng khít với bản cài trên máy, đủ 1 178 tài liệu.

**2. Gán nhãn.** Bấm một trong ba mức, hoặc chọn tài liệu rồi gõ phím `0`, `1`, `2`; trang tự chuyển sang tài liệu kế tiếp. Gán
đủ thì bấm **Truy vấn kế tiếp**. Truy vấn bỏ dở không bị quên: lần sau, nút **Bắt đầu gán nhãn** mở lại nó trước.

Nhãn nằm trong trình duyệt đang dùng, không gửi đi đâu. Vì vậy hãy làm từ đầu tới cuối trên cùng một trình duyệt, không dùng cửa
sổ ẩn danh, và không xóa dữ liệu duyệt web khi chưa tải bảng nhãn về. Safari còn có thể tự xóa dữ liệu của một trang lâu không mở.

**3. Tải nhãn.** Cuối mỗi buổi, vào trang Đánh giá, bấm **Tải bảng nhãn (CSV)**. Tệp mới nhất chứa mọi nhãn từ đầu, nên chỉ cần
giữ tệp đó. Khi trang ghi "đã gán đủ các truy vấn" thì đó là bản cuối.

**4. Ghép hai bảng.** Đổi tên cho khác nhau, ví dụ `judgments-an.csv` và `judgments-binh.csv`, rồi đặt cả hai vào
`experiments/queries/`. Tập lệnh đọc mọi tệp CSV có chữ `judgments` trong tên, nên mỗi người chỉ để lại một tệp.

**5. Tính kết quả và dựng lại báo cáo** trên máy có kho 100 000 bài (README ghi cách tải kho và cài các gói cần thêm):

```
python experiments/quality.py report
python docs/build.py
```

Tập lệnh in ra kappa, Precision@10, MAP, nDCG@10 của từng hệ thống, và hiệu nDCG@10 so với Lucene kèm khoảng tin cậy 95%. Ai còn
sót tài liệu nào thì nó cũng nói ra. Báo cáo tự điền các con số này vào tóm tắt, chương 6, chương 8 và phụ lục, thay cho những câu
ghi là chưa gán xong. Lệnh thứ hai cần Word hoặc LibreOffice.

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
