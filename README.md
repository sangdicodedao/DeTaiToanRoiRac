# ViSearch

Máy tìm kiếm văn bản tiếng Việt với chỉ mục ngược. Đề tài 04, học phần Toán rời rạc, Trường Đại học Việt Nhật, ĐHQGHN.

Mở ngay trong trình duyệt, không cần cài, tìm trên đủ 100 000 bài Wikipedia tiếng Việt:
<https://sangdicodedao.github.io/DeTaiToanRoiRac/>

![Truy vấn Boole trên kho 100 000 bài, bên phải là cây truy vấn sau khi tối ưu](docs/hinh/tim-boole.png)

- Nạp tệp PDF, DOCX, TXT; thêm hoặc xóa tài liệu là chỉ mục cập nhật ngay.
- Tìm có dấu hoặc không dấu, tìm khi gõ sai một hai chữ, tìm đúng cụm từ, tìm bằng mẫu như `th*ng`; đang gõ thì gợi ý
  tên tài liệu.
- Truy vấn AND, OR, NOT có ngoặc, kèm cây truy vấn và từng bước tính. Không quen viết thì điền vào ba ô "Phải có", "Có ít
  nhất một", "Không được có".
- Xếp hạng BM25 hoặc TF-IDF, có trích đoạn tô sáng và lời giải thích điểm.
- Trang đánh giá chất lượng (Precision@k, MAP, nDCG@k, kappa) và trang quản trị (dung lượng chỉ mục, thời gian truy vấn).
- Dùng được trên điện thoại, bằng bàn phím và bằng trình đọc màn hình; có giao diện tối theo cài đặt của máy.

Mọi thuật toán của đề tài được tự cài đặt trong `visearch/core` và có chứng minh trong báo cáo.

## Chạy

Cần Python 3.12 trở lên.

```
git clone https://github.com/sangdicodedao/DeTaiToanRoiRac.git
cd DeTaiToanRoiRac
python run.py
```

Trên Windows có thể nhấp đúp `run.bat`; trên Ubuntu và Debian cần cài trước gói `python3-venv`. Lần đầu, `run.py` tạo
môi trường riêng trong `.venv` và cài các gói cần thiết nên phải có Internet; các lần sau chạy ngay. Trình duyệt tự mở
`http://127.0.0.1:8000`. Kho còn trống thì vào trang Tài liệu, bấm "Nạp tài liệu mẫu" hoặc thêm tệp của bạn.

Chạy bằng Docker: `docker compose up --build`, rồi mở `http://localhost:8000`.

| Tham số của `run.py` | Ý nghĩa |
|---|---|
| `--data THƯ_MỤC` | nơi chứa kho tài liệu, mặc định `data/kho` |
| `--port SỐ` | cổng mạng, mặc định 8000; `0` để máy tự chọn |
| `--allow-host TÊN` | tên máy được phép truy cập khi mở cho mạng nội bộ |
| `--no-browser` | không tự mở trình duyệt |

## Viết truy vấn

| Muốn tìm | Gõ |
|---|---|
| bài sát nhất với vài từ | `lịch sử việt nam` hoặc `lich su viet nam` |
| đúng một cụm từ | `"phòng đọc"` |
| bài có cả hai từ | `thư AND viện` |
| một trong hai, trừ một từ | `(sách OR báo) AND NOT "nghỉ lễ"` |
| từ không chắc chính tả | `kiễm~1`, `~2` cho phép sai nhiều hơn |
| từ không nhớ hết | `th*ng`, `*egger`, `"đại h*"` |

## Kho 100 000 bài Wikipedia

Các lệnh từ đây trở xuống dùng Python trong `.venv` (Windows: `.venv\Scripts\activate`; Linux, macOS:
`source .venv/bin/activate`) và cần thêm các gói cho kiểm thử, thực nghiệm:

```
pip install -r requirements-dev.txt -c constraints.txt
python experiments/prepare_corpus.py      # tải 278 MB, chiếm khoảng 1 GB đĩa
python run.py --data data/viwiki
```

## Bản trực tuyến

Trang <https://sangdicodedao.github.io/DeTaiToanRoiRac/> chạy trọn ViSearch trong trình duyệt của người xem, không có máy
chủ nào phía sau. Mã Python trong `visearch/` được dùng nguyên vẹn, chạy bằng [Pyodide](https://pyodide.org); những vòng
lặp mà bản cài giao cho Numba dịch ra mã máy thì ở đây được chính Numba dịch sẵn sang WebAssembly.

- Kho có 100 000 bài Wikipedia với đủ toàn văn, 9 tài liệu mẫu và 60 truy vấn dùng để đánh giá.
- Kho và chỉ mục được cắt thành nhiều tệp tĩnh, tổng cộng 332 MB, nhưng mỗi truy vấn chỉ tải những trang chỉ mục và những
  bài nó cần. Mở kho tải 19 MB, sau đó hai cây từ điển cho phần chịu lỗi gõ được tải ngầm, thêm 7 MB.
- Mẫu mở đầu bằng dấu `*` cần thêm chỉ mục FM của từ điển, 4,7 MB, chỉ tải ở lần đầu dùng tới.
- Kết quả giống hệt bản cài trên máy. Kiểm thử gửi cùng một dãy yêu cầu cho cả hai bản rồi so từng câu trả lời.
- Tệp thêm vào, truy vấn và nhãn nằm trong bộ nhớ của trình duyệt, không gửi đi đâu, tải lại trang vẫn còn. Hai người gán
  nhãn có thể làm ngay trên trang này rồi tải bảng nhãn về.

```
python pages/build.py                     # dựng trang vào dist/, cần thêm Node 22
pytest tests/test_pages.py                # so với bản cài trên máy, dùng thử trang vừa dựng bằng Chrome
```

Mã mới lên nhánh `main` thì GitHub tự làm hai bước đó, đạt mới thay trang đang chạy (`.github/workflows/pages.yml`). Trong
phần cài đặt của kho, mục Pages phải chọn nguồn là GitHub Actions; để "Deploy from a branch" thì GitHub dựng README này
thành một trang khác và đè lên ứng dụng.

## Kiểm thử và thực nghiệm

```
pytest -n 2                               # toàn bộ kiểm thử, chừng hai phút
python lean/check.py                      # dựng lại 43 định lý Lean 4, cần elan
python lean/compare.py                    # đưa cùng dữ liệu vào mô hình Lean và mã Python rồi so
python experiments/run_all.py             # chạy lại mọi thực nghiệm, ghi vào experiments/results
python experiments/run_case.py            # một ca kiểm chứng: đọc lại cả kho rồi so từng bài, chừng một phút
python docs/build.py                      # dựng lại báo cáo trong docs/ từ các kết quả đó
```

Phần dùng thử giao diện cần Node 22 và Chrome hoặc Edge, thiếu thì tự bỏ qua. Muốn soi cả khả năng tiếp cận theo WCAG 2.2 thì
tải thêm axe-core: `npm pack axe-core@4.14.1`, giải nén, rồi đặt biến môi trường `VISEARCH_AXE` là đường dẫn tới
`axe.min.js`.

`docs/build.py` nhờ Word tính số trang cho mục lục và xuất PDF; máy không có Word thì dùng LibreOffice. Giảng viên
hướng dẫn, phần việc và đóng góp của từng người khai trong `docs/nhom.toml`.

Lean được cài bằng [elan](https://github.com/leanprover/elan); nó tự tải đúng phiên bản ghi trong `lean/lean-toolchain`.
Phần so với Lucene cần một môi trường riêng, cách dựng nằm ở đầu tệp `experiments/lucene_baseline.py`.

## Các thư mục

| Thư mục | Nội dung |
|---|---|
| `visearch/core` | lõi: tách từ, danh sách nén, chỉ mục, truy vấn Boole, xếp hạng, tìm gần đúng, trích đoạn |
| `visearch/service` | đọc tệp, kho SQLite, dịch vụ REST, trang đánh giá |
| `visearch/static` | giao diện |
| `pages` | bản trực tuyến: phần thay cho máy chủ và tập lệnh dựng trang |
| `tests` | kiểm thử đơn vị, đối chứng vét cạn, kiểm thử trên trình duyệt |
| `experiments` | thực nghiệm, truy vấn dùng để đo và kết quả |
| `lean` | chứng minh Lean 4 và phép so mô hình với mã Python |
| `docs` | báo cáo, giải thích mã, nhật ký tiến độ, hướng dẫn gán nhãn |

## Hồ sơ nộp

| Tệp | Nội dung |
|---|---|
| [docs/bao-cao.docx](docs/bao-cao.docx), [docs/bao-cao.pdf](docs/bao-cao.pdf) | báo cáo; Phụ lục D đối chiếu từng yêu cầu của đề tài với kết quả và nơi kiểm chứng |
| [docs/giai-thich-ma.md](docs/giai-thich-ma.md) | giải thích từng tệp mã của lõi |
| [docs/nhat-ky.md](docs/nhat-ky.md) | nhật ký tiến độ |

## Nhóm thực hiện

| Họ tên | Mã sinh viên |
|---|---|
| Vũ Toàn Thắng | 25112106 |
| Phạm Tiến Sang | 25112105 |
| Nguyễn Đức Việt | 25112206 |
| Nguyễn Đăng Anh | 25112005 |

## Nguồn và giấy phép

Kho thử lấy từ Wikipedia tiếng Việt, bản 1/11/2023 (CC BY-SA 3.0 và GFDL), không kèm trong kho mã này. Hai thực nghiệm về
chất lượng tải thêm câu hỏi của XQuAD (CC BY-SA 4.0) và MKQA (CC BY-SA 3.0). Giao diện dùng Vue 3 (MIT) và phông Be Vietnam
Pro (SIL OFL 1.1), bản trực tuyến dùng thêm Pyodide (MPL 2.0). Danh sách đầy đủ nằm ở phụ lục của báo cáo.
