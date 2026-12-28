# Nhật ký tiến độ ViSearch

Nhật ký ghi theo từng chặng: chặng đó định làm gì, vướng ở đâu, nguyên nhân thật là gì, dòng mã nào đã đổi, lấy gì làm
bằng chứng, và điều đó có ý nghĩa gì. Phát biểu và chứng minh đầy đủ nằm trong báo cáo `docs/bao-cao.pdf`. Số đo chính
thức nằm trong `experiments/results/`. Số đo trong nhật ký lấy ngay lúc làm, có khi máy còn chạy việc khác, nên chỉ
dùng để so trước với sau.

- Máy: Intel Core i7-1165G7 (4 nhân, 8 luồng), RAM 31,7 GB, Windows 10.
- Kho thử lớn: 100 000 bài Wikipedia tiếng Việt, 77 274 098 âm tiết, 714 562 từ khác nhau. Các chặng 2 và 8 ghi 714 807:
  số đó đếm bằng bộ tách từ trước đợt sửa ở chặng 15.

| Chặng | Nội dung | Ngày |
|---|---|---|
| 1 | Văn bản tiếng Việt thành dãy từ | 22–23/12/2026 |
| 2 | Phép toán bit và danh sách nén Elias–Fano | 23/12 |
| 3 | Chỉ mục cập nhật được | 23/12 |
| 4 | Truy vấn Boole và bộ tối ưu | 23/12 |
| 5 | Xếp hạng, và lỗi khi tìm chịu lỗi chính tả | 23/12 |
| 6 | WAND nhanh hơn nhờ cận trên theo cửa sổ | 23/12 |
| 7 | Bài chính không đứng đầu: điểm cộng cho tên bài | 23/12 |
| 8 | Gõ không dấu, gõ sai, câu gợi ý | 23/12 |
| 9 | Kho tài liệu, dịch vụ và khi có sự cố | 23/12 |
| 10 | Giao diện: làm lại từ đầu | 23–24/12 |
| 11 | Kiểm thử: làm sao biết mã đúng | 23–24/12 |
| 12 | Chứng minh bằng Lean 4 | 23/12 |
| 13 | Đối chứng với Lucene | 23/12 |
| 14 | Để người khác phá: 111 phát hiện | 24/12 |
| 15 | Sửa, rồi kiểm lại chính phần vừa sửa | 24/12 |
| 16 | Đọc từng đột biến còn sống | 24/12 |
| 17 | Đo chính thức, và những lần đo sai | 24/12 |
| 18 | Mỗi tính năng giúp được bao nhiêu | 24/12 |
| 19 | Đóng gói: chạy được trên máy không phải của mình | 24/12 |
| 20 | Soạn slide, và hai lỗi trong cách đo | 24/12 |
| 21 | Lên GitHub, và một lỗi mà 33 kịch bản bỏ sót | 25/12 |
| 22 | Slide, lời nói và báo cáo Word: ba tệp, một nguồn số | 25/12 |
| 23 | Bản trực tuyến: đưa cả máy chủ vào trình duyệt | 26/12 |
| 24 | Giao diện: thiết kế lại cho người mới gặp lần đầu | 26/12 |
| 25 | Bản trực tuyến đủ 100 000 bài | 26/12 |
| 26 | Báo cáo theo khung của đề, và những con số lệch nhau | 26/12 |
| 27 | Một ca kiểm thử hỏng đúng một lần | 26/12 |
| 28 | Phần mở rộng, câu hỏi của người thật, và ba kết quả đẹp hơn sự thật | 26/12 |
| 29 | Đúng điều đã định, mà người dùng vẫn thấy sai | 26/12 |
| 30 | Diễn tập phần chỉ con người làm được | 27/12 |
| 31 | Bỏ chữ "trừ T2" | 27/12 |
| 32 | Mở link như người chấm | 27/12 |
| 33 | Dùng trang này mà không nhìn, không cầm chuột | 27/12 |
| 34 | Bớt gần nửa số nhãn phải gán | 27/12 |

---

## Chặng 1. Văn bản tiếng Việt thành dãy từ

**Mục tiêu.** Hai người gõ cùng một chữ thì máy phải thấy cùng một chữ. Điều này không hiển nhiên với tiếng Việt.

**Chữ giống nhau trên màn hình, khác nhau trong máy.** Có ba nguồn khác biệt:

1. *Unicode dựng sẵn và tổ hợp.* Chữ "ế" có thể là một mã (U+1EBF) hoặc ba mã (e, dấu mũ, dấu sắc). `normalize_text` đưa
   tất cả về dạng dựng sẵn NFC.
2. *Chỗ đặt dấu thanh.* "hoà" và "hòa" đều đúng chính tả nhưng là hai chuỗi khác nhau. Hàm `tone_position` trong
   `visearch/core/textproc.py` tính ra một chỗ đặt dấu duy nhất cho mỗi vần.
3. *Chữ Đ gõ nhầm.* Nhiều văn bản cũ dùng chữ Eth của tiếng Iceland (Ð, U+00D0), nhìn y hệt chữ Đ (U+0110).

**Đoạn mã cốt lõi.** Sau khi tách âm đầu, phần còn lại có ba trường hợp:

```python
marked = [i for i in range(start, end) if letters[i] in _MARKED_VOWELS]
if marked:  # có ă â ê ô ơ ư: dấu nằm ở chữ như vậy cuối cùng (khuỷu, thuở)
    return marked[-1]
if end - start == 1:  # một nguyên âm
    return start
if end < n:  # có phụ âm cuối: dấu nằm ở nguyên âm cuối (toán, hoàng)
    return end - 1
return start + (1 if end - start == 3 else 0)  # âm tiết mở: hòa, thúy; ba nguyên âm: khoái
```

Hai bẫy đã tính tới: "qu" là âm đầu nên "quý" có dấu ở y; "gi" chỉ là âm đầu khi còn nguyên âm phía sau, nên "giếng" và
"gì" đi hai nhánh khác nhau.

**Vì sao một từ của chỉ mục là một âm tiết, không phải một từ ghép?** Tách từ ghép ("đại học", "học sinh") cần một mô hình
thống kê, có lúc sai, và khi sai thì người dùng không thể hiểu vì sao không tìm ra. Giữ nguyên âm tiết thì "đại học" được
tìm chính xác bằng cụm từ `"đại học"` nhờ chỉ mục vị trí. Đổi lại chỉ mục phải lưu vị trí của mọi âm tiết; chặng 2 và 3 lo
phần dung lượng.

**Bằng chứng.** `tests/test_textproc.py`: các cặp viết kiểu mới và kiểu cũ phải thành một; âm tiết viết đúng không bị đổi; từ nước
ngoài giữ nguyên dấu; và hai thuộc tính trên dữ liệu sinh ngẫu nhiên: chuẩn hóa hai lần bằng chuẩn hóa một lần, kết quả không phụ
thuộc văn bản ở dạng dựng sẵn hay tổ hợp.

---

## Chặng 2. Phép toán bit và danh sách nén Elias–Fano

**Mục tiêu.** Danh sách tài liệu I(t) của 714 807 từ có tổng cộng 23 165 189 phần tử. Lưu bằng số 32 bit mất 92,7 MB
cho riêng danh sách tài liệu, thêm 92,7 MB tần suất và 309,1 MB vị trí. Cần nén mà vẫn tìm được ngay trên dữ liệu nén.

### Elias–Fano bằng một ví dụ

Dãy 5, 8, 15, 29 trong khoảng 0 đến 31, tức n = 4 và u = 32. Lấy l = ⌊log₂(u/n)⌋ = 3.

| Số | Nhị phân | 3 bit thấp (chép nguyên) | Phần cao h | Vị trí bit 1 thứ i là h + i |
|---|---|---|---|---|
| 5 | 00 101 | 101 | 0 | 0 |
| 8 | 01 000 | 000 | 1 | 2 |
| 15 | 01 111 | 111 | 1 | 3 |
| 29 | 11 101 | 101 | 3 | 6 |

Phần cao thành xâu bit `1011001`: 7 bit. Phần thấp: 4 × 3 = 12 bit. Tổng 19 bit, thay cho 128 bit. Định lý 4.1 nói không bao
giờ quá 2n + n⌈log₂(u/n)⌉ = 20 bit.

Tìm phần tử nhỏ nhất không dưới 10: phần cao của 10 là 1, nên nhảy qua một bit 0 đầu tiên trong xâu phần cao, tới vị trí 2.
Từ đó đọc 8 (chưa đủ), rồi 15. Không phải giải nén 5. Đó là toàn bộ ý tưởng của `ef_next_geq`.

### Vấn đề 1: giải nén chậm gấp mười lần dự tính

**Hiện tượng.** Giải nén danh sách của "đại" (30 237 phần tử) mất 0,71 ms, trong khi "của" (88 886 phần tử, dài gấp ba) chỉ
mất 0,12 ms. Danh sách dài hơn lại nhanh hơn: thuật toán không thể giải thích điều này.

**Manh mối.** Với "của", l = 0 nên hàm đọc phần thấp thoát ngay ở dòng đầu. Vậy cái chậm nằm trong hàm đọc bit:

```python
@njit(cache=True)
def read_bits(words, pos, width):  # bản đầu
    if width == 0:
        return 0
    ...
    if shift + width > 64:  # số nằm vắt qua hai từ máy
        value |= words[index + 1] << U(64 - shift)
    return np.int64(value & ((U(1) << U(width)) - U(1)))
```

**Nguyên nhân.** Đọc mã trung gian LLVM do Numba sinh ra thì thấy mỗi lần gọi có `NRT_incref` và `NRT_decref`: Numba tăng
rồi giảm bộ đếm tham chiếu của mảng `words` bằng lệnh khóa nguyên tử. Khi hàm không rẽ nhánh, trình biên dịch nhận ra cặp
tăng giảm triệt tiêu nhau và bỏ đi. Có nhánh `if` thì nó không chứng minh được nên giữ lại. Mỗi phần tử tốn khoảng 23 ns,
trong đó việc thật chỉ hơn 2 ns; phần còn lại là khóa bộ nhớ.

**Sửa.** Hai việc, trong `visearch/core/bits.py`:

```python
kernel = njit(cache=True, nogil=True, _nrt=False)  # hạt nhân chỉ đọc và ghi mảng có sẵn: không cần bộ đếm


@kernel
def read_bits(words, pos, width):
    index = pos >> 6
    shift = U(pos & 63)
    high = (words[index + 1] << U(1)) << (U(63) - shift)  # luôn đọc hai từ máy, không rẽ nhánh
    return np.int64(((words[index] >> shift) | high) & ((U(1) << U(width)) - U(1)))
```

Dịch trái 1 rồi dịch tiếp 63 − shift là mẹo để khi shift = 0 tổng số bit dịch là 64 mà kết quả vẫn bằng 0. Viết thẳng
`<< (64 - shift)` thì có lúc phải dịch đúng 64 bit: LLVM coi đó là không xác định, còn bộ xử lý x86 chỉ nhìn 6 bit thấp của số bit
dịch nên hiểu thành dịch 0 và cho kết quả sai. Đổi lại, mọi mảng bit phải có thêm một từ máy đệm ở cuối; điều này gây ra vấn đề 3
bên dưới.

| Việc | Trước | Sau |
|---|---|---|
| Giải nén tài liệu của "đại" | 0,71 ms | 0,07 ms |
| Đọc 190 000 vị trí của "đại" | 7,5 ms | 1,36 ms |
| Tìm cụm "đại học quốc gia" | 22,7 ms | 5,8 ms |
| WAND "đại học quốc gia hà nội" | 7,84 ms | 2,70 ms |

**Ý nghĩa.** Độ phức tạp O(n) không đổi, hằng số giảm mười lần. Nếu chỉ nhìn công thức thì không bao giờ tìm ra; phải so hai
số đo mâu thuẫn với lý thuyết rồi đọc mã máy.

### Vấn đề 2: sửa mã rồi mà đo không đổi

**Nguyên nhân.** Numba lưu mã máy ra tệp và chỉ dịch lại khi ngày sửa của *tệp chứa hàm* thay đổi. Sửa `bits.py` thì
`elias_fano.py` vẫn chạy bản cũ đã nhúng `read_bits` cũ bên trong. Nguy hiểm hơn chuyện chậm: kiểm thử có thể xanh trên mã
không còn tồn tại.

**Sửa.** `visearch/core/__init__.py` đặt thư mục bộ đệm theo mã băm SHA-256 của toàn bộ mã nguồn lõi. Đổi một ký tự ở bất kỳ
tệp nào thì mọi thứ được dịch lại. `tests/test_core_cache.py` canh điều này.

### Vấn đề 3: đọc quá cuối mảng mà không ai kêu

**Hiện tượng.** Chạy bộ kiểm thử ở chế độ tắt biên dịch để đo độ phủ thì một ca báo `IndexError`; bản biên dịch lại cho kết
quả đúng.

**Nguyên nhân.** Khi dãy kín đặc (ví dụ 0, 1, …, 63 với u = 64) thì l = 0, phần thấp dài 0 bit, mảng `_low` không có từ
nào. `read_bits` vẫn đọc hai từ máy rồi mới che bằng mặt nạ rỗng. Mã máy đọc vào vùng nhớ ngoài mảng, nhận rác, che đi và ra số
đúng. Đúng nhờ may.

**Sửa.** Luôn cấp thêm từ đệm, kể cả khi l = 0; và thêm một lượt chạy toàn bộ kiểm thử với `NUMBA_BOUNDSCHECK=1` để mã máy tự
báo khi vượt biên.

**Ý nghĩa.** Kết quả đúng không chứng tỏ chương trình đúng. Lượt chạy tắt biên dịch vốn chỉ để đếm độ phủ lại bắt được lỗi nặng
nhất của chặng này.

---

## Chặng 3. Chỉ mục cập nhật được

**Mục tiêu.** Thêm hoặc xóa một tài liệu không phải dựng lại 100 000 tài liệu kia, và người đang tìm không phải chờ.

**Cách làm.** Danh sách nén không chèn được vào giữa, nên chỉ mục là một dãy *đoạn* bất biến:

- Thêm: gom tài liệu mới thành một đoạn nhỏ ở cuối. Còn hai đoạn cuối mà đoạn trước không lớn hơn hai lần đoạn sau thì gộp
  chúng. Khi dừng, mỗi đoạn nhỏ hơn một nửa đoạn trước nó, nên chỉ có O(log n) đoạn; tính trung bình mỗi âm tiết bị chép lại
  O(log n) lần (chứng minh trong báo cáo).
- Xóa: tắt một bit trong xâu bit `live`, và với mỗi từ của tài liệu đó tăng `deleted_df`. Nhờ vậy
  df(t) = (tổng df các đoạn) − deleted_df(t) vẫn đúng tuyệt đối, và điểm số không bị lệch vì rác. Khi rác quá 20% thì dọn.
- Đọc: mọi truy vấn giữ một `Snapshot` không đổi. Người ghi tạo ảnh chụp mới rồi thay bằng đúng một phép gán:

```python
self.snapshot = Snapshot(segments, live, n_docs, total_len, deleted_df, self.snapshot.version + 1)
```

Trong Python một phép gán thuộc tính là nguyên tử, nên người đọc thấy trọn bản cũ hoặc trọn bản mới, không bao giờ thấy nửa
này nửa kia, và không cần khóa.

**Ba dãy cho mỗi từ, cùng một mã.** Theo Vigna (2013), tần suất được đổi thành tổng cộng dồn S₀ < S₁ < …, vị trí được cộng dồn
qua các tài liệu; cả hai thành dãy tăng ngặt nên cũng nén bằng Elias–Fano. Tần suất của tài liệu thứ i là Sᵢ − Sᵢ₋₁, vị trí của
nó là các phần tử từ Sᵢ₋₁ đến Sᵢ của dãy thứ ba. Không cần lưu con trỏ nào vì độ dài mỗi dãy tính được từ (df, cf).

**Vấn đề: tệp hỏng làm chỉ mục kẹt vĩnh viễn (Windows).** `np.load(đường dẫn)` gặp tệp hỏng thì ném ngoại lệ nhưng để hở tệp.
Windows không cho xóa tệp đang mở, nên bước dựng lại chỉ mục thất bại. Sửa trong `Segment.load`: tự mở tệp bằng `with open(...)`
rồi mới đưa cho NumPy.

**Bằng chứng.** `tests/test_index.py`: thêm và xóa ngẫu nhiên, sau mỗi bước so mọi danh sách, df, tần suất, vị trí với bản dựng
lại từ đầu.

| Lập chỉ mục 100 000 bài | |
|---|---|
| Nạp và nén | 87,1 s |
| Gộp thành một đoạn | 9,2 s |
| Lưu xuống đĩa / đọc lên | 0,9 s / 0,6–1,1 s |
| Bộ nhớ lớn nhất | 879 MB |
| Tài liệu / tần suất / vị trí | 6,38 / 3,42 / 10,54 bit mỗi mục |
| Tệp trên đĩa | 135,7 MB (số 32 bit không nén: 494,5 MB) |

---

## Chặng 4. Truy vấn Boole và bộ tối ưu

**Mục tiêu.** `NOT cũ AND NOT hỏng AND (sách OR báo) AND thư` phải ra đúng tập hợp, và không được duyệt cả kho chỉ vì chữ NOT.

**Cách làm.** Bộ phân tích đệ quy dựng cây. Bộ tối ưu (`visearch/core/optimizer.py`) đi từ lá lên gốc, mỗi nút trả về một cặp
(kế hoạch p, dấu): nghĩa là [[q]] = [[p]] hoặc [[q]] = D ∖ [[p]]. Gặp giao thì chia các con thành nhóm dương P và nhóm âm N:

```python
case And(children):
    positive, negative = _split([visit(child) for child in children])
    if not positive:                                  # giao các (D trừ N_j) = D trừ (hợp các N_j)
        return Plan(union(negative), True)
    node = intersection(positive)                     # tập nhỏ đứng trước
    return Plan(Diff(node, union(negative)) if negative else node, False)
```

Với ví dụ trên kế hoạch là `(thư ∩ (sách ∪ báo)) ∖ (cũ ∪ hỏng)`. Không còn phép bù nào. Phép bù, thứ duy nhất buộc phải nhìn cả
D, chỉ có thể còn lại nhiều nhất một lần ở gốc.

**Chọn thuật toán lúc chạy.** `evaluator.py` nhìn kích thước thật: hai danh sách cùng cỡ thì trộn; lệch nhau từ 16 lần trở lên
thì tìm nhảy; vế phải là một từ và vế trái rất nhỏ thì tìm thẳng trên danh sách nén, không giải nén; hợp từ ba danh sách trở
lên thì đánh dấu lên xâu bit. Con số 16 lấy từ phép đo trên các cặp từ thật (`experiments/run_lists.py`): khi lệch nhau khoảng
8 lần thì trộn và nhảy ngang nhau, từ 16 lần trở lên thì nhảy nhanh hơn rõ rệt.

**Nói cho người dùng biết.** Mỗi bước ghi lại phép toán, thuật toán đã chọn, kích thước và thời gian. Giao diện vẽ hai cây "như
bạn viết" và "sau khi tối ưu" với đúng các con số đó.

**Bằng chứng.** Định lý 3.1 (giữ ngữ nghĩa) được chứng minh trong báo cáo và hình thức hóa bằng Lean; 2 000 truy vấn ngẫu nhiên
trên 100 000 bài trùng khớp với vét cạn.

---

## Chặng 5. Xếp hạng, và lỗi khi tìm chịu lỗi chính tả

**WAND trong ba câu.** Mỗi từ có một cận trên: điểm lớn nhất mà nó từng đóng góp cho một tài liệu. Xếp các con trỏ theo tài liệu
đang đứng, cộng dồn cận trên từ trái sang; chỗ tổng vượt điểm của kết quả thứ k gọi là *trục*. Mọi tài liệu trước trục chỉ chứa
các từ bên trái trục, tổng cận của chúng không đủ, nên nhảy thẳng tới trục mà không cần tính điểm.

**Vấn đề: gõ "lập trinh" ra Đắk R'lấp.** Với δ = 2, tìm "lập trinh" (thiếu dấu huyền) mà đứng đầu là các bài về một huyện ở Đắk
Nông.

**Nguyên nhân.** Bản đầu coi mỗi biến thể là một từ riêng, có idf riêng. "R'lấp", "lạp", "trịnh" đều nằm trong bán kính lỗi. Từ
càng hiếm idf càng cao, mà biến thể lạ thì hiếm, nên từ *gõ sai* được điểm cao hơn từ *gõ đúng*. Công thức đúng cho từng từ,
nhưng cộng lại thì sai mục đích.

**Sửa.** Coi cả nhóm biến thể là *một* từ (theo tinh thần BM25F của Robertson và Zaragoza): tần suất là tổng có trọng số
4^(−khoảng cách), bão hòa một lần, và chỉ có một idf cho cả nhóm. Tần suất được nhân sẵn 16 để vẫn là số nguyên, nhờ đó cả nhóm
nén được như một từ thường và WAND chạy không đổi một dòng:

```python
VARIANT_SCALE = 16  # d = 0; 0,5; 1; 1,5; 2 có hệ số 16; 8; 4; 2; 1
(segment.vocab[v.text], VARIANT_SCALE >> round(2 * v.distance))
```

**Kết quả.** "lập trinh" với δ = 2 nay ra "Mẫu hình lập trình", "Phương thức (lập trình máy tính)".

**Ý nghĩa.** Một hệ thống có thể đúng từng công thức mà vẫn vô dụng. Lỗi này không kiểm thử nào bắt được vì nó đúng như đặc tả;
chỉ có gõ thử một truy vấn thật mới thấy.

---

## Chặng 6. WAND nhanh hơn nhờ cận trên theo cửa sổ

**Xuất phát điểm.** Sau chặng 2, WAND trung vị 0,69 ms mỗi truy vấn. Yêu cầu đề bài (dưới 30 ms) đã đạt, nhưng Lucene đo trong
máy ảo Java chỉ mất 0,13–0,16 ms.

**Tìm chỗ phí.** Với truy vấn từ hai từ trở lên, WAND chấm khoảng 2 000 đến 3 800 tài liệu để lấy 10. Lý do: cận trên của một từ là
điểm lớn nhất *trên cả kho*. Chỉ cần một bài ngắn nhắc đi nhắc lại từ "đại" là cận của "đại" cao cho mọi tài liệu.

**Mô phỏng trước, viết sau.** Trước khi sửa lõi, một chương trình thử đếm xem nếu dùng cận riêng cho từng cửa sổ docID thì phải
chấm bao nhiêu tài liệu (320 truy vấn từ hai từ trở lên):

| Cách cận | Số tài liệu phải chấm (trung vị) |
|---|---|
| Một cận cho cả kho (WAND gốc) | 1 567 |
| WAND gốc, nếu biết sẵn ngưỡng cuối cùng | 393 |
| Cửa sổ 256 tài liệu | 86 |
| Cửa sổ 32 tài liệu | 28 |

Hai điều rút ra: cận theo cửa sổ đáng làm; và biết ngưỡng sớm cũng quan trọng gần bằng.

**Cách làm** (`visearch/core/ranking.py`). Chia kho thành cửa sổ 16 docID. Với mỗi từ t và cửa sổ W, tính b(t, W) là đỉnh điểm của
t trong W; b(W) là tổng theo các từ. Cửa sổ có b(W) nhỏ hơn ngưỡng thì bỏ mà không đọc gì. Xét trước 32 cửa sổ có b(W) lớn nhất để
ngưỡng lên cao ngay, rồi mới xét phần còn lại:

```python
first = min(max(FIRST_WINDOWS, k), totals.size)
wanted = np.sort(np.argpartition(-totals, first - 1)[:first])
for _ in range(2):
    cursors = _open_cursors(*packed, segment.span)
    size, count = _wand(packed[0], cursors, wanted, shift, limits, totals, order, *fixed, size)
    totals[wanted] = -math.inf
    wanted = np.flatnonzero(totals >= (scores[0] if size == k else 0.0))
```

Vì các cửa sổ không còn được xét theo thứ tự docID, hàm đưa kết quả vào đống phải so cả khi đồng điểm. Bản cũ dựa vào chuyện
docID luôn tăng nên bỏ qua trường hợp bằng nhau; để nguyên thì phá hòa sẽ sai.

**Chọn tham số bằng đo** (1 000 truy vấn, k = 10, thời gian của riêng phần tìm top-k):

| Cỡ cửa sổ | Trung vị (ms) | Trung bình | p95 | Số tài liệu chấm, trung vị |
|---|---|---|---|---|
| Cả kho (WAND gốc) | 0,722 | 1,272 | 4,11 | 2 271 |
| 256 | 0,247 | 0,687 | 2,70 | 624 |
| 64 | 0,159 | 0,429 | 1,65 | 240 |
| 32 | 0,152 | 0,339 | 1,29 | 154 |
| **16** | **0,162** | **0,262** | **0,82** | **99** |
| 8 | 0,224 | 0,275 | 0,63 | |

Cỡ 16 được chọn vì có trung bình thấp nhất; cỡ 8 giảm thêm số tài liệu chấm nhưng quét bảng cận lại lâu hơn phần tiết kiệm.

**Ba điều kiểm lại sau khi sửa.**

- *Đúng.* Định lý 5.2 phải chứng minh lại cho thứ tự cửa sổ bất kỳ. 1 000 truy vấn × 2 công thức trên 100 000 bài: trùng vét cạn
  từng bit của điểm số.
- *Bộ nhớ.* Bảng cận chỉ giữ cho từ có ít nhất một mục mỗi cửa sổ, nên không quá 8 byte cho mỗi mục của chỉ mục. Từ hiếm tính
  lại mỗi lần, mất O(df).
- *Dung lượng.* Cận không còn lưu trong tệp, chỉ mục giảm từ 139,3 xuống 135,7 MB.

`shift=30` biến cả kho thành một cửa sổ, tức WAND gốc. Nhờ vậy số "trước" và "sau" đo được bằng cùng một bản mã.

---

## Chặng 7. Bài chính không đứng đầu: điểm cộng cho tên bài

**Hiện tượng.** Trên Wikipedia, tìm "hà nội" không thấy bài *Hà Nội* trong 6 kết quả đầu; "chiến tranh thế giới thứ hai", "albert
einstein", "bóng đá" cũng vậy. Bài chính chỉ đứng đầu ở 2 trong 12 truy vấn quen thuộc.

**Nguyên nhân.** BM25 chia theo độ dài. Bài *Hà Nội* dài 21 052 âm tiết, trong khi một nửa số bài trong kho không quá 175 âm tiết;
bài chỉ vài câu mà nhắc "Hà Nội" vài lần đã có mật độ cao hơn hẳn. BM25 làm đúng việc của nó: tìm văn bản *đậm đặc* từ khóa. Người
dùng thì muốn bài *nói về* từ khóa.

**Thử lần một, hỏng.** Lập chỉ mục riêng cho tên bài và cộng thẳng điểm tên vào điểm toàn văn. "hà nội" ổn ngay. Nhưng "thiên đà
huế" (nhớ lõm bõm nội dung) lại đưa bài *Huế* lên đầu chỉ vì trùng một chữ.

**Đo thay vì đoán.** `experiments/title_bonus.py` lấy ngẫu nhiên bài, tạo truy vấn từ chính bài đó theo năm kiểu trí nhớ, rồi xem
bài đứng thứ mấy. Công thức chọn trên nửa thứ nhất, số báo cáo là của nửa thứ hai (MRR@10, càng gần 1 càng tốt):

| Công thức | Đúng tên | Thiếu 1 từ | Thêm 2 từ | 3 từ nội dung | Lẫn lộn | Trung bình |
|---|---|---|---|---|---|---|
| Không cộng | 0,853 | 0,689 | 0,975 | 0,629 | 0,727 | 0,775 |
| Luôn cộng | 0,997 | 0,871 | 0,998 | **0,420** | 0,680 | 0,793 |
| **Đủ mọi từ mới cộng** | 0,997 | 0,878 | 0,975 | 0,629 | 0,727 | **0,841** |

Cột "3 từ nội dung" cho thấy cái giá của cách cộng thẳng: tụt một phần ba. Quy tắc "tên bài phải có đủ mọi từ của truy vấn" giữ
được phần lợi mà không mất gì ở các kiểu khác.

**Giữ cho top-k vẫn đúng.** Cộng thêm điểm thì kết quả của WAND còn dùng được không? Mệnh đề 5.4: k bài đầu theo điểm mới nằm
trong hợp của k bài đầu theo điểm cũ và các bài có điểm cộng. Vì vậy chỉ cần chấm lại tập nhỏ đó
(`top_k_with_bonus` trong `visearch/core/titles.py`), WAND giữ nguyên.

**Kết quả.** Bài chính đứng đầu 12 trên 12 truy vấn quen thuộc. Điểm cộng hiện thành một cột riêng trong bảng "vì sao", để người
dùng thấy bài lên đầu nhờ tên.

---

## Chặng 8. Gõ không dấu, gõ sai, câu gợi ý

**Khoảng cách có dấu thanh rẻ hơn.** Sai dấu thanh ("trương" thay cho "trường") là lỗi nhẹ nhất trong tiếng Việt nên tính 0,5; sai
một chữ tính 1. Mã dùng nửa đơn vị để luôn là số nguyên. Mỗi chữ mã hóa thành `8 × chữ nền + số hiệu dấu`, nên hỏi "chỉ khác dấu
thanh?" là so hai số sau khi dịch phải 3 bit:

```python
cost = 0 if x == y else (TONE if (x >> 3) == (y >> 3) else UNIT)
```

Hàm giá này phải thỏa bất đẳng thức tam giác thì cây BK mới cắt tỉa đúng (Định lý 6.1 và 6.2). Đó không phải chuyện hình thức.
Giả sử thêm hoặc bỏ dấu giá 0,5 nhưng đổi dấu này sang dấu khác giá 1,5. Từ "á" sang "à" đi vòng qua "a" chỉ tốn 1, mà bảng giá ghi
1,5: bất đẳng thức tam giác hỏng. Cây có gốc "á" và con "à" ở cạnh nhãn 1,5; tìm "a" trong bán kính 0,5 thì chỉ xét các cạnh nhãn từ
0 đến 1 và bỏ sót "à", dù "à" cách "a" đúng 0,5. Vì vậy mọi phép đổi giữa các dấu đều có cùng giá 0,5.

**Cây BK.** Tra "trường" với δ = 1 chỉ phải tính khoảng cách với 1,7% trong 714 807 từ; δ = 2 là 12,4%.

**Vấn đề: "an toàn điện" khớp cả "án", "ăn".** Bản đầu cho mỗi từ không dấu khớp mọi dạng có dấu. Nhưng người đã gõ "toàn", "điện"
có dấu thì chữ "an" không dấu là cố ý. Quy tắc mới: chỉ bỏ qua dấu khi *cả truy vấn* gõ không dấu:

```python
return Resolver(snapshot, self.fuzzy, options.fold and _unaccented(words), options.delta, shared)
```

**Câu gợi ý "Có phải bạn muốn tìm".** Kho thật cũng đầy lỗi gõ: "nọi", "trưong" đều có trong Wikipedia, nên không thể coi từ có trong
kho là đúng. Bộ gợi ý hỏi câu khác: từ này có từng *đứng cạnh* các từ bên cạnh nó không? "hà nọi" gần như không, "hà nội" có hàng
nghìn lần. Biến thể càng xa thì phải hơn càng nhiều lần (30, 300, 1 000, 3 000) mới được gợi ý, nhờ vậy "sài gòn" hay "quy nạp toán
học" không bị sửa oan.

**Vấn đề: kho nhỏ thì im lặng.** Với 9 tài liệu, "mượn sáchh" không được sửa vì không bài nào viết liền "mượn sách". Sửa: khi không có
bằng chứng ngữ cảnh nào, chấp nhận biến thể chỉ sai một chữ. (Cách sửa này sai: nó sửa oan phần lớn câu gõ đúng trên kho nhỏ. Chặng 14
kể vì sao và quy tắc đang dùng.)

---

## Chặng 9. Kho tài liệu, dịch vụ và khi có sự cố

**Nguyên tắc.** SQLite giữ văn bản gốc và là nguồn sự thật; chỉ mục là thứ dựng lại được. Mất điện ở bất kỳ lúc nào thì khi mở lại,
`_reconcile` so hai bên rồi bù phần lệch. Tệp kê khai của chỉ mục được thay bằng `os.replace`, một thao tác nguyên tử: hoặc bản cũ,
hoặc bản mới.

**Tệp người dùng đưa vào có thể là bất cứ thứ gì.** Mỗi tệp trong một lượt được xử lý riêng, tệp hỏng không kéo theo tệp lành, và lời
báo nói phải làm gì tiếp: PDF ảnh quét ("hãy nhận dạng chữ trước"), PDF có mật khẩu, .doc đời cũ, tệp nén bung ra quá lớn, tệp .txt
nhưng ruột là ảnh.

**Các lỗi đã gặp và sửa.**

| Lỗi | Nguyên nhân | Sửa |
|---|---|---|
| Đóng ứng dụng rồi mà tệp kho vẫn bị khóa | Mỗi luồng mở một kết nối SQLite và không ai đóng | Dùng chung một nhóm kết nối, đóng khi tắt |
| Truy vấn đầu tiên mất 208–463 ms | Vài hạt nhân chỉ được nạp khi dùng tới | `compile_kernels` chạy thử mọi nhánh lúc khởi động |
| Lần chạy đầu im lặng rất lâu | Numba biên dịch lần đầu | Báo trước một dòng cho người dùng |
| Mở trang chậm thêm 0,2 giây | Windows thử IPv6 trước khi gọi "localhost" | Mở bằng 127.0.0.1 |

**Chạy trên máy cá nhân cũng phải phòng.** Một trang web lạ mở trong cùng trình duyệt có thể gửi lệnh tới `localhost`. Máy chủ chỉ trả
lời tên máy cho phép và từ chối lệnh ghi đến từ trang khác.

---

## Chặng 10. Giao diện: làm lại từ đầu

Bản đầu chạy được nhưng nhìn như mọi trang do máy sinh ra: màu tím, thẻ bo góc xếp lớp, nhãn in hoa. Yêu cầu là dễ dùng, màu dịu,
không rườm rà, có hiệu ứng nhưng phải có ích. Bản hai bỏ hết và chọn lại từ công việc của người dùng: *đọc chữ*.

**Quy tắc thiết kế.**

- Giấy trắng, một màu mực xanh đen trầm. Vàng rơm chỉ dùng cho đúng một việc: chỗ khớp với truy vấn. Mắt thấy vàng là thấy câu trả lời.
- Phông Be Vietnam Pro, vẽ riêng cho tiếng Việt, dấu không chạm dòng trên.
- Không thẻ, không đổ bóng, không nhãn in hoa. Phân cấp bằng cỡ chữ và khoảng trắng.
- Chạy không cần Internet: phông và Vue nằm sẵn trong máy.

**Hiệu ứng chỉ để trả lời câu "cái gì vừa đổi".**

| Khi nào | Hiệu ứng | Nói lên điều gì |
|---|---|---|
| Bấm một kết quả | Tên bài bay từ danh sách lên đầu trang đọc | Đây vẫn là bài vừa bấm |
| Chuyển "như bạn viết" sang "sau khi tối ưu" | Từng nút của cây dời tới chỗ mới | Phép nào đã bị đổi |
| Bấm "Vì sao" | Bảng mở ra ngay dưới kết quả | Phần giải thích thuộc kết quả nào |
| Gán nhãn xong | Tự lướt tới bài kế tiếp | Đã ghi nhận, làm tiếp |

Thời lượng từ 120 đến 360 ms. Ai tắt hiệu ứng trong hệ điều hành thì hình chỉ mờ dần, không dời chỗ; ô "Hiệu ứng chuyển động" ở chân trang
cho phép bật riêng cho ViSearch. (Máy dùng để làm dự án này đang tắt hiệu ứng trong Windows, nên phải đánh dấu ô đó mới thấy đủ.)

**Lỗi khả dụng đã tìm thấy khi dùng thử và sửa.**

| Hiện tượng | Nguyên nhân | Sửa |
|---|---|---|
| Bấm "Về kết quả" thì bị đưa lên đầu trang | Chỗ cuộn lưu trễ 120 ms, đổi trang nhanh thì chưa kịp lưu | Ghi chỗ cuộn ngay lúc rời trang, trong `route.js` |
| Trang trắng | Lồng chuỗi mẫu trong chuỗi mẫu JavaScript, mắc hai lần | `tests/test_static.py` kiểm cú pháp mọi tệp js bằng Node |
| Trên điện thoại, tùy chọn chiếm nửa màn hình | Luôn mở | Gập lại, chỉ hiện khi cần |
| Biểu đồ thời gian chữ nhỏ 6 px | SVG co theo bề ngang | Thay bằng bảng có thanh |
| Cây truy vấn đẩy kết quả xuống dưới | Đặt trước kết quả, luôn mở | Gập lại dưới một dòng tóm tắt |
| Gợi ý chính tả làm trang xô lệch | Đến sau kết quả nửa giây | Chừa sẵn chỗ |
| Viền chọn bàn phím gần như vô hình | Tương phản khoảng 2:1 | Viền mực đậm 2 px |
| Bảng "vì sao" bẻ đôi chữ ("kiế/m") | `overflow-wrap: anywhere` kế thừa vào bảng | Trả bảng về `normal` |

**Thử bằng bàn phím.** Gõ truy vấn, Enter, Tab tới kết quả, Enter mở bài, quay lại: tiêu điểm luôn ở chỗ hợp lý và luôn nhìn thấy.
Trang gán nhãn dùng phím 0, 1, 2 khi một mục đang được chọn, tự nhảy sang mục kế; không có phím tắt toàn cục để tránh bấm nhầm.

---

## Chặng 11. Kiểm thử: làm sao biết mã đúng

Bốn lớp, mỗi lớp bắt một loại lỗi khác nhau.

**1. Đối chứng vét cạn.** `tests/oracle.py` viết thẳng từ định nghĩa: tài liệu là danh sách âm tiết, câu trả lời có bằng cách quét hết.
Chậm và ngắn, nên dễ tin. Hypothesis sinh kho và truy vấn ngẫu nhiên rồi so hai bên.

**2. Bất biến vòng lặp kiểm ngay lúc chạy.** Chứng minh trên giấy nói về biến i, j, k ở đầu mỗi vòng lặp; mã thì có thể bị sửa sau
đó. `tests/invariants.py` dùng `sys.monitoring` của Python 3.12 để dừng đúng dòng `while`, lấy các biến cục bộ thật và kiểm bất biến:

```python
def invariant(v):
    i, j = v["i"], v["j"]
    check_sorted_set(v["out"][: v["k"]], set(as_list(a[:i])) & set(as_list(b[:j])))
    assert all_less(a[:i], b[j:]) and all_less(b[:j], a[i:])


with watch(setops.intersect_merge, "while i < a.size", invariant) as loop:
    source(setops.intersect_merge)(a, b)
assert loop.count - 1 <= a.size + b.size  # đếm luôn số vòng: O(|A| + |B|)
```

Mã và chứng minh không thể lệch nhau mà không ai biết.

**3. Đột biến.** `experiments/mutation.py` cố ý làm sai từng chỗ nhỏ (đổi `<` thành `<=`, bỏ một lệnh…) rồi xem kiểm thử có kêu không.
Lượt đầu nó chỉ ra những chỗ trống thật: không ai kiểm giá trị đúng của `ef_low_width` khi u/n là lũy thừa của 2, không ai kiểm số
nút mà cây BK đã xét, không ai kiểm `next_geq` với số âm. Các kiểm thử đó đã được viết thêm.

**4. Đối chứng ở quy mô thật.** `experiments/run_correctness.py` đọc lại văn bản gốc của cả 100 000 bài, không đụng tới chỉ mục, rồi
so với kết quả của chương trình (chạy lại ngày 24/12 sau khi đổi WAND):

| Phép đối chứng | Kết quả |
|---|---|
| Truy vấn Boole ngẫu nhiên trùng tập vét cạn | 2 000 / 2 000 |
| Top-10 của WAND trùng vét cạn, đúng từng bit điểm số | 1 000 / 1 000 (BM25), 1 000 / 1 000 (TF-IDF) |
| Điểm trùng công thức tính trên văn bản gốc | 1 000 / 1 000, hai công thức |
| Điểm có cộng tên bài trùng công thức | 1 000 / 1 000, hai công thức |
| Số tài liệu khớp trung bình / số tài liệu WAND phải chấm | 40 551 / 328 (BM25), 126 (TF-IDF) |

Lần chạy đầu của phép này chết giữa chừng vì cách đếm cụm từ quá chậm. Viết lại cách đếm thì phải chứng minh cách đếm mới cũng đúng:
đã so với cách đếm ngây thơ trên 60 bài × 800 lá, trùng cả 5 538 cặp.

---

## Chặng 12. Chứng minh bằng Lean 4

Thư mục `lean/` chứa bản hình thức hóa, máy kiểm từng bước, không có `sorry`:

- giao, hợp, hiệu bằng trộn cho đúng tập hợp, và số vòng lặp không quá |A| + |B| (`SetOps.lean`);
- bộ tối ưu giữ ngữ nghĩa, kể cả khi đổi thứ tự giao (`Query.lean`);
- tìm trên cây BK không bỏ sót, với giả thiết hàm khoảng cách là metric (`BKTree.lean`).

Để chắc rằng bản Lean nói về đúng thuật toán, mô hình Lean được chạy song song với mã Python trên 5 396 cặp dãy, 6 000 truy vấn và
120 cây BK: trùng hết. Khi cố ý làm sai định nghĩa theo 30 cách, Lean bác cả 30.

**Giới hạn cần nói rõ.** Lean chứng minh trên danh sách số nguyên, không phải trên mảng NumPy; giao nhảy, tìm trên dữ liệu nén và WAND
chỉ có chứng minh trên giấy cùng kiểm thử.

---

## Chặng 13. Đối chứng với Lucene

**So thế nào cho công bằng.** Cùng 100 000 bài, cùng bộ tách âm tiết (Lucene nhận thẳng dãy âm tiết do ViSearch tách), cùng k₁, b,
cùng số luồng. Trước khi so tốc độ phải chắc hai bên lập chỉ mục cùng một thứ: đã so từng âm tiết ở từng vị trí của cả 77 triệu
âm tiết, lệch 0.

**Vì sao top-10 của hai bên không trùng hẳn?** Lucene nén độ dài tài liệu còn một byte, lệch gần tới 1/9. Tính lại điểm với độ dài đã làm
tròn kiểu Lucene thì 1 000 truy vấn trùng cả 1 000. Vậy khác biệt nằm ở phép làm tròn đó, không ở thuật toán.

**Dung lượng.** Lucene 153,1 MB, ViSearch 135,7 MB, tức 0,886 lần (đề yêu cầu không quá 1,5 lần).

**Tốc độ.** Có hai mốc: gọi qua Pyserini như đề bài nêu (khoảng 0,3 ms) và đo thẳng trong máy ảo Java (khoảng 0,14 ms). Báo cáo ghi cả
hai, vì chỉ đưa mốc dễ hơn thì không trung thực.

---

## Chặng 14. Để người khác phá: 111 phát hiện

**Mục tiêu.** Kiểm thử do chính người viết mã đặt ra chỉ hỏi những câu người đó đã nghĩ tới. Chặng này làm ngược lại: bốn lượt
rà soát, mỗi lượt chỉ có một việc là tìm cách làm hỏng chương trình. Một lượt cho lõi, một cho dịch vụ và kho, một cho giao diện,
một đối chiếu từng dòng của đề bài.

**Đã thử bao nhiêu.**

| Phép thử | Số ca |
|---|---|
| Giao, hợp, hiệu trên cặp dãy ngẫu nhiên | 273 769 cặp |
| Dãy nén Elias–Fano và VByte; phép giao chạy thẳng trên dãy nén | 51 067 dãy; 45 565 phép |
| Chuỗi truy vấn đúng cú pháp; sai cú pháp | 41 051; 247 591 |
| Truy vấn Boole; truy vấn xếp hạng, so với vét cạn | 45 264; 45 264 |
| Thêm, xóa, gộp đoạn | 13 361 bước |
| Đọc trong lúc luồng khác đang ghi | 28 168 phiên bản |
| Bộ ba từ để thử bất đẳng thức tam giác | 17 373 979 |
| Tệp chỉ mục bị làm hỏng có chủ ý | 4 818 |
| Giết tiến trình đang ghi; dừng giả lập ở từng thao tác đĩa | 28; 1 329 |

**Kết quả.** Không phép thử nào làm sai được các thuật toán đã chứng minh. Nhưng có 111 phát hiện ở những chỗ mà chứng minh không
nói tới: 8 nghiêm trọng, 39 vừa, 64 nhỏ, trong đó 109 cái tái hiện được. Đáng nói là lúc đó cả 421 ca kiểm thử đều đạt và đã đi qua
765 trên 774 nhánh của lõi.

**Tám lỗi nghiêm trọng.**

| Hiện tượng | Nguyên nhân | Sửa |
|---|---|---|
| Một PDF có ký hiệu toán làm cả lượt nạp báo lỗi, các tệp đứng sau bị bỏ | Phông chữ đổi ký hiệu thành nửa cặp ký tự thay thế, thứ không ghi được thành UTF-8 | `_tidy` thay nửa cặp lẻ; lỗi của tệp nào chỉ dừng ở tệp đó |
| Tệp có 40 000 dấu cách liền nhau làm cả ứng dụng đứng 8 đến 17 giây | Biểu thức `[^\S\n]+\n` thử lại từ từng dấu cách, tổng là O(n²) | Cắt cuối từng dòng bằng `rstrip`: 0,01 giây |
| Thay tệp kho mà giữ thư mục chỉ mục thì tìm ra sai bài, không cảnh báo | Chỉ mục chỉ nhớ số hiệu tài liệu, không nhớ mình thuộc kho nào | Mỗi kho có mã nhận dạng, ghi cả vào tệp kê khai của chỉ mục |
| Khôi phục tệp kho từ bản cũ thì mọi lượt nạp đều lỗi | Chỉ mục đi trước kho nên từ chối số hiệu mới | Thấy chỉ mục đi trước thì dựng lại |
| Nạp tệp xong, trang tự nhảy về Tài liệu, mất câu đang gõ | Lệnh chuyển trang chạy vô điều kiện, lời báo nằm trong trang đã đóng | Tách trạng thái nạp khỏi trang; chỉ chuyển khi người dùng còn ở đó |
| Gõ đúng "bình chữa cháy" lại được gợi ý "bình chưa cháy" | Kho nhỏ thiếu từ, mà từ vắng mặt bị coi là gõ sai | Đòi bằng chứng (mục 1 dưới đây) |
| Đặt dự án trong vài thư mục lồng nhau thì không khởi động được | Numba thêm tới 158 ký tự vào đường dẫn, vượt giới hạn 260 của Windows | `_unlimited` thêm tiền tố `\\?\` để bỏ giới hạn |
| Phần tìm mất 1,6 ms nhưng trả lời mất tới 409 ms (p95) | Mỗi đoạn trích dò lại từ khóa trong toàn văn | Lấy chỗ khớp từ chỉ mục vị trí (mục 2) |

### Ba lỗi đáng đào sâu

**1. Sửa oan người gõ đúng.** Quy tắc ở chặng 8 là: không có bằng chứng ngữ cảnh nào thì chấp nhận biến thể chỉ sai một chữ. Với
100 000 bài, từ đúng nào cũng có mặt, nên vắng mặt là dấu hiệu gõ sai. Với 9 bài thì ngược lại: đa số từ đúng đều vắng mặt. Phép đo
cũ chỉ chạy trên kho lớn nên không thấy. Đo lại trên 600 cụm từ thật, đúng chính tả, ở nhiều cỡ kho:

| Cỡ kho | Bị sửa oan, quy tắc cũ | Quy tắc mới |
|---|---|---|
| 9 bài mẫu | 69,5% | 0,2% |
| 20 bài | 17,3% | 0,5% |
| 200 bài | 1,8% | 0,2% |
| 2 000 bài | 0,3% | 0,0% |

Quy tắc mới (`_correct` trong `visearch/core/engine.py`) hỏi trước hết "chữ đã gõ là loại gì":

```python
if own_df:
    wrong = found >= (own + 1) * MIN_RATIO[best.distance]
elif is_syllable(word):
    wrong = found >= (2 if before or after else ENOUGH_EVIDENCE)
else:
    wrong = found > 0 or not _unaccented([word])
```

`own` là số tài liệu có từ đã gõ đứng cạnh các từ bên cạnh nó, `found` là số đó của từ định thay. Từ có trong kho chỉ bị thay khi từ
kia hơn 30 lần (khác dấu) hoặc 300 lần (khác một chữ). Từ vắng mặt nhưng viết đúng một âm tiết tiếng Việt thì phải có ít nhất hai tài
liệu làm chứng. Chỉ thứ không thể là chữ Việt, như "sáchh", mới bị thay dễ hơn.

Ý nghĩa: *không thấy* không phải là bằng chứng *không có*; nó mạnh hay yếu tùy cỡ kho. Và giữa hai loại sai, sửa oan tệ hơn im lặng:
người gõ sai mà không được nhắc thì tự nhìn lại, còn người gõ đúng mà bị nhắc thì mất tin vào ứng dụng.

**2. Tìm nhanh, trả lời chậm.** Bản cũ tách lại toàn văn mỗi kết quả thành âm tiết rồi so từng cái với từ khóa: phần tìm mất 1,6 ms,
mười đoạn trích mất 80,5 ms. Trong khi đó chỉ mục vị trí đã biết từ khóa là âm tiết *thứ mấy*. Việc còn lại chỉ là đổi "âm tiết thứ
i" thành "ký tự thứ mấy", và việc đó làm được trên cả mảng (`token_bounds` trong `visearch/core/snippet.py`):

```python
codes = np.frombuffer(normalized.encode("utf-32-le", "surrogatepass"), dtype=np.uint32)
inside = np.zeros(codes.size + 2, dtype=bool)
inside[1:-1] = _in_token()[np.minimum(codes, 0xFFFF)]
...
edges = np.flatnonzero(inside[1:] != inside[:-1])
return edges[::2], edges[1::2]
```

`inside[i]` cho biết ký tự có thuộc một âm tiết hay không. Âm tiết bắt đầu hoặc kết thúc đúng ở chỗ hai ký tự kề nhau khác loại, nên các
mép xen kẽ nhau: mép thứ nhất, thứ ba, thứ năm… là đầu, các mép còn lại là cuối. Hai ô thừa ở hai đầu mảng lo cho âm tiết nằm sát
mép văn bản. Kết quả: 7,0 ns mỗi ký tự thay vì 74,2.

**3. Đúng đặc tả mà vô ích.** 1 244 trên 1 650 đoạn trích dừng ngay tại từ khóa: tìm "bệnh viện" thì đoạn trích kết thúc ở "làm giám
đốc Bệnh viện …", đúng lúc người đọc cần biết bệnh viện nào. Đặc tả chỉ nói "cửa sổ chứa nhiều từ khóa nhất", mà cửa sổ đầu tiên đạt
mức đó luôn có từ khóa cuối nằm sát mép phải. Bản mới chọn nhóm chỗ khớp trước, đặt nó vào giữa, rồi lùi về đầu câu nếu gần đó có.

### Những phát hiện khác đáng nhớ

- Tệp có hai chuỗi liền dài 60 000 ký tự làm cây BK mất 25,5 giây để tính khoảng cách giữa chúng, và lặp lại mỗi lần khởi động. Từ
  dài hơn 64 ký tự nay không vào cây.
- Hết đĩa đúng lúc ghi: lần lưu sau coi tệp dở dang là tệp tốt, rồi xóa bản cũ còn lành.
- 15 trên 150 lượt nạp báo lỗi khi một chương trình khác đang mở tệp chỉ mục, dù tài liệu đã vào kho.
- Hàm chuẩn hóa NFC của Python chậm bậc hai trên Windows với văn bản hơn 2 triệu ký tự. Nay văn bản được cắt khúc trước khi chuẩn hóa.
- Word tự đổi ngoặc kép thẳng thành cong, nên cụm từ dán từ Word không được hiểu là cụm từ, và không ai báo cho người dùng.
- Ba trong năm ví dụ ở trang đầu cho 0 kết quả trên chính bộ tài liệu mẫu.
- Trang tìm ghi "tìm trong 1,24 ms" trong khi người dùng chờ 1 389 ms.
- Cố ý cấy 24 lỗi vào phần người dùng nhìn thấy: 15 lỗi không bị kiểm thử nào bắt, kể cả một lỗi làm lộ nhãn của người gán kia.

**Ý nghĩa.** Chứng minh trả lời câu "thuật toán có đúng với đặc tả không". Nó không trả lời "đặc tả có đúng là điều người dùng cần
không" (đoạn trích, gợi ý), cũng không trả lời "giả định của đặc tả có luôn đúng không" (đĩa đầy, tệp lạ, hai tiến trình). Hai câu sau
phải đem dùng thử mới biết.

---

## Chặng 15. Sửa, rồi kiểm lại chính phần vừa sửa

**Cách làm.** Mỗi phát hiện được sửa kèm một ca kiểm thử trượt trên mã cũ và đạt trên mã mới. Sau đó một lượt kiểm khác chạy lại từng
ca tái hiện, vì bản sửa cũng là mã mới và cũng có thể sai. Tính tới cuối dự án, bộ kiểm thử tăng từ 421 lên 827 ca.

**Hiệu ứng nuốt cú bấm.** Bản đầu dùng View Transitions của trình duyệt: nó chụp trang cũ, chụp trang mới rồi hòa hai tấm ảnh. Trong lúc
đó người dùng bấm vào *ảnh*, nên cú bấm mất. Thử 5 532 cú bấm quanh lúc chuyển trang thì mất 3 397. Cách thay thế, tên thường gọi là
FLIP, nằm trong `visearch/static/js/motion.js`: đo chỗ cũ, đổi trang ngay, đo chỗ mới, rồi cho *phần tử thật* chạy từ chỗ cũ về chỗ mới.

```js
const before = standing();
await update();
...
const [x, y, zoom] = [old.left - left, old.top - top, Math.min(1, old.size / size)];
const frames = { transform: [`translate(${x}px, ${y}px) scale(${zoom})`, "none"], transformOrigin: ["0 0", "0 0"] };
moves.push(element.animate(frames, { duration: 240, easing: "cubic-bezier(0.2, 0, 0, 1)" }));
```

Trang mới dùng được ngay từ khung hình đầu tiên, phần chuyển động chỉ là cách vẽ. Thử lại: mất 0 trên 5 672 cú bấm.

**Bản sửa đẻ ra lỗi mới.** Ba lỗi dưới đây không có ở bản đầu; lượt kiểm lại bắt được chúng.

| Bản sửa | Lỗi mới | Sửa tiếp |
|---|---|---|
| Đọc tệp TXT gõ bằng phông TCVN3 (.VnTime) | Tệp tiếng Pháp bị coi là .VnTime: "dû" thành "dỷ", "©" thành "â" | `_from_8_bit` đọc thử theo ba bảng mã rồi chọn cách cho ra nhiều âm tiết tiếng Việt hơn |
| Khóa thư mục kho để hai cửa sổ không ghi đè nhau | Kho bị chương trình khác khóa thì chờ 36,4 giây rồi báo sai nguyên nhân | `_why_not_opened` đọc mã lỗi của SQLite và nói đúng việc cần làm |
| Báo lỗi khi không mở được kho | Mở hỏng giữa chừng thì tệp khóa không được nhả, lần sau tưởng kho đang được dùng | `ExitStack`: mở tới đâu thì hẹn đóng tới đó |

```python
with ExitStack() as undo:  # mở được nửa chừng rồi gặp lỗi thì đóng lại những gì đã mở
    self._lock = FolderLock(folder)
    undo.callback(self._lock.release)
    ...
    undo.pop_all()
```

Lỗi ở bất kỳ dòng nào bên trong đều làm các lệnh đã hẹn chạy ngược từ cuối lên. Tới được `pop_all` nghĩa là mọi thứ đã mở xong, nên
bỏ hết các lệnh hẹn đó.

**Đọc tệp thật.**

| Trường hợp | Trước | Sau |
|---|---|---|
| DOCX có cột gộp dọc 400 hàng | 7 đến 13 giây, chữ trong ô bị đọc lặp 400 lần | 0,03 giây, mỗi ô đọc một lần |
| DOCX có 500 000 đoạn trống | 12 đến 18 giây | 1,0 giây; phần chữ quá 50 MB thì từ chối |
| Chữ trong hộp chữ, ô điều khiển nội dung, chữ chèn khi theo dõi thay đổi | Mất, không báo | Đọc đủ, đúng thứ tự |
| PDF mã hóa AES nhưng mở không cần mật khẩu | Báo là tệp hỏng | Đọc bình thường |
| Văn bản TCVN3 | Ra chữ sai | Tự chuyển và báo cho người dùng; nhầm 57 trên 248 956 dòng thử (0,023%) |

**Kiểm giao diện.** Bảy trang ở hai bề ngang 1280 và 375 điểm ảnh, trên Chrome và Edge. Các luồng thao tác chính nay là 33 ca chạy trong
trình duyệt thật (`tests/browser/scenarios.mjs`).

---

## Chặng 16. Đọc từng đột biến còn sống

**Vấn đề.** `experiments/mutation.py` cố ý làm sai 1 056 chỗ trong bảy mô-đun của lõi. Kiểm thử bắt được 945, còn 111 chỗ sai không ai
biết. Một đột biến còn sống có hai cách hiểu trái ngược: kiểm thử có lỗ hổng, hoặc chỗ sai đó không đổi câu trả lời nào. Con số
phần trăm không phân biệt được, nên phải đọc từng cái.

**Lỗ hổng thật.** Mười hai ca được viết thêm, trong đó có:

- *Nhiều tài liệu cùng điểm 0.* Từ có trong mọi tài liệu có ln(N/n) = 0, nên TF-IDF cho mọi tài liệu điểm 0 và thứ tự hoàn toàn do luật
  phá hòa quyết định (số hiệu nhỏ đứng trước). Chưa ca nào đi qua chỗ này.
- *Các cửa sổ hứa hẹn nhất toàn tài liệu đã xóa.* WAND xét trước 32 cửa sổ có cận cao nhất để ngưỡng lên nhanh. Nếu ở đó không còn tài
  liệu nào sống thì ngưỡng vẫn bằng 0 và lượt sau phải lo tất cả.
- *Từ chỉ xuất hiện ở đoạn chỉ mục sau*, và *cách chọn đầu câu của đoạn trích*.

Không ca nào lộ ra lỗi trong mã, nhưng từ nay ai sửa hỏng những chỗ đó thì sẽ biết ngay. Ngoài ra có ba điều kiện mà làm sai cũng không
đổi gì, vì chúng thừa: bỏ khỏi lõi.

**Chạy lại:** 974 trên 1 050 bị bắt. 76 cái còn lại đã đọc hết và xếp loại:

| Vì sao không làm sai câu trả lời | Số |
|---|---|
| Hai vế của phép so sánh không bao giờ bằng nhau, hoặc khi bằng nhau thì hai nhánh cho cùng kết quả | 30 |
| Chỉ làm thừa việc hoặc cấp thừa bộ nhớ | 18 |
| Giá trị canh, hoặc giá trị không ai đọc | 16 |
| Tham số về tốc độ và trình bày | 7 |
| Lời tự kiểm hai dãy dài bằng nhau, luôn đúng | 5 |

**Ý nghĩa.** Độ phủ nói dòng nào đã *chạy*, đột biến nói dòng nào đã được *kiểm*. Hai con số này khác nhau: trước chặng này độ phủ đã
gần 99% mà vẫn còn những chỗ sửa sai không ai hay.

---

## Chặng 17. Đo chính thức, và những lần đo sai

**Mục tiêu.** Mọi con số trong báo cáo phải đo trên cùng một bản mã, lúc máy rảnh, bằng tập lệnh có trong kho mã.

**Bốn lần đo sai.** Cả bốn đều sai ở phép đo, không phải ở chương trình, và cả bốn đều cho ra những con số trông rất bình thường.

1. *Máy đang bận.* Lượt đo đầu của E5 chạy đúng lúc chương trình khác chiếm bộ xử lý. Từ đó chỉ nhận lượt đo khi cả máy bận dưới 19%,
   tức gần như chỉ có tiến trình đo (một luồng trên tám là 12,5%).
2. *Đo đồng hồ của Windows thay vì đo chương trình.* Truy vấn qua REST mất khoảng 30 ms, trong khi lõi trả lời chưa tới 1 ms. Phần
   chênh là do phép đo mở kết nối mới cho từng truy vấn, mà Windows đánh thức bên đang chờ theo nhịp 15,6 ms. Trình duyệt thật giữ kết
   nối mở, nên phép đo cũng phải giữ. Số đúng là 4,70 ms.
3. *So một bản mã với chính nó.* E7 so bản có và không có bộ đếm tham chiếu bằng cách đổi cờ biên dịch trước khi nạp lõi. Nhưng một
   tệp dùng chung đã nạp lõi từ trước, nên hai giai đoạn chạy cùng một mã. Sửa: nạp muộn, và tự dừng nếu lõi đã nạp sớm:

   ```python
   assert not any(name.startswith("visearch") for name in sys.modules), "lõi đã nạp rồi thì không đổi được cờ nữa"
   ```

4. *Số đúng, câu chữ sai.* Lời văn của báo cáo viết trước khi có số chính thức. Khi số mới về, bốn câu không còn đúng:

| Thí nghiệm | Câu đã viết | Số đo nói gì |
|---|---|---|
| E1 | Thời gian trộn không đổi khi B dài hơn A | Giảm dần rồi chững lại: 0,792 ms khi hai dãy bằng nhau, 0,073 ms khi lệch 4 096 lần |
| E2 | Chi phí đổi xâu bit về danh sách lấn át phần lợi | Xâu bit vẫn thắng từ mật độ khoảng 1/256, kể cả khi phải đổi về danh sách |
| E5 | Bộ tối ưu có lúc thiệt vài phần trăm mili giây | Trung vị của phần thiệt là 0,13 ms, nhiều nhất 1,2 ms |
| E6 | Boole đạt yêu cầu với khoảng cách lớn | 6,23 ms so với mức 10 ms: đạt, nhưng không xa |

Nay số trong báo cáo được đọc thẳng từ `experiments/results/` lúc dựng, nên không thể chép sai. Câu chữ thì vẫn phải người đọc lại
sau mỗi lần đo.

**Kết quả so với đề bài** (100 000 văn bản). Các mốc thời gian trong chặng này về sau được đo lại theo quy tắc chặt hơn, xem chặng 20:

| Đề yêu cầu | Đo được |
|---|---|
| Boole trùng vét cạn ở 2 000 truy vấn | 2 000 |
| WAND trùng vét cạn ở 1 000 truy vấn | 1 000 với BM25, 1 000 với TF-IDF |
| Boole: trung vị dưới 10 ms | 6,23 ms |
| Top 10: trung vị dưới 30 ms, p95 dưới 200 ms | 0,449 ms và 1,30 ms |
| Trung vị không chậm quá 5 lần Lucene qua Pyserini | 0,80 lần; so với riêng máy ảo Java: 1,85 lần |
| Chỉ mục nén không lớn quá 1,5 lần Lucene | 0,886 lần |

**Hai vòng tối ưu, đo lại trên cùng 1 000 truy vấn** (riêng Python thuần: 5 truy vấn):

| Bản | Trung vị (ms) | Tài liệu phải chấm, trung vị |
|---|---|---|
| Python thuần | 2 462 | 3 547 |
| Biên dịch bằng Numba | 1,691 | 2 271 |
| Bỏ nhánh rẽ và bộ đếm tham chiếu trong vòng lặp nóng | 0,632 | 2 271 |
| Cận trên theo cửa sổ 16 tài liệu | 0,214 | 99 |

Vòng thứ nhất làm mỗi bước rẻ đi mà số bước giữ nguyên; vòng thứ hai bớt số bước. Profiler quyết định thứ tự: sau vòng một, 83% thời
gian nằm trong `_wand`, nên muốn nhanh nữa thì chỉ còn cách chấm ít tài liệu hơn.

---

## Chặng 18. Mỗi tính năng giúp được bao nhiêu

**Câu hỏi.** Có tính năng chưa chắc có ích. `experiments/run_features.py` (E13) lấy 1 500 truy vấn tìm bài đã biết, gõ theo bốn cách,
rồi bật và tắt từng tính năng. Mỗi ô là tỷ lệ truy vấn có bài cần tìm trong mười kết quả đầu; trong ngoặc là MRR@10.

| Người dùng gõ | Tính năng | Tắt | Bật |
|---|---|---|---|
| Đủ dấu | BM25 thay cho TF-IDF | 21,9% (0,116) | 92,3% (0,834) |
| Đủ dấu | Cộng điểm khi tên bài khớp | 90,1% (0,776) | 92,3% (0,834) |
| Đủ dấu | Chịu lỗi, sai 1 chữ | 92,3% (0,834) | **88,3% (0,773)** |
| Không dấu | Tìm cả từ có dấu | 55,7% (0,474) | 88,6% (0,784) |
| Sai một chữ | Chịu lỗi, sai 1 chữ | 69,8% (0,528) | 78,8% (0,669) |
| Sai một chữ | Theo câu gợi ý | 69,8% (0,528) | 80,4% (0,672) |
| Quên bật bộ gõ | Theo câu gợi ý | 57,8% (0,490) | 90,0% (0,802) |

**Quyết định rút ra từ bảng.**

- *Chịu lỗi tắt sẵn.* Nó giúp người gõ sai nhưng làm hại người gõ đúng, vì những từ gần giống chen vào kết quả.
- *Câu gợi ý bật sẵn.* Nó giúp người gõ sai ngang mức đó, còn người gõ đúng hầu như không bị làm phiền (sửa oan 0,3%, E12). Hơn nữa
  người dùng tự quyết định có bấm hay không.
- *BM25 là mặc định.* TF-IDF của đề bài không xét độ dài văn bản nên bài càng dài càng dễ lên đầu. TF-IDF vẫn có trong tùy chọn để so sánh.
- *Gõ không dấu là cách dùng thật*, không phải phần phụ: 88,6% so với 92,3% khi gõ đủ dấu.

**Chuẩn bị nhãn cho N4.** Đề yêu cầu ít nhất 50 truy vấn có nhãn do hai người gán độc lập. Phần máy làm được đã xong:

- 60 truy vấn, mỗi truy vấn kèm một câu nói rõ người tìm cần gì, để hai người hiểu giống nhau;
- danh sách phải gán gộp mười kết quả đầu của ba cấu hình ViSearch và của Lucene, trộn ngẫu nhiên và không ghi hệ thống nào tìm ra,
  trung bình 19,7 tài liệu mỗi truy vấn, 1 179 nhãn mỗi người;
- trang Đánh giá chỉ cho mỗi người thấy nhãn của mình; `experiments/quality.py report` tính kappa, Precision@10, MAP, nDCG@10 và
  khoảng tin cậy, rồi báo cáo tự nhận số mới khi dựng lại.

Đường ống này đã chạy thử trọn vẹn bằng nhãn giả ở ngoài kho mã, chỉ để chắc rằng nó chạy. Nhãn giả không có mặt ở đâu trong bài nộp, và
báo cáo ghi rõ N4 **chưa xong**. Máy không thể thay hai người: kappa đo mức hai *người* đồng ý với nhau.

---

## Chặng 19. Đóng gói: chạy được trên máy không phải của mình

**Mục tiêu.** Người chấm tải mã về, gõ một lệnh, và dùng được. Cách kiểm duy nhất đáng tin là làm đúng như họ: nhân bản kho mã vào một thư
mục lạ, tên có dấu và có dấu cách, rồi chạy.

**Windows, thư mục mới tinh.** `python run.py`: 60,5 giây từ lúc gõ lệnh tới lúc tìm được, gồm cả tải gói và biên dịch ra mã máy. Từ lần
thứ hai, bấm đúp `run.bat`: 2,5 giây.

**Ba tình huống làm `run.py` bản đầu chết.**

| Tình huống | Chuyện xảy ra | Sửa |
|---|---|---|
| Lệnh `python` trên Windows là bản của MSYS2 | Môi trường dựng ra có cấu trúc khác, và không cài được Numba | Thử từng bản Python có trên máy, dùng bản hợp đầu tiên |
| Ubuntu mới cài, chưa có gói `python3-venv` | Báo "kiểm tra kết nối Internet", sai hẳn nguyên nhân | Nói đúng lệnh phải chạy: `sudo apt install python3-venv` |
| Lần cài trước dừng giữa chừng | Môi trường có Python mà chưa có pip, nên lần nào chạy lại cũng hỏng | Chưa có pip thì dựng lại từ đầu |

Tình huống đầu có thật ngay trên máy dùng để làm dự án. Mọi lần chạy trước đều dùng sẵn một môi trường đã dựng, nên không ai thấy.
Bản Python hợp hay không được hỏi bằng chính nó:

```python
SUITABLE = (
    "import os, sys, sysconfig; sys.exit(sys.version_info < (3, 12) or "
    "os.name == 'nt' and not sysconfig.get_platform().startswith('win-'))"
)
```

Bản của MSYS2 tự nhận là `mingw_x86_64`, bản 32 bit tự nhận là `win32`; chỉ bản thường mới bắt đầu bằng `win-`.

**Linux.** Trên Ubuntu 24.04, cũng từ một bản nhân bản mới: `run.py` tự chuyển từ Python 3.12 của hệ thống, vốn thiếu phần tạo môi trường,
sang một bản 3.13 khác trên máy, và sẵn sàng sau 68 giây. Bộ kiểm thử chạy trên bốn bản Python từ 3.12 tới 3.15: mỗi bản 782 ca đạt, 45
ca bỏ qua vì máy đó không có Node.

**Docker.** Cũng dựng từ bản nhân bản sạch: ảnh 646 MB, dựng mất 78 giây. Lõi được biên dịch ngay lúc dựng ảnh, nhờ vậy `docker compose up`
sẵn sàng sau 3 giây. Ứng dụng trong ảnh chạy bằng một người dùng thường, không phải root. Tắt rồi mở lại, 9 tài liệu đã nạp vẫn còn, vì
kho nằm ở một ổ riêng chứ không nằm trong ảnh.

**Còn chưa ai kiểm.** Ghi ra đây để không ai tưởng là đã xong:

- nhãn của người cho N4;
- GitHub Actions: cấu hình đã có, chưa chạy lượt nào lúc viết chặng này (đã chạy ở chặng 21);
- nhiều tệp thật từ Word, LaTeX và máy quét (tệp thử phần lớn do chương trình tạo ra);
- Firefox, Safari và phần mềm đọc màn hình;
- mất điện thật (mới chỉ giết tiến trình và giả lập lỗi đĩa).

---

## Chặng 20. Soạn slide, và hai lỗi trong cách đo

**Mục tiêu.** Bộ slide nộp kèm báo cáo: `docs/trinh-bay.typ`, 17 trang, dựng cùng lệnh với báo cáo và đọc cùng tệp kết quả, nên hai bên
không thể ghi hai con số khác nhau. (Chặng 22 thay bộ này bằng tệp PowerPoint.)

**Phát hiện khi đặt một tấm ảnh cạnh một bảng số.** Trang 2 dùng ảnh màn hình của truy vấn "chien dich dien bien phu", trên đó ứng dụng tự
ghi "trả lời trong 68,8 ms". Bảng E6 thì nói truy vấn xếp hạng mất chưa tới 1 ms. Cả hai đều đúng. Khoảng cách giữa chúng chỉ ra hai lỗi:

1. *Thiếu mất cách gõ phổ biến nhất.* E6 chỉ đo truy vấn đủ dấu. Một âm tiết không dấu phải gộp danh sách của mọi dạng có dấu rồi mới chấm
   điểm được, nên chậm hơn hẳn. Nay E6 có dòng riêng cho nó: trung vị 4,40 ms, p95 11,9 ms. Vẫn cách xa mức 30 và 200 ms của đề, nhưng gấp
   hơn chín lần con số mà báo cáo từng đưa ra như thể đúng cho mọi truy vấn.
2. *Chú thích nói một đằng, mã làm một nẻo.* Tập lệnh đo ghi "mọi truy vấn đều được tính lại từ đầu", nhưng chỉ xóa bộ nhớ đệm trước mỗi
   lượt 1 000 câu. Trong cùng một lượt, câu sau hưởng những từ mà câu trước đã tính.

Đo nhanh hai cách trên cùng các truy vấn, trung vị tính bằng ms:

| Truy vấn | Xóa bộ đệm trước mỗi lượt | Xóa trước từng câu |
|---|---|---|
| BM25, đủ dấu | 0,434 | 0,446 |
| BM25, không dấu | 1,63 | 4,46 |
| Boole, 600 câu đầu | 8,88 | 10,5 |

Với câu đủ dấu thì gần như không khác. Với câu không dấu thì gần gấp ba. Nếu chỉ thêm dòng mới vào bảng mà không để ý tới bộ đệm, báo cáo
sẽ có thêm một con số đẹp hơn sự thật.

**Sửa.** Mọi thí nghiệm tốc độ dùng chung hàm `per_query` trong `experiments/common.py`, nên chỉ sửa một chỗ:

```python
for times in passes:
    for i, query in enumerate(queries):
        reset()
        times[i] = run(query)
```

Đây là cách đo bất lợi nhất cho ViSearch: người dùng thật được hưởng bộ nhớ đệm, còn phép đo thì không. Bộ nhớ đệm truy vấn của Lucene vốn đã
tắt, nên phép so E8 nay cũng công bằng hơn. E5 đến E9 được đo lại lúc máy rảnh:

| | Chặng 17 | Quy tắc mới |
|---|---|---|
| Boole, trung vị | 6,23 ms | 6,93 ms |
| BM25, trung vị và p95 | 0,449 và 1,30 ms | 0,467 và 1,46 ms |
| BM25 không dấu, trung vị và p95 | chưa đo | 4,40 và 11,9 ms |
| So với Lucene qua Pyserini | 0,80 lần | 0,83 lần |
| So với riêng máy ảo Java | 1,85 lần | 1,90 lần |
| Hai vòng tối ưu, trung vị | 1,691 rồi 0,632 rồi 0,214 ms | 1,758 rồi 0,649 rồi 0,231 ms |

Mọi kết luận giữ nguyên, kể cả hai chỗ Lucene nhanh hơn: truy vấn một âm tiết, và p95. Hai ảnh màn hình cũng được chụp lại khi máy chủ đã
chạy một lúc. Ảnh cũ chụp ngay lúc vừa mở, khi trình duyệt còn đang tranh máy.

**Ý nghĩa.** 827 ca kiểm thử không bắt được lỗi này, vì chúng hỏi "kết quả có đúng không" chứ không hỏi "phép đo có đo đúng việc người dùng
làm không". Câu thứ hai chỉ trả lời được bằng cách đem số đo so với thứ hiện ra trên màn hình.

---

## Chặng 21. Lên GitHub, và một lỗi mà 33 kịch bản bỏ sót

**Mục tiêu.** Đưa toàn bộ dự án lên kho công khai, rồi làm đúng như một người lạ: tải về, chạy một lệnh, dùng thử.

**GitHub Actions.** Lượt chạy đầu tiên đạt cả tám việc:

| Việc | Thời gian |
|---|---|
| Kiểm thử trên Ubuntu, Python 3.12 và 3.13 | 2 phút 8 và 1 phút 51 giây |
| Kiểm thử trên Windows, Python 3.12 và 3.13 | 3 phút 26 và 3 phút 15 giây |
| Độ phủ nhánh của lõi, từ 85% trở lên | 2 phút |
| Kiểm truy cập ngoài mảng | 1 phút 39 giây |
| Lean: dựng lại chứng minh, so mô hình với mã Python | 41 giây |
| Docker: `docker compose up --build` rồi gọi thử | 49 giây |

**Bản tải về từ GitHub.** Trên một máy Linux chưa từng có dự án, ứng dụng trả lời sau 25 giây kể từ lúc gõ `python run.py`. Cả bộ kiểm thử
đạt, lần này gồm cả các kịch bản trình duyệt, vì máy này có Node.

**Lỗi tìm thấy.** Một kịch bản mới bắt chước người dùng: xem kết quả xong, bấm "Tìm kiếm", rồi gõ câu khác. Không chữ nào vào ô. Con trỏ vẫn
nằm ở thẻ vừa bấm, phải bấm thêm vào ô mới gõ được. Đi từ trang Tài liệu sang thì lại gõ được ngay.

Khác biệt nằm ở cách Vue đổi trang. Từ trang khác sang, trang tìm được dựng mới nên `onMounted` chạy và đặt con trỏ vào ô. Từ trang kết quả về
trang tìm trống thì vẫn là trang ấy, chỉ địa chỉ đổi, nên `onMounted` không chạy lần nữa. Sửa: đặt con trỏ trong một hàm, gọi ở cả hai chỗ.

```js
function invite() {
  if (!searched.value && !matchMedia("(pointer: coarse)").matches) input.value.focus();
}
```

33 kịch bản cũ không thấy lỗi vì kịch bản nào cũng bấm vào ô trước khi gõ. Người viết kiểm thử biết ô nằm ở đâu và biết phải bấm, còn người dùng
thì cứ thế gõ. Kịch bản thứ 34 kiểm đúng chỗ con trỏ đang đứng; nó báo lỗi trên bản cũ và đạt trên bản sửa.

**CI bắt thêm một lỗi trong chính bản sửa.** Kịch bản mới đạt trên máy của nhóm và trên Windows, nhưng hỏng trên Ubuntu. Máy chủ Ubuntu không có
chuột, mà điều kiện viết lúc đầu là "có con trỏ chính xác" (`pointer: fine`), nên người chỉ dùng bàn phím bị bỏ rơi. Ý định ghi trong chú thích
là "trừ màn hình chạm", vậy điều kiện đúng phải là `not (pointer: coarse)`. Đây là lần đầu GitHub Actions tìm ra lỗi mà máy của nhóm không thấy.

**Hai lần báo động giả.** Cùng kịch bản đó còn cho hai kết quả lạ, và cả hai là lỗi của kịch bản:

- Một tệp tên có dấu biến mất khi nạp. Ghi lại mọi yêu cầu gửi đi thì thấy trình duyệt không hề trao tệp ấy cho trang, vì máy thử không đặt bảng
  mã UTF-8. Đặt lại thì tệp vào kho bình thường.
- Cứ cách một truy vấn lại rơi về trang trống. Kịch bản gõ và bấm Enter trong vài mili giây sau cú bấm thẻ, trước khi trang kịp đổi. Người không
  gõ nhanh như vậy được.

**Ý nghĩa.** Kiểm thử chỉ trả lời câu hỏi mà người viết nghĩ ra. Lần nào thử một con đường mới, chưa ai đi, cũng nên coi kết quả lạ là thật cho tới
khi chỉ ra được nó đến từ đâu: trong ba điều lạ lần này, hai là do phép thử, một là lỗi mà người dùng nào cũng sẽ gặp.

---

## Chặng 22. Slide, lời nói và báo cáo Word: ba tệp, một nguồn số

**Mục tiêu.** Ba tệp để đứng trước hội đồng: slide PowerPoint có ảnh chụp thật của ứng dụng, tệp lời nói chia cho bốn người, báo cáo dạng Word.
Ba tệp phải khớp nhau từng con số, kể cả sau khi đo lại.

**Slide và lời nói sinh ra từ cùng một chỗ.** Mỗi slide là một hàm vẽ, đứng ngay dưới lời nói của chính nó:

```python
@scene(
    3, "ca-2", "Đọc lại cả kho, rồi so từng bài",
    f"ViSearch trả lời trong **{num(FAST['ms'], 1)} mili giây**. Chương trình đối chứng đọc lại cả kho, …",
    f"Đặt hai danh sách cạnh nhau, so từng bài một: **trùng cả {FOUND} bài, thừa 0, thiếu 0**.",
)
def compare(p: Page) -> None:
```

Câu đầu nói lúc slide vừa hiện, mỗi câu sau ứng với một lần bấm. Hai bên lệch nhau thì không dựng được tệp:

```python
if page.time.clicks != len(one.say) - 1:
    raise SystemExit(f"Slide {number} ({one.key}) có {page.time.clicks} lần bấm nhưng {len(one.say) - 1} lời.")
```

Tệp lời nói đọc cùng danh sách đó, lấy ảnh thu nhỏ do chính PowerPoint xuất. Báo cáo vẫn viết bằng Typst; pandoc đọc thành cây văn bản, rồi
`docs/report.py` đánh số và ghi ra Word: công thức là công thức sửa được, tham chiếu là trường tự cập nhật.

**Bốn lỗi lộ ra khi làm hồ sơ.**

1. *Lời khuyên sai.* Ảnh PNG đổi đuôi thành `.txt` bị trả lời "không nhận ra bảng mã, hãy lưu với UTF-8". Làm theo cũng vô ích. Bộ đọc nay tìm
   ký tự điều khiển trước khi giải mã, nên nói đúng: nội dung không phải văn bản.
2. *Nhận công quá tay.* Bản nháp gắn nhãn "đã kiểm bằng Lean" cho cả định lý 6.1. Đối chiếu với thư mục `lean/` thì Lean chỉ kiểm 6.2.
3. *Một số, hai cách ghi.* Trung vị 4,395 ms thành 4,39 trên slide và 4,40 trong báo cáo, vì hai thư viện làm tròn khác nhau. Nay cả hai làm tròn
   trên chính số thập phân đã ghi trong tệp kết quả, nửa thì lên.
4. *Tệp Word mất công thức.* Thả chính báo cáo này vào ứng dụng thì mọi công thức biến mất, câu trong đoạn trích bị khuyết. Bộ đọc DOCX chỉ lấy
   chữ thường (`w:t`) mà công thức nằm trong `m:oMath`. Nay công thức được viết trên một dòng, ví dụ `O(n^2/2)`.

Lỗi 1 và 4 có ca kiểm thử riêng, tổng số ca lên 830.

**Chỉ Word thật mới cho thấy.** Các công cụ khác đều báo tệp hợp lệ, nhưng mở bằng Word thì "log n" dính thành "logn", công thức một mình trong ô
bảng bị kéo vào giữa, dòng mã dài bị gãy. Sửa xong thì báo cáo từ 43 còn 39 trang, vừa mức 25 đến 40 của đề. Vì vậy mỗi lần dựng đều xem lại
bằng Word và PowerPoint thật, từng trang.

**Bớt lời.** Bản nháp đầu nói hết 20 phút, bản sau 12 phút rưỡi, vẫn dài. Bản cuối chỉ trả lời hai câu: dùng ứng dụng ra sao, và làm sao biết nó
trả lời đúng. Phần toán còn lại thành 12 slide ẩn, mở từ trang câu hỏi lúc hỏi đáp. Cắt quá tay cũng hỏng: bản 5 phút nói "xét đúng theo định
nghĩa" mà không nói định nghĩa là gì, nên phải trả lại cây truy vấn và thêm một bảng chân trị.

**Một ca làm trọn.** `experiments/run_case.py` trả lời câu `("toán học" OR "vật lý") AND nobel AND NOT "hóa học"` bằng hai cách. ViSearch tra chỉ
mục, mất 12,9 ms. Hàm `holds` viết thẳng định nghĩa của từng phép, mở cả 100 000 bài, mất 66 giây. Hai bên cùng ra 263 bài, thừa 0, thiếu 0. Năm
bài thật cho thấy vì sao một bài được nhận hay bị loại:

| Bài | “toán học” (p) | “vật lý” (q) | nobel (r) | “hóa học” (s) | (p ∨ q) ∧ r ∧ ¬s |
|---|---|---|---|---|---|
| John Forbes Nash Jr. | 1 | 1 | 1 | 0 | nhận |
| Huy chương Fields | 1 | 0 | 1 | 0 | nhận |
| Marie Curie | 1 | 1 | 1 | 1 | loại |
| Leonhard Euler | 1 | 1 | 0 | 0 | loại |
| Đại học Harvard | 0 | 0 | 1 | 0 | loại |

Ca này lâu hơn mốc 10 ms của đề. Mốc đó tính cho trung vị của 2 000 câu Boole, đo được 6,93 ms; câu này có ba cụm từ, mỗi cụm phải so thêm vị trí
từng chữ. Tệp lời nói ghi sẵn điều đó để người nói không bị bất ngờ. Tập lệnh nhận câu hỏi bất kỳ, nên thầy cô có thể tự đổi câu rồi chạy lại.

**Không ghi đè công sức của người.** Nhóm sẽ sửa tay các tệp này. Office tăng số `revision` mỗi lần lưu, còn bản dựng bằng máy luôn là 1, nên
`docs/build.py` thấy số lớn hơn 1 thì dừng và yêu cầu đổi tên tệp trước.

**Thử nhánh chưa ai đi.** Nhãn của hai người chưa có, nên những câu về nDCG trong báo cáo và slide chưa từng được dựng. Chúng được thử bằng số giả
trong một bản sao ngoài dự án rồi bỏ đi. Nhờ vậy lộ ra một dấu chấm phẩy bị Typst nuốt mất; nếu không thử, lỗi sẽ hiện ra đúng hôm chấm xong.

**Còn chưa ai kiểm.** Slide mới mở bằng PowerPoint trên Windows, chưa thử trên máy Mac hay Google Slides. Bảy phút là ước tính theo tốc độ 200 âm
tiết một phút, chưa ai nói thử bằng đồng hồ.

**Ý nghĩa.** Tài liệu cũng là một phép thử. Bốn lỗi trên không ca kiểm thử nào bắt được, vì chỉ khi phải giải thích sản phẩm cho người khác, hoặc
đem chính tệp của mình thả vào, mới có người đi con đường ấy.

---

## Chặng 23. Bản trực tuyến: đưa cả máy chủ vào trình duyệt

**Mục tiêu.** Một đường link mở ra là dùng được, không cài gì, không cần mật khẩu.

**Vì sao không thuê máy chủ.** Gói miễn phí thường chỉ có 512 MB bộ nhớ. Chạy thử trong Docker với đúng giới hạn ấy: 10 000 bài chiếm 448 MB,
30 000 bài thì hết bộ nhớ. Máy miễn phí còn ngủ khi vắng khách. Và ứng dụng này cho người dùng xóa tài liệu, đưa lên mạng cho mọi người thì phải
thêm đăng nhập. Chạy ngay trong trình duyệt của người xem thì cả ba chuyện đều hết: mỗi người có một kho riêng, xóa cũng không ảnh hưởng ai.

**Cách làm.** Pyodide là Python dịch sang WebAssembly. `pages/worker.js` mở nó trong một luồng riêng, `pages/server.py` nạp đúng ứng dụng FastAPI
đang có rồi đưa từng yêu cầu của giao diện vào thẳng đó. Giao diện vẫn gọi `fetch("/api/...")` như cũ; `pages/page.js` chuyển lời gọi ấy sang
luồng kia thay vì ra mạng. Thư mục `visearch` không phải sửa dòng nào.

**Bù lại phần mã máy.** Trình duyệt không có Numba nên lõi chạy như Python thường, một truy vấn khó mất tới 3 giây. Đo từng hàm thì hơn nửa thời
gian nằm ở bốn phép toán bit viết theo kiểu mã máy. Viết lại bốn hàm ấy bằng số nguyên của Python thì nhanh hơn 3 đến 5 lần:

```python
def read_bits(words, pos, width):
    pair = int(words[pos >> 6]) | int(words[(pos >> 6) + 1]) << 64
    return pair >> (pos & 63) & (1 << width) - 1
```

Hai cây BK của phần chịu lỗi gõ thì dựng sẵn rồi gửi kèm: trang mở trong 7,4 giây thay vì 73 giây, chưa kể lúc tải. Với kho thử 2 009 tài liệu,
trung vị thời gian trả lời là 22 ms cho truy vấn Boole, 111 ms cho cụm từ, 148 ms khi gõ không dấu, 0,8 giây khi cho sai hai chữ.

**Lỗi tìm thấy.**

1. *Thêm tệp thì báo "không đọc được yêu cầu".* JavaScript đưa nội dung sang Python dưới dạng `memoryview`, còn bộ đọc biểu mẫu đòi `bytes`. Tìm
   và đọc không có nội dung gửi kèm nên vẫn chạy, chỉ lộ khi thử đúng việc thêm tệp.
2. *Hỏng mà không báo.* Cho hỏng lần lượt từng tệp mà trang phải tải thì có một tệp làm trang chờ mãi: mã máy của Python. Pyodide gặp lỗi ở đó chỉ
   ghi một dòng cảnh báo. Trình duyệt đời cũ, không dịch được tệp này, sẽ rơi đúng vào cảnh ấy. Nay cả mười kiểu hỏng đã thử đều có lời báo.
3. *Bấm một nút, cả trang đứng 41 giây.* Nút "Gộp thành một đoạn" ở trang Quản trị phải giải mã rồi nén lại từng số của cả kho, việc chỉ hợp với
   mã máy. Mọi yêu cầu khác xếp hàng sau nó. Bản trực tuyến nay trả lời ngay rằng việc này cần bản cài trên máy.
4. *Ứng dụng lên được 18 giây thì bị trang khác đè.* Mục Pages của kho đang chọn nguồn là một nhánh, nên GitHub cũng tự dựng README thành trang web
   và đưa lên sau. Chỉ phát hiện vì sau khi thấy trang chạy vẫn kiểm lại từng tệp. README ghi rõ phải chọn nguồn nào.

**Bằng chứng.** `tests/test_pages.py` dựng một kho rồi gửi cùng 25 yêu cầu tới cả hai bản, từ tìm kiếm, nạp tệp, xóa tới gán nhãn. Bỏ số đo thời gian
ra, mọi câu trả lời giống nhau từng ký tự. Một kịch bản khác mở trang đã dựng bằng Chrome, đặt trong thư mục con như trên GitHub, và làm trọn các
việc của người dùng. GitHub chạy cả hai trước mỗi lần thay trang; không đạt thì trang cũ giữ nguyên. Mở chính link công khai bằng Chrome: lần đầu
tải 20 MB, 8,9 giây sau thì dùng được; tệp 120 trang nạp mất 2,2 giây.

**Còn chưa ai kiểm.** Mới thử bằng Chrome trên máy tính. Firefox, Safari và điện thoại thật thì chưa.

**Ý nghĩa.** Ứng dụng không biết mình đang chạy ở đâu, vì từ đầu lõi không đụng tới mạng, còn giao diện chỉ nói chuyện qua một tệp `api.js`. Chỗ
nối càng hẹp thì càng dễ thay cả nửa bên kia.

---

## Chặng 24. Giao diện: thiết kế lại cho người mới gặp lần đầu

**Mục tiêu.** Giao diện ở chặng 10 chạy đúng nhưng nhìn khô, và đòi người dùng biết sẵn nhiều thứ: phải thuộc AND, OR, NOT mới hỏi được câu có điều
kiện, phải tìm rồi lựa mới mở được một bài đã biết tên, mở lại trang thì gõ lại từ đầu.

**Đã đổi.**

| Trước | Nay |
|---|---|
| Phải viết AND, OR, NOT và dấu ngoặc | Điền ba ô "Phải có", "Có ít nhất một", "Không được có". Truy vấn hiện ra ngay trong ô tìm, dùng vài lần là quen cú pháp |
| Muốn mở một bài phải tìm rồi lựa | Đang gõ đã thấy tên các bài khớp, chọn là mở thẳng |
| Mở lại trang là trống | Nhắc những câu vừa tìm có kết quả, xóa được |
| Trên điện thoại phải cuộn hết kết quả mới tới phần giải thích | Phần giải thích là một dòng ngay trên kết quả, bấm thì mở ra |
| Toàn văn hiện nguyên một khối chữ | Dòng ngắn đứng đầu khối được trình bày thành tiêu đề mục |
| Ô "Hiệu ứng chuyển động" ở chân trang, chỉ có nền sáng | Bỏ ô ấy: hiệu ứng, nền sáng hay nền tối đều theo cài đặt của máy |

**Gợi ý trong 100 000 tên bài mà không cần cây tiền tố.** Nối mọi tên đã bỏ dấu thành một chuỗi, mỗi tên đứng sau một dấu xuống dòng. Tên bắt đầu
bằng "da n" là chỗ có `"\nda n"`, tên có một từ bắt đầu như vậy là chỗ có `" da n"`; chỉ cần quét chuỗi ấy hai lượt:

```python
for part in ("\n" + needle, " " + needle):
    if len(found) < limit:
        found |= dict.fromkeys(sorted(names.find(part), key=names.length))
```

Lần hỏi đầu mất 0,3 giây để đọc tên từ SQLite, các lần sau trung vị 4 ms. Danh sách tên phải đọc lại khi kho đổi, nên nó mang theo phiên bản của
kho, ghi **trước** khi bắt đầu đọc. Ghi sau khi đọc xong thì bài nào được thêm đúng lúc đang đọc sẽ không bao giờ hiện ra trong gợi ý. Có một ca
kiểm dựng lại đúng tình huống đó.

**Ba ô điều kiện cũng phải hiểu người gõ.** Gõ `cối xay, or, ?` vào ô "Không được có" thì được `NOT "cối xay" AND NOT or`: cụm nhiều tiếng vào ngoặc
kép, chữ `or` viết thường là một từ như mọi từ, còn dấu `?` không phải từ nào nên bị bỏ.

**Lỗi chỉ thấy khi xem lại đoạn quay.** Quay màn hình một lượt dùng thử rồi xem từng khung thì lộ ra ba chỗ mà không kịch bản nào báo: ba ô điều
kiện còn giữ chữ của câu trước sau khi ô tìm đã sang câu khác, dòng "giao" trong bảng "Từng bước tính" để trống cột "Cách tính", và một thanh cuộn xám
nằm lạc trên nền xanh ở Windows và Linux. Cả ba đã sửa, hai chỗ đầu nay có kiểm thử.

**Bằng chứng.** Năm kịch bản mới trên trình duyệt thật, tổng cộng 39. GitHub Actions hai lần báo trang trắng ở hai kịch bản khác nhau, chỉ trên máy
Windows, lượt chạy sau lại đạt. Lời báo khi ấy chỉ nói trang trống nên không kết luận được gì. Trình điều khiển nay ghi kèm lỗi mạng của trình
duyệt, và chỉ khi có lỗi mạng mới mở lại trang một lần.

**Còn chưa ai kiểm.** Chưa có người ngoài nhóm dùng thử, và chưa ai dùng trình đọc màn hình thật để đi hết các trang.

**Ý nghĩa.** Người dùng không cần biết mình đang viết biểu thức Boole mới viết được nó. Ba ô điều kiện chính là phép giao, phép hợp và phép hiệu,
chỉ khác là gọi bằng tiếng của người hỏi.

---

## Chặng 25. Bản trực tuyến đủ 100 000 bài

**Mục tiêu.** Bản ở chặng 23 chỉ có phần đầu của 2 000 bài, chậm hơn bản cài, và tệp người dùng thêm thì mất khi tải lại trang. Bản này phải ngang
bản cài: đủ kho, chạy bằng mã máy, giữ được dữ liệu của người dùng.

**Không ai chờ tải 253 MB.** Danh sách của mỗi từ vốn được nén riêng, và chỗ của nó tính được từ ba con số trong từ điển, nên một truy vấn chỉ cần
vài trang của chỉ mục. Khó ở chỗ mã lõi đọc mảng như thể đã có đủ, nó không biết chờ mạng. Cách làm: gặp phần chưa tải thì bỏ dở phép đọc, tải phần
ấy, rồi chạy lại từ đầu.

```python
try:
    result = work()
except Missing as stopped:
    self.lacking += stopped.parts
...
await asyncio.gather(*map(self._bring, lacking))
```

Chạy lại được là nhờ quyết định ở chặng 3: trạng thái của chỉ mục không bao giờ bị sửa, nên phép đọc không để lại dấu vết. Để không mất một lượt
mạng cho từng từ, từ nào thiếu thì tạm trả một kết quả thay thế cho phép đọc đi tiếp và gom hết những phần cần tải; kết quả của lượt chạy ấy bị bỏ
đi.

**Mã máy từ chính Numba.** Trình duyệt không chạy được Numba, nhưng LLVM, bộ dịch nằm dưới Numba, sinh được WebAssembly. `pages/kernels.py` để Numba
dịch tới mã trung gian như thường lệ, rồi bảo LLVM sinh WebAssembly thay cho mã máy: 61 hàm, 49 KB. Bốn hàm phải viết riêng ở chặng 23 bỏ được, hai
bản lại chung một mã nguồn. Gặp kiểu dữ liệu chưa dịch thì báo lỗi ngay, vì lặng lẽ chạy bằng Python thường vẫn ra đúng mà chậm hàng trăm lần, sẽ
không ai biết vì sao.

**Giữ dữ liệu của người dùng.** Tệp thêm vào, truy vấn và nhãn được chép xuống bộ nhớ của trình duyệt sau mỗi lần ghi. Hai thẻ cùng ghi thì thẻ lưu
sau xóa mất phần của thẻ lưu trước, nên thẻ mở sau chỉ tìm và đọc được, và nói rõ vì sao.

**Bằng chứng.** Mảng chưa tải chứa rác chứ không chứa số 0, nên quên tải một trang thì kết quả sai mà không có lỗi nào. Kho lớn lại không chạy nổi
trong kiểm thử. Vì vậy kho thử gồm 193 bài được cắt thành những mảnh bé tí, trang 4 từ máy thay cho 512, để nó cũng có hàng trăm trang như kho thật.
Cùng 117 yêu cầu được gửi cho bản cài, bản trực tuyến chạy bằng Python thường và bản trong trình duyệt; bỏ các số đo ra, ba bên phải trả lời giống
nhau từng ký tự.

**Lỗi chỉ thấy trên link thật.** Máy chủ dùng để kiểm thử trả lời tức thì nên không cho thấy hai lỗi sau.

1. *Xin cùng lúc mà về lần lượt.* Truy vấn đầu tiên có lượt mất 4,5 giây. Ghi giờ từng lượt tải thì thấy sáu khoảng byte của tệp từ điển được xin
   cùng lúc nhưng về nối đuôi nhau: bộ nhớ đệm của Chrome chỉ cho một lượt tải của mỗi tệp đi qua một lúc. Nay các khoảng byte bỏ qua bộ nhớ đệm, tám
   khoảng trên link thật giảm từ 1 024 ms còn 230 ms.
2. *Một lượt tải kẹt kéo cả truy vấn chờ theo.* Safari có lần mất 11,2 giây cho một câu, Chrome cũng có lần 11,1 giây. Chạy 225 phiên mới có đồng hồ
   ở từng lượt tải thì không gặp lại đúng những lần ấy, nhưng bắt được các lượt 2,2, 3,2 và 4,9 giây trong một phiên mà trung vị là 139 ms. Cả ba đều
   rơi vào tệp mà máy chủ gần người dùng chưa có và phải lấy từ gốc về. Một truy vấn cần chừng 20 khoảng byte, nên chỉ một lượt kẹt là đủ làm cả câu
   phải chờ.

   Cách chữa quen thuộc là quá một giây thì hỏi thêm một lần, câu trả lời nào tới trước thì dùng. Thử mới biết hỏi lại đúng địa chỉ cũ là vô ích: 27
   trong 29 cặp dính chung một lượt lấy ở gốc. Viết chữ cuối bằng mã số, `026.bi%6e` thay cho `026.bin`, thì theo chuẩn vẫn là tệp ấy mà không cặp
   nào dính nhau. Ngay sau khi đưa lên, bốn lượt kẹt ở hai nơi trả lời khác nhau đã được vượt qua ở mốc 1,1 giây.

Máy chủ thử nay giữ mỗi khoảng byte 20 ms, giữ riêng một tệp 20 giây, và kiểm thử đòi cả hai điều trên: các khoảng phải tải chồng lên nhau, bài nằm
trong tệp bị giữ vẫn phải hiện ra trong 5 giây. Bỏ một trong hai chỗ sửa thì kiểm thử báo lỗi.

**Thử trên link thật**, bản sau cùng, mỗi phiên là một trình duyệt chưa từng mở trang này và hỏi chín câu khác nhau:

| Trình duyệt | Số phiên | Mở kho | Một truy vấn, trung vị | p95 | Lâu nhất |
|---|---|---|---|---|---|
| Chrome 159 trên Linux | 40 | 3,0 đến 4,8 giây | 0,15 giây | 0,90 giây | 2,3 giây |
| Firefox 162 trên Linux | 24 | 3,4 đến 5,3 giây | 0,22 giây | 1,25 giây | 1,4 giây |
| Safari 27.2 trên macOS 15 | 12 | 3,0 đến 5,1 giây | 0,28 giây | 1,52 giây | 1,8 giây |

Cũng phép đo ấy trước khi sửa lỗi thứ hai, 79 phiên: trung vị và p95 gần như vậy, nhưng câu lâu nhất mất 11,1 giây. Hai iPhone giả lập, iOS 18.5 và iOS
26.2, mở kho sau 7,8 và 8,2 giây. Trên cả năm, mọi việc của người dùng đều đạt: tìm, gõ sai, thêm tệp, gán nhãn, tải lại trang rồi xóa.

**Còn chưa ai kiểm.** iPhone mới là máy giả lập, và chưa thử trên máy yếu ít bộ nhớ. Các máy đo đều ở Mỹ, gần máy chủ gốc; mở từ Việt Nam thì mỗi lượt
tải lần đầu sẽ lâu hơn.

**Ý nghĩa.** Đưa kho lên lớn gấp 50 lần mà lúc mở trang lại nhanh hơn, vì câu hỏi đã đổi: không phải "tải kho nhanh thế nào" mà là "truy vấn này cần
những byte nào". Mã nén của chặng 2 trả lời được câu ấy từ trước khi có ai định làm bản trực tuyến.

---

## Chặng 26. Báo cáo theo khung của đề, và những con số lệch nhau

**Mục tiêu.** Viết lại báo cáo theo đúng tám chương của Phụ lục A, không quá 40 trang, mọi con số lấy thẳng từ tệp kết quả.

**Một mệnh đề còn thiếu.** Bộ tối ưu giao từ danh sách ngắn tới danh sách dài. Đó có phải thứ tự tốt nhất không? Không, nhưng Mệnh đề 3.5 chứng minh
nó không bao giờ tốn quá `2 - 2/m` lần thứ tự tốt nhất, với `m` danh sách và chi phí của phép giao trộn. `experiments/run_order.py` thử mọi thứ tự
cho 623 truy vấn của bộ đo: trung bình chỉ tốn hơn 0,19%, tệ nhất 8,28%. Chương trình còn được phép nhảy, khi ấy cận trên không áp dụng nữa và đo được
trường hợp tệ nhất là 2,34 lần. Giữ nguyên thứ tự người dùng gõ thì có câu tốn gấp 1 960 lần.

**Lỗi tìm thấy.**

1. *Bản PDF không có công thức nào.* Bản dựng bằng LibreOffice thiếu gói `libreoffice-math`, chương trình bỏ mọi công thức mà không báo. Phép kiểm
   cũ chỉ đếm trang và tìm chữ nên vẫn đạt. Nay `docs/build.py` tìm trong PDF những ký tự chỉ có ở công thức, không thấy thì dừng.
2. *Một đại lượng, ba con số.* Số tài liệu WAND phải chấm điểm được ghi là 99 ở chương này, 328 và 329 ở chương khác. Không số nào sai: một là trung
   vị, hai là trung bình của hai lần đo. Nay cả báo cáo dùng trung bình của cùng một lần đo, và bảng nói rõ đó là trung bình.
3. *Kết quả cũ hơn mã.* Lõi đã đổi sau hôm đo chính thức. Đột biến của `fuzzy.py` được chạy lại, 127 trên 154 bị diệt; 27 cái còn sống được đọc hết,
   đều cho kết quả tương đương hoặc chỉ đổi chi phí. Tốc độ thì so mã hôm đo với mã hiện tại trên cùng máy, cùng truy vấn, bốn lượt xen kẽ: trung vị
   BM25 bằng 0,97 lần, Boole bằng 0,99 lần. Sau hai lượt đầu, mã mới tưởng chậm hơn 25% ở vài phép đo; hai lượt sau cho thấy đó là một lượt bị
   nhiễu.
4. *Ví dụ tính tay không ai kiểm lại.* Ví dụ bốn văn bản ở chương 3 nay được `tests/test_docs.py` tính bằng chính chương trình: chỉ mục, truy vấn
   Boole, cụm từ, điểm BM25 và khoảng cách gõ sai. Sửa sai một con số trong ví dụ là kiểm thử báo lỗi.

**Bằng chứng.** 864 ca kiểm thử, phủ 858 trên 864 nhánh của lõi. Báo cáo 39 trang, 27 tài liệu tham khảo đều được nhắc tới trong bài; thiếu một là
không dựng được.

**Slide, lời nói và video demo** được giữ riêng, không nằm trong kho mã.

**Còn chưa ai kiểm.** Phần đo chất lượng N4 vẫn chờ hai người gán nhãn 60 truy vấn.

**Ý nghĩa.** Báo cáo cũng là một chương trình: có đầu vào, có bước dựng, và hỏng theo cách mà không lời báo nào nói ra. Phần nào không có phép kiểm
thì phải nhìn tận mắt, và nhìn thấy lỗi rồi thì viết phép kiểm cho nó.

---

## Chặng 27. Một ca kiểm thử hỏng đúng một lần

**Chuyện xảy ra.** Sau một lần đẩy chỉ đổi báo cáo, CI trên Windows báo đỏ ở ca nạp 51 tệp: chờ quá 8 giây. Lượt CI ngay trước đó, cùng mã, vẫn đạt. Dễ
kết luận là máy của GitHub chậm và nới thời gian chờ cho xong.

**Lỗi tìm thấy.** Cứ nạp xong một tệp là chương trình lưu lại chỉ mục, và mỗi tệp chỉ mục phải chờ đĩa ghi xong rồi mới đổi tên. Một lượt 50 tệp vì thế
chờ đĩa 200 lần. Đo hai bản xen kẽ trên ba máy Windows của GitHub, mỗi máy năm lượt:

| 50 tệp nhỏ | Số lần chờ đĩa cho chỉ mục | Thường mất | Lượt chậm nhất |
|---|---|---|---|
| Lưu sau từng tệp | 200 | 1,4 đến 2,4 giây | 10,3 giây |
| Lưu một lần sau cả lượt | 8 | 0,2 đến 0,4 giây | 2,9 giây |

Cùng mã, cùng máy, có lượt chậm gấp bốn lần các lượt kia vì đĩa đang bận, và lượt ấy vượt mốc 8 giây của ca kiểm. Càng chờ đĩa nhiều lần thì càng dễ
gặp.

**Cách sửa.** `Library.add` ghi tài liệu vào kho và cập nhật chỉ mục trong bộ nhớ; dịch vụ gọi `Library.save` một lần khi nạp xong cả lượt. Độ an toàn
không đổi: tài liệu đã nằm trong kho ngay khi nạp, máy tắt giữa lượt thì lần mở sau lập chỉ mục bù, nhờ cơ chế có từ chặng 9.

**Bằng chứng.** `tests/test_api.py` đếm số lần lưu khi nạp chín tài liệu mẫu: một lần cho mỗi chỉ mục, nạp lại toàn tệp trùng thì không lần nào.
`tests/test_library.py` dừng giữa lượt rồi mở lại, đòi tìm thấy đủ bài. Tổng số ca vẫn là 864, đều đạt.

**Ý nghĩa.** Một ca lúc đạt lúc hỏng thường được chữa bằng cách chờ lâu hơn. Ở đây làm vậy là giấu đi một chương trình bắt người dùng chờ gấp sáu lần.

---

## Chặng 28. Phần mở rộng, câu hỏi của người thật, và ba kết quả đẹp hơn sự thật

**Mục tiêu.** Đề gợi ý hai phần mở rộng là chỉ mục FM và xếp hạng lai với vectơ. Phần đầu đáp ứng một nhu cầu có thật: chỉ nhớ một khúc của từ, như
`*egger` hay `"đại h* quốc gia"`. Phần sau hứa tìm được theo nghĩa, nhưng hứa thì phải đo rồi mới quyết.

### Tìm theo mẫu

Quét cả từ điển 714 562 từ cho một mẫu dạng `*đuôi` mất 13 ms. Chỉ mục FM mất 0,07 ms và chiếm 5,7 MB, nhỏ hơn chính danh sách từ viết liền nhau. Phép
tính lõi của nó, "có bao nhiêu số nhỏ hơn x trong danh sách này", chính là phép tìm trên Elias–Fano có từ chặng 2, nên phần nén không phải viết lại.

Hai chỗ dễ sai. Bỏ dấu xong thì nhiều từ trùng nhau, nên thứ tự của hai hậu tố phải so tiếp sang các từ đứng sau; dấu `#` ở cuối dãy được chọn lớn hơn
mọi chữ để dấu `$` trước từ thứ k luôn nằm ở hàng k. Và mẫu mở đầu bằng `*` khớp luôn hậu tố `$#` ở cuối dãy, vốn không phải một từ, nên phải bỏ riêng
hàng ấy.

**Bằng chứng (E15).** 1 500 mẫu cho đúng tập từ của một automat viết thẳng từ định nghĩa; 600 truy vấn có mẫu cho đúng kết quả vét cạn trên 10 000 văn
bản. Mẫu ngắn khớp hàng nghìn từ thì chỉ mục không nhanh hơn quét là bao, có khi chậm hơn; báo cáo nói rõ điều đó.

### Lean: từ 13 lên 31 định lý

Giao nhảy, Elias–Fano, VByte, WAND, khoảng cách Levenshtein và tìm theo mẫu nay cũng có chứng minh mà máy kiểm được. Riêng WAND dài hơn 900 dòng:
ngoài bất biến, Lean còn đòi một đại lượng giảm dần để tin rằng vòng lặp dừng. `lean/compare.py` đưa 18 200 ca vào cả mô hình lẫn mã Python: hai bên
trả lời giống nhau ở mọi ca.

### Bản trực tuyến: cụm từ có dấu * mất 9 đến 15 giây

1. *Tính chậm.* Một mẫu có thể khớp hàng nghìn từ, và chương trình tính từng từ một xem phải tải khoảng nào của chỉ mục. Gom phép tính ấy vào một hàm
   dịch sẵn thì nhanh gấp tám lần.
2. *Lượt tải đứng im giữa chừng.* Cách chữa ở chặng 25 chỉ canh tới lúc máy chủ trả lời. Trên link thật có lượt trả tiêu đề ngay rồi đứng hơn mười
   giây mới gửi nội dung. Nay một giây không có byte nào về thì hỏi thêm một lượt, và lượt nào nhận đủ nội dung trước thì dùng. Máy chủ thử giữ hai
   tệp 20 giây, một tệp trước tiêu đề và một tệp sau tiêu đề; bài nằm trong cả hai phải hiện ra trong 5 giây.

### Câu hỏi của người thật, và vì sao hơn Lucene (E16)

Tới chặng này, mọi truy vấn dùng để đo chất lượng đều do máy cắt ra từ văn bản. XQuAD và MKQA có 3 769 câu hỏi do người viết rồi người dịch sang tiếng
Việt, kèm đáp án. Câu dài lộ ra ngay một giới hạn quá chặt: quá 32 từ khác nhau thì chương trình từ chối. Nâng lên 64 từ, câu đủ 64 từ trả lời trong
26 ms (trung vị), p95 là 61 ms.

Trên XQuAD, nDCG@10 của ViSearch cao hơn Lucene 0,0088, và khoảng tin cậy không chứa số 0. Cùng công thức, cùng tham số thì không có lý do gì để hơn,
nên phải tìm ra lý do trước khi viết vào báo cáo. Lucene lưu độ dài tài liệu trong một byte: 155 âm tiết thành 152, 700 thành 664. Cho ViSearch làm
tròn y như thế thì cả 3 769 câu cho đúng dãy mười kết quả của Lucene. Vậy phần hơn đến từ việc lưu đủ độ dài, không phải từ một thuật toán hay hơn.
Đổi lại, đây là phép đối chứng độc lập mạnh nhất từ trước tới nay cho phần xếp hạng.

### Vectơ: từ 0,82 về 0,71 (E17)

Lượt thử đầu trộn BM25 với vectơ ngữ nghĩa ẩn đưa nDCG@10 trên XQuAD từ 0,680 lên 0,823. Đẹp quá thì phải nghi. Số hiệu tài liệu bắt đầu từ 1 còn hàng
của ma trận vectơ bắt đầu từ 0, nên mỗi bài Wikipedia mang nhầm vectơ của bài kế sau. Riêng các đoạn văn chứa đáp án được thêm sau nên mang đúng vectơ
của mình. Mọi đối thủ đều bị gán nghĩa lạ, đoạn đúng tự nổi lên.

Sửa xong và đo trên nửa số câu không dùng để chọn hệ số: XQuAD tăng 0,052, MKQA giảm 0,016. Lợi cho kiểu câu hỏi này, hại cho kiểu kia, nên cách xếp
hạng ấy không vào sản phẩm; mã và số liệu vẫn nộp kèm.

### Đọc lại báo cáo như người chấm

- *Mệnh đề 3.4* nói về mọi truy vấn, nhưng chứng minh coi mỗi lá là một biến tự do. Với cụm từ thì không phải vậy: `"a b" AND NOT a` rỗng trên mọi kho
  dù công thức mệnh đề của nó thỏa được. Nay phát biểu chỉ nói về truy vấn gồm các từ.
- *Định lý 8.1* nói về khoảng hàng của một chuỗi, trong khi thuật toán áp dụng nó cho một khoảng đã dịch đi một hàng, chưa chắc là khoảng của chuỗi
  nào. Bản Lean chứng minh cho khoảng bất kỳ, vì viết hẹp hơn thì không ghép được vào thuật toán. Bản trên giấy nay cũng vậy.
- *Mệnh đề 8.2* cộng thêm một bit cho mỗi chữ mà không cần. Bỏ đi, kiểm thử với cận chặt hơn vẫn đạt.
- *Dung lượng bản trực tuyến.* 253 MB ở chặng 25 là số đo trên một kho dựng thử. Cộng từng tệp trên link thật được 332 MB. README nay ghi số đo trên
  link thật: mở kho tải 19 MB, sau đó tải ngầm 7 MB.
- *Độ dài.* Thêm phần mở rộng, báo cáo lên 43 trang; đề cho tối đa 40. Bỏ ba bảng và một hình mà vài câu nói đủ, ghép hai biểu đồ cạnh nhau, cho bảng
  dài sang trang: còn 40 trang kể cả bìa, giữ nguyên cỡ chữ và lề.

**Còn chưa ai kiểm.** Đáp án của XQuAD và MKQA có sẵn từ trước, không do người đọc kết quả của ViSearch chấm. Phần hai người gán nhãn độc lập vẫn chưa
làm.

**Ý nghĩa.** Ba kết quả của chặng này lúc đầu đều đẹp hơn sự thật: vectơ, phần hơn Lucene, dung lượng trang web. Kiểm thử không bắt được cái nào: một
cái là lỗi trong tập lệnh thử, hai cái kia thì mã chạy đúng mà con số bị hiểu sai. Chúng chỉ lộ ra khi phải trả lời câu hỏi: vì sao lại đẹp thế?

---

## Chặng 29. Đúng điều đã định, mà người dùng vẫn thấy sai

**Mục tiêu.** Gõ thử như người chưa đọc tài liệu: khoảng 170 truy vấn, có cả gõ sai, gõ dở dang và gõ nghịch. Không truy vấn nào làm chương trình sập.
Nhưng có những chỗ chương trình làm đúng điều đã định mà kết quả vẫn khó coi. Kiểm thử im lặng, vì chính điều đã định mới là thứ phải sửa.

### Câu gợi ý còn sai chính tả

Gõ "chiến dicj điện biên phủ" thì được hỏi có phải muốn tìm "chiến dich điện biên phủ". Mỗi từ chỉ được thay một lần, bằng một từ khác nó một chữ, mà
"dicj" sai hai chỗ. Nay cả câu được sửa hết lượt này tới lượt khác cho tới khi đứng yên. Vòng lặp chắc chắn dừng: mỗi lần thay thì hoặc bớt đi một từ
không có trong kho, hoặc tổng bằng chứng của cả câu tăng lên, và cả hai thứ đều có giới hạn.

Sửa tới cùng cũng có cái giá của nó. Người quên bật bộ gõ nhưng gõ đúng phím thì câu giải mã ra đã đúng, sửa tiếp chỉ có thể làm hỏng. Vì vậy bốn cách
được đo trên cùng các truy vấn của E13. Mỗi ô là tỷ lệ bài cần tìm nằm trong mười kết quả đầu khi bấm vào câu gợi ý:

| Sau khi giải mã phím | Gõ đúng phím | Sót một phím dấu thanh |
|---|---|---|
| Dừng luôn | 90,0% | 65,8% |
| Sửa tiếp mọi chữ | 89,7% | 71,7% |
| Chỉ sửa chữ mà phép giải mã không đổi | 90,3% | 67,6% |
| Chỉ sửa chữ chưa có dấu thanh | 90,1% | 72,1% |

Cách cuối được chọn. Đã gõ phím dấu thanh thì người gõ đã tự chọn dấu; chữ chưa có dấu thanh mới có thể là chữ gõ sót.

### Gõ "hoa kỳ" thì ra xã Kỳ Hoa

Điểm tên bài chỉ biết tên gồm những từ nào, không biết thứ tự. "Hoa Kỳ" và "Kỳ Hoa" được cộng như nhau, và bài về một xã ở Hà Tĩnh thắng vì ngắn hơn.
Mẫu ngẫu nhiên của E10 không lộ ra chuyện này, vì trong 100 000 bài chỉ có 406 bài mang tên là hoán vị của tên một bài khác. Thử riêng 406 bài ấy: gõ
đúng tên thì bài đứng đầu ở 49,8% trường hợp, như tung đồng xu.

Nay tên trùng khít truy vấn, đúng từ và đúng thứ tự, được cộng hai lần. Cả 406 bài đều đứng đầu, và không kiểu truy vấn nào của E10 kém đi. Mệnh đề 5.4
vẫn đứng vững, vì chứng minh chỉ cần điểm cộng thêm không âm. Cũng không phải đọc lại tên bài:

```python
# titles.py
    same = doc_lengths(resolver.snapshot, docs) == len(words)
```

Tên dài đúng m từ mà chứa cụm gồm m từ thì tên chính là cụm ấy, và cả hai điều đều có sẵn trong chỉ mục. Bước này tốn thêm khoảng 0,06 ms mỗi truy vấn,
đo xen kẽ bản cũ và bản mới trên cùng một máy.

Một lối tắt đã thử rồi phải bỏ: tên chỉ có một từ thì khỏi tra vị trí. Phép đối chứng vét cạn bắt được ngay. Với `án~1`, tên "An" chỉ gần giống chứ không
trùng khít.

### Đoạn trích rơi vào mục liên kết ở cuối bài

Quy tắc cũ chọn 45 âm tiết chứa nhiều từ khóa nhất, rồi nhiều chỗ khớp nhất. Nghe hợp lý, nhưng nơi nhắc "Hoa Kỳ" dày nhất trong bài Hoa Kỳ lại là dãy
đường dẫn ở cuối: "… cập nhật hoàn toàn bởi Cục Thống Kê Dân số Hoa Kỳ. Bản đồ Quốc gia Hoa Kỳ …". Người tìm cần câu đầu tiên: "Hợp chúng quốc Hoa Kỳ,
gọi tắt là Hoa Kỳ …".

Quy tắc mới không đếm số chỗ khớp nữa: nhiều từ khóa khác nhau nhất, rồi chỗ các từ ấy nối liền nhau đúng thứ tự gõ, rồi chỗ sớm nhất. Bảy quy tắc được
so trên 4 669 đoạn trích của 1 560 truy vấn. Quy tắc được chọn giảm số đoạn rơi vào phần chú thích và liên kết từ 8,5% còn 4,5%. Tài liệu nào có nguyên
văn truy vấn thì đoạn trích luôn chỉ đúng chỗ ấy; trước đây là 92,6%. Chọn "chỗ sớm nhất" mà không đòi nối liền thì tránh phần cuối bài còn tốt hơn,
nhưng ở 60 truy vấn dùng để gán nhãn lại bỏ lỡ hơn một phần tư số chỗ nguyên văn.

Bản viết đầu tiên lâu gấp rưỡi bản cũ, vì cứ tới một chỗ khớp lại xếp thứ tự các từ khóa từ đầu. Đếm luôn trong lúc quét xem các chỗ khớp cuối đang nối
tiếp nhau bao nhiêu thì thời gian trở về ngang bản cũ.

### Truy vấn gõ dở

Gõ `toán AND` rồi bấm tìm thì được trả lời "Truy vấn kết thúc đột ngột". Đúng, nhưng không giúp được gì. Nay là: Sau “AND” còn thiếu một từ.

### Đột biến ở cả tám mô-đun

Chỉ mục FM trở thành mô-đun thứ tám được làm hỏng có chủ ý. 1 125 trên 1 213 đột biến bị phát hiện. Đọc từng cái còn sống thì thấy ba loại:

- *Kiểm thử hở.* Mẫu mà hậu tố khớp nằm ở hàng cuối cùng của chỉ mục FM; nhiều dãy dài, nhiều dãy kín đặc, và con trỏ đã đi hết dãy của Elias–Fano; hàm
  `has_tone`; từ khóa ba âm tiết trong đoạn trích. Mỗi chỗ nay có ca kiểm riêng.
- *Mã thừa.* Bỏ nhánh `end - start == 1` khi đặt dấu thanh và tham số `initial=0` của chỉ mục FM thì không gì thay đổi, nên cả hai đã bị xóa.
- *Vô hại.* Phần còn lại chỉ thêm một từ đệm, đổi cỡ bộ nhớ đệm, hoặc đổi giá trị khởi tạo không bao giờ được dùng tới.

### Một ca kiểm mạnh yếu dần mà không ai thấy

Số nhánh của lõi chưa có ca kiểm nào đi qua tăng từ 6 lên 9. Ba nhánh mới hụt không nằm trong mã mới: đó là chỗ ước lượng cỡ của một phép giao lồng
trong phép hợp, chỗ bộ tối ưu nhận lại chính kế hoạch của nó, và chỗ `Resolver.docs` trả về danh sách đã tính, thứ được dùng mỗi khi một từ có mặt ở hai
nhánh của truy vấn.

Nguyên nhân nằm ở bộ sinh truy vấn ngẫu nhiên. Từ lúc có thêm mẫu dấu `*`, số lá khác nhau tăng vọt, nên hai lá của một truy vấn hiếm khi
trùng nhau nữa. Ca kiểm vẫn xanh, chỉ là nó thôi thử những truy vấn đáng thử nhất. Nay lá của mỗi truy vấn rút từ một nhóm hai tới bốn lá, và phần lớn
truy vấn có phép toán ở gốc:

| Trong 200 truy vấn ngẫu nhiên | Trước | Sau |
|---|---|---|
| Kế hoạch có một lá đứng ở hai chỗ | 14 | 90 |
| Kế hoạch có phép hiệu | 43 | 84 |
| Phép giao chứa phép hợp chứa phép giao | 0 | 5 |

Các hình dạng cây đáng nhớ còn có thêm ví dụ dựng sẵn, để độ phủ không phụ thuộc vào may rủi. Cũng nhờ lần theo các nhánh chưa phủ mà thấy một điều kiện
luôn đúng trong hạt nhân đọc vị trí của `segment.py`: con trỏ vừa được đưa tới i − 1 rồi lại hỏi nó có bằng i − 1 không. Điều kiện ấy đã bị xóa.

Lần sửa đầu tiên làm ca kiểm trượt mất gần 30 giây, nên phép đo đột biến tính nhiều chỗ là "quá giờ". Thủ phạm không phải ca kiểm mà là bước in phản ví
dụ: Hypothesis in lại từng lần `map` lồng nhau, thời gian tăng theo hàm mũ của chiều sâu cây. Viết bộ sinh thành một hàm `composite` thì còn nửa giây.

### Chạy lại trên một máy khác

Công thức điểm tên bài đổi thì N2, E10, E11, E13 và E16 phải chạy lại, lần này trên máy Linux thay cho máy Windows của các lần trước. N2 vẫn trùng vét cạn
ở cả 2 000 truy vấn Boole và cả 1 000 truy vấn xếp hạng, trong đó 559 truy vấn có tên bài khớp và 509 có tên trùng khít. Mọi số của E11, kể cả của Lucene,
trùng bản đo cũ tới chữ số cuối cùng.

### Ba câu báo cáo nói quá

- *E2* viết rằng xâu bit thắng từ mật độ 1/256. Số đo cho thấy phép giao đã thắng từ 1/512.
- *Mục 4.2* viết rằng xâu bit được dùng ở ba chỗ "chắc chắn có lợi". Ngưỡng "từ ba danh sách trở lên" của phép hợp là một lựa chọn theo số đo, không phải
  điều chắc chắn.
- *Mệnh đề 3.2* viết rằng mọi tập trung gian nằm trong hợp các danh sách của những từ trong truy vấn. Tìm không dấu hay chịu lỗi thì phải kể thêm danh
  sách của các biến thể.

**Bằng chứng.** 944 ca kiểm thử đều đạt, phủ 903 trên 908 nhánh của lõi. Năm nhánh còn lại: một nhánh chỉ chạy trên Windows; bốn nhánh không tới được theo
thiết kế, là phép NOT đã bị khử trước khi tính, lượt thử cuối cùng luôn kết thúc bằng thành công hoặc ngoại lệ, và chỗ cuối của hai câu `match` đã kể đủ
mọi loại nút. Lean và Python vẫn trả lời giống nhau ở cả 18 200 ca.

**Ý nghĩa.** Kiểm thử cho biết chương trình có làm đúng điều đã định hay không, chứ không cho biết điều đã định có đúng hay không. Các lỗi của chặng này chỉ
lộ ra khi đọc kết quả bằng mắt của người đi tìm. Sửa định nghĩa xong thì vai trò lại đổi: chính phép đối chứng vét cạn giữ cho mã mới khớp với định nghĩa
mới, và nó đã bắt được một lối tắt sai ngay trong chặng này.

---

## Chặng 30. Diễn tập phần chỉ con người làm được

**Mục tiêu.** N4 cần hai người, mỗi người gán 1 178 nhãn. Phần ấy máy không làm thay được, nhưng con đường từ nhãn đầu tiên tới dòng kappa trong báo cáo
thì đi thử trước được: gán bằng máy, tải bảng nhãn, tính kết quả, dựng báo cáo. Nhãn thử chỉ nằm trong một bản sao tạm, thử xong thì xóa; không con số
nào của chúng có mặt trong kho mã này.

### Chỉ cần mở link

Hướng dẫn cũ bắt hai người tải kho 100 000 bài về máy. Bản trực tuyến cũng có đủ 60 truy vấn, nhưng danh sách cần gán ở đó do trình duyệt tự gộp lại từ
ba cấu hình ViSearch và kết quả của Lucene, nên phải kiểm xem hai nơi có cùng một danh sách không. So cả 60 truy vấn trên link thật với bản cài trên máy:
1 178 tài liệu, không lệch tài liệu nào, thứ tự xáo trộn cũng như nhau. Hướng dẫn nay bắt đầu bằng một đường dẫn.

Lần so đầu tiên lệch 16 tài liệu ở 15 truy vấn. Lỗi nằm ở chính phép so: kho trên máy thử thiếu tệp kết quả của Lucene, nên một bên gộp bốn hệ thống còn
bên kia chỉ gộp ba.

### Truy vấn bỏ dở bị coi là đã xong

Trang Đánh giá tìm truy vấn kế tiếp bằng câu hỏi "người này đã có nhãn nào ở đây chưa". Gán 12 trên 20 tài liệu rồi đóng máy thì lần sau trang bỏ qua truy
vấn ấy, và cuối cùng vẫn báo "đã gán đủ". Cột "Top 10 đã có nhãn" cũng không lộ ra chỗ thiếu, vì nhãn của người kia lấp vào.

Nay mỗi lần tính kết quả, máy chủ so danh sách cần gán với nhãn của từng người:

```python
# evaluation.py
    for (topic, annotator), docs in graded.items():
        if left := set(pool(queries[topic], runs)) - docs:
            rows.append({"topic_id": topic, "annotator": annotator, "left": len(left)})
```

Trang dẫn người gán về truy vấn còn dở trước, và ghi "còn thiếu 8" ngay ở dòng của truy vấn. Danh sách cần gán lấy từ kết quả của mọi hệ thống, đúng thứ
mà bảng độ đo đã phải tính, nên mỗi truy vấn vẫn chỉ được tìm một lần.

Việc đếm này kéo theo một chỗ nữa. Kết quả của Lucene nằm trong một tệp, nên bài bị xóa khỏi kho sau đó vẫn còn trong tệp. Không ai gán được bài ấy, và
người gán sẽ mãi "còn thiếu 1". Nay kết quả của hệ thống ngoài được bỏ đi những bài không còn trong kho.

### Báo cáo nói ngược lại chính nó

Dựng thử báo cáo với nhãn thử thì tóm tắt, chương 6 và phụ lục có số, riêng chương 8 vẫn viết "chừng nào chưa gán xong thì chưa thể kết luận". Câu ấy viết
cứng, không hỏi xem đã có nhãn chưa. Không diễn tập thì lỗi này chỉ lộ ra đúng lúc nộp bài. Nay một ca kiểm dựng báo cáo ở cả hai trạng thái rồi tìm những
câu nói ngược.

Tập lệnh tính kết quả cũng lệch nghĩa một chút: nó tính cả truy vấn mới có một người gán, trong khi báo cáo ghi "truy vấn có nhãn của hai người". Nay
những truy vấn ấy được đếm riêng và không tính vào độ đo, nhờ vậy hai người có thể dừng ở 50 truy vấn đầu danh sách.

### Nhãn mất giữa chừng, và một người thành hai

Nhãn nằm trong trình duyệt của người gán. Safari tự xóa dữ liệu của trang nào bảy ngày không được mở, và trình duyệt nào cũng có thể dọn bớt khi ổ đĩa đầy.
Ngay sau lần ghi đầu tiên của người dùng, trang nay xin trình duyệt giữ kho lâu dài (`navigator.storage.persist`). Trình duyệt có quyền từ chối, nên hướng
dẫn dặn tải bảng nhãn cuối mỗi buổi. Lỡ mất thì gán tiếp từ truy vấn kế sau rồi nộp cả hai tệp: tập lệnh gộp chúng lại, và dừng nếu hai tệp trái nhau.

Tập lệnh còn tin vào tên người gán. Hôm nay ghi "An", hôm sau ghi "an" thì một người thành hai. Báo cáo lại chỉ đọc kappa của cặp đầu tiên, nên con số in ra
có thể chỉ tính trên một phần số nhãn mà không ai hay. Nay tên được chuẩn hóa như mọi chữ khác trong hệ thống, và báo cáo kể đủ mọi cặp.

Cách sửa đầu tiên là cấm quá hai tên. Nó sai: 1 178 nhãn mỗi người mất ba đến sáu giờ, mà bốn người thì chia được thành hai cặp, mỗi cặp nửa danh sách. Truy
vấn nào cũng vẫn có hai người gán độc lập, đúng điều đề tài đòi. Cách chia này lại lộ ra một chỗ hở khác: ai bắt đầu từ giữa danh sách thì buổi sau bị nút
"Bắt đầu gán nhãn" đưa về truy vấn đầu tiên, tức phần của cặp kia. Nay nút ấy đi tiếp từ chỗ đã gán tới.

`quality.py report` cho ra con số duy nhất còn thiếu của báo cáo, vậy mà trước đó chưa có ca kiểm nào. Nó sẽ chỉ chạy một lần, ngay trước lúc nộp, nên sai
thì không còn dịp nào để thấy. Ca kiểm mới đi trọn con đường: mỗi người một kho riêng, gán qua đúng các cổng REST của trang web, tải CSV, một người mất nhãn
giữa chừng, rồi so kết quả với số tính tay. Bài đúng duy nhất đứng đầu ở một hệ thống và đứng thứ ba ở hệ thống kia thì nDCG@10 là 1 và 1/log₂(1 + 3) = 0,5.

Lệnh ấy còn bắt người chạy phải có kho 100 000 bài trên máy, dù nó chỉ cần thứ hạng của 60 truy vấn. Nay `quality.py prepare` ghi sẵn thứ hạng của cả bốn hệ
thống vào `experiments/queries`, nên ai có bảng nhãn cũng tính lại được N4 trong một giây, không cần kho, không cần Lucene. Trên 2 356 nhãn thử, hai cách cho
cùng một kết quả ở mọi con số. Đổi công thức xếp hạng mà quên chạy lại `prepare` thì danh sách cần gán và thứ hạng lệch nhau; một ca kiểm canh điều đó.

### Điền xong thì tràn trang

Báo cáo còn ba chỗ để trống: tên giảng viên, tỷ lệ đóng góp và mục khai báo công cụ. Bản trước dài đúng 40 trang, nên chỉ cần điền chừng mười dòng là
thành 41, quá số trang đề cho phép. Nay báo cáo được dựng thử ở cả ba trạng thái (chưa điền, đã điền, đã điền và có nhãn) rồi xếp lại. Hình và bảng không
đủ chỗ thì nhảy nguyên khối sang trang sau và để lại khoảng trống; chữ thì chảy vào được, nên đoạn văn đi trước hình mà nó nói tới. Bảng ngắn không bị cắt
đôi nữa. Cả ba trạng thái đều vừa 40 trang và còn dư ít nhất một phần năm trang.

**Bằng chứng.** 953 ca kiểm thử đều đạt, trong đó có 9 ca mới; phá lại từng chỗ vừa sửa thì đúng ca kiểm của nó báo hỏng. Trên link thật, 2 356 nhãn thử của
hai người còn nguyên sau khi tải lại trang, và bảng nhãn tải về cho tập lệnh tính ra đúng những con số mà trang web hiện.

Có một số viết tay bị cũ đi ngay trong chặng này: báo cáo ghi "40 luồng thao tác trong trình duyệt", trong khi vừa có thêm hai luồng. Nay số ấy cũng được đọc
từ kết quả chạy kiểm thử như các số khác.

**Còn chưa ai kiểm.** Hai người vẫn chưa gán nhãn, nên báo cáo vẫn ghi là chưa có kappa và nDCG@10 trên nhãn của người.

**Ý nghĩa.** "Đã sẵn sàng" cũng là một khẳng định, và cũng phải kiểm như mọi khẳng định khác. Những lỗi này đều nằm sau một bước mà chưa ai đi tới, nên
không lượt kiểm thử nào chạm vào chúng.

---

## Chặng 31. Bỏ chữ "trừ T2"

**Mục tiêu.** Báo cáo viết "phần tính đúng của mọi bài toán trừ T2 được kiểm lại bằng Lean 4". Đọc câu ấy, ai cũng hỏi vì sao lại trừ. T2 gồm xâu bit và
tìm cụm từ. Hai phần này thoạt nhìn hiển nhiên, nhưng đó cũng là nơi dễ lệch một đơn vị nhất. Phần chi phí của T1 cũng mới xong một nửa: Lean đã chứng minh
chi phí của *một* lần nhảy, còn cả lượt giao thì chưa.

### Xâu bit: chứng minh cả hai mẹo

Cả `bitset.py` đứng trên hai mẹo: `x & (x - 1)` xóa bit 1 thấp nhất, và số bit 1 của `~x & (x - 1)` bằng vị trí của bit ấy. Mô hình Lean dùng đúng kiểu từ
máy 64 bit của Lean, viết lại hai phép tính ấy rồi chứng minh cả hai từ cách trừ 1 trong hệ nhị phân, thay vì coi là điều ai cũng biết:

```lean
-- BitSet.lean
theorem getLsbD_sub_one {x : Word} {c : Nat} (hc : x.getLsbD c = true)
    (low : ∀ i < c, x.getLsbD i = false) (i : Nat) :
    (x - 1#64).getLsbD i = (decide (i < c) || (decide (c < i) && x.getLsbD i)) := by
```

Nói bằng lời: trừ 1 thì mọi bit dưới bit 1 thấp nhất thành 1, chính bit ấy thành 0, các bit cao hơn giữ nguyên. Từ đó suy ra vòng đọc `_to_sorted` cho đúng
danh sách tăng, và kết quả cuối là một đẳng thức chứ không chỉ là "cùng tập": giao trên từ máy rồi đọc ra bằng *đúng danh sách* mà phép trộn của T1 trả về,
hợp và hiệu cũng vậy. Nhờ đẳng thức ấy, chương trình được dùng xâu bit ở nơi nó nhanh hơn (hợp của từ ba danh sách trở lên, phép bù ở gốc) mà không phải
lập luận lại.

### Cụm từ: ô trống có tác dụng thật

Tìm cụm từ là giao các danh sách địa chỉ đã dời chỗ, với điều kiện sau mỗi tài liệu có một ô trống trên trục địa chỉ. Định lý `cells_iff` nói đúng vai trò
của ô ấy: một dãy ô liền nhau đều có từ khi và chỉ khi nó nằm gọn trong một tài liệu. `mem_search` nối điều đó với phép giao của T1 và cho kết luận trọn
vẹn: cặp (tài liệu, vị trí) nằm trong kết quả khi và chỉ khi mọi từ của cụm khớp ở đó.

Mã Python đi tắt hai chỗ so với mô hình: bắt đầu từ âm tiết hiếm nhất, và chỉ đọc địa chỉ trong những tài liệu còn khả năng khớp. Mỗi chỗ tắt có một định
lý riêng nói rằng nó không làm đổi kết quả (`search_perm`, `intersectAll_filter`).

### Chi phí cả lượt giao nhảy, không có hàm log

Chứng minh trên giấy của Định lý 1.4 dùng bất đẳng thức Jensen cho hàm log₂(1 + x). Phần Lean không dùng thư viện ngoài nên không có hàm log thực, cũng
không có Jensen. Cái Jensen thật sự cho ở đây chỉ là: hàm log nằm dưới một đường thẳng. Trên số tự nhiên, đường thẳng ấy viết được ngay:

```lean
-- Gallop.lean
theorem exists_exponent (c : Nat) {y : Nat} (hy : 0 < y) :
    ∃ l, y ≤ 2 ^ l ∧ 2 ^ c * l ≤ 2 ^ c * c + y := by
```

Vế phải tuyến tính theo `y`, nên cộng qua mọi lần nhảy thì các quãng nhảy gộp lại thành một tổng không vượt quá độ dài của B. Chọn c = ⌈log₂(1 + m/n)⌉ là
được cận n(2c + 4) phép so sánh, cùng hằng số với cận trên giấy, chỉ khác là log được làm tròn lên.

### Các ca so sánh có bắt được lỗi không

`compare.py` nay có thêm 2 000 bộ tập con và 2 000 cụm từ, tổng cộng 22 200 ca; với giao nhảy, nó so cả *số phép so sánh* chứ không chỉ kết quả. Trùng hết
thì chưa đủ yên tâm: có thể các ca quá dễ. Đếm lại thì 997 trong 2 000 cụm từ có chỗ khớp. Cố ý bỏ ô trống giữa các tài liệu thì 251 ca đổi đáp án, tức lỗi
ấy không thể lọt qua.

### Nhãn có sống qua một lần cập nhật trang không

Người gán nhãn làm nhiều buổi, và giữa hai buổi trang web có thể đã đổi sang bản mới. Thử trên link thật: gán 24 nhãn, đưa bản mới lên, mở lại đúng trình
duyệt ấy. Cả 24 nhãn còn nguyên, và danh sách của 60 truy vấn vẫn đủ 1 178 tài liệu như trước.

**Bằng chứng.** `check.py`: 43 định lý, chỉ dựa trên ba tiên đề chuẩn, không cảnh báo nào khi biên dịch. `compare.py`: hai bên giống nhau ở cả 22 200 ca.

**Còn ngoài mô hình.** Chi phí của WAND và của cây BK; AND, OR gộp nhiều vế; sai số khi cộng số thực; cách xếp bit của mã nén vào từ máy; cách sắp hậu tố
nhanh.

**Ý nghĩa.** Phần tưởng là hiển nhiên lại cần nhiều dòng chứng minh nhất trong chặng này, vì mọi điều "ai cũng thấy" đều phải được nói ra. Đổi lại, bây giờ
ba cách tính phép giao (trộn, nhảy, xâu bit) đều được chứng minh là cho cùng một kết quả.

## Chặng 32. Mở link như người chấm

**Mục tiêu.** Mở link công khai ở hai cỡ màn hình, đi qua từng trang và hỏi về từng con số: người chưa biết gì về bài này nhìn vào thì hiểu ra sao.

### Biểu đồ chỉ có một cột

Trang Quản trị chia thời gian truy vấn thành chín khoảng, khoảng cuối là "trên 200 ms". Với bản cài thì vừa đẹp. Trên bản trực tuyến, câu trả lời còn chờ
tải chỉ mục qua mạng nên truy vấn nào cũng rơi vào khoảng cuối: tám dòng 0,0% và một dòng 100,0%. Biểu đồ đúng mà không nói được gì.

Nay có thêm các mốc 0,5, 1, 2 và 5 giây, và giao diện chỉ vẽ từ khoảng đầu tiên tới khoảng cuối cùng có truy vấn. Bản cài vì thế cũng gọn hơn, không còn
một dãy dòng 0,0% ở đuôi:

```js
// admin.js
return buckets
  .slice(counts.findIndex(Boolean), counts.findLastIndex(Boolean) + 1)
  .map(({ from, to, count: n }) => ({ name: between(from, to), value: percent(n / all), size: n / most }));
```

### Cột thứ năm biến mất trên điện thoại

Bảng so các hệ thống chỉ hiện ra khi đã có nhãn, nên những lần rà giao diện trước đều không gặp nó ở cỡ điện thoại. Lần này gặp, vì có gán thử nhãn trên
iPhone giả lập rồi mới chụp ảnh: bảng cần 408 px, khung chỉ có 366 px. Khung ấy cuộn ngang được, nhưng iPhone không hiện thanh cuộn khi chưa chạm vào, nên
với người xem thì cột "Top 10 đã có nhãn" không tồn tại.

Chỗ làm bảng rộng ra là "Precision@10", một từ dài không có chỗ ngắt. Thêm `<wbr>` trước `@10`, dùng cỡ chữ nhỏ và bớt khoảng cách cột thì năm cột nằm gọn
trong màn hình từ 320 px trở lên. Kịch bản `theResultTableFitsAPhone` đo đúng điều đó; trả lại kiểu cũ thì nó trượt.

### Một con số sửa sót

Thanh chờ lúc mở kho ghi "lần đầu cần tải chừng 28 MB". Chặng 28 đã đo lại trên link thật và sửa README thành 19 MB lúc mở, 7 MB tải ngầm, nhưng quên mất
dòng chữ này. Đo thêm một lần được tổng cộng 26,2 MB; nay hai nơi khớp nhau.

**Bằng chứng.** 954 ca đạt, trong đó 43 luồng thao tác trên trình duyệt; độ phủ nhánh của lõi giữ nguyên 903/908.

**Ý nghĩa.** Cả ba chỗ đều không phải lỗi tính toán, và không ca kiểm thử nào có sẵn báo được. Chúng chỉ lộ ra khi nhìn trang bằng dữ liệu thật, ở đúng cỡ
màn hình và trạng thái mà người dùng sẽ gặp.

## Chặng 33. Dùng trang này mà không nhìn, không cầm chuột

**Mục tiêu.** Hai câu còn bỏ ngỏ: người gán nhãn bằng iPhone có thật sự tải được bảng nhãn không, và người dùng trình đọc màn hình hay chỉ dùng bàn phím
có đi hết được các trang không.

### Ngón tay thật trên iPhone

Những lần thử trước chỉ gọi `click()` từ trong trang. Cách ấy bỏ qua đúng phần dễ hỏng nhất: cú chạm có trúng nút không, và Safari có cho tải tệp không.
Lần này dùng XCUITest, bộ thử giao diện của Apple, chạm vào màn hình iPhone giả lập như ngón tay, trên iOS 18.5, 26.2 và 26.5. Cả ba đều đạt: gõ tên, chạm
"Rất liên quan" thì dòng tiến độ đổi thành "đã gán 1 trên 20 tài liệu"; chạm "Tải bảng nhãn (CSV)" thì Safari hỏi lại, đồng ý thì tệp nằm trong thư mục Tải
về, đủ dòng tiêu đề và đúng nhãn vừa gán.

Trên iOS 26, lần chạy đầu cú chạm không ăn. Ảnh chụp cho thấy lý do: Safari mới cài hiện một ô mẹo che đúng hàng nút, và cú chạm đầu tiên chỉ tắt ô ấy.
Trang không phải sửa gì.

### Lời báo "Đang tải" không bao giờ dứt

Bộ thử in ra cây tiếp cận, tức là thứ mà trình đọc màn hình đọc. Trong đó có một dòng không ai nhìn thấy: "Đang tải", nằm đầu trang, lúc trang đã hiện xong
từ lâu. Khi phải chờ lâu, giao diện ghi câu ấy vào vùng thông báo; tải xong thì không ai xóa. Người nghe trang web vì thế tưởng trang còn đang tải.

```js
// main.js
watch(() => route.waiting, (waiting) => {
  if (waiting) say(LOADING);
  else if (spoken.value === LOADING) spoken.value = ""; // trang đã hiện, lời báo ấy không còn đúng
});
```

Chỉ xóa khi câu đang nằm đó vẫn là "Đang tải": trang kết quả lúc hiện ra đã kịp báo số tài liệu khớp, và câu báo ấy phải được đọc.

### Soi cả 24 màn hình

Một lỗi tìm được do tình cờ thì phải hỏi còn bao nhiêu lỗi cùng loại. `tests/browser/accessibility.mjs` mở 24 màn hình, kể cả hộp hỏi lại, danh sách gợi ý và
các trang báo lỗi, mỗi màn hình bốn kiểu: rộng và hẹp, sáng và tối. axe-core soi từng cái theo WCAG 2.2 mức A, AA. Nó tìm ra thêm hai lỗi:

- Ba trang báo lỗi (truy vấn sai cú pháp, tài liệu không còn, truy vấn đánh giá không còn) không có tiêu đề cấp một, nên người đi theo tiêu đề không biết
  mình đang ở đâu. Nay có, chỉ dành cho trình đọc màn hình.
- Cây truy vấn rộng hơn màn hình điện thoại thì cuộn được bằng ngón tay mà không cuộn được bằng bàn phím. Chỉ thị `v-scrolls` theo dõi bốn khung cuộn được:
  nội dung tràn khung thì khung thành một chỗ dừng của phím Tab, vừa khung thì không, để phím Tab khỏi dừng thừa.

Soi lại trên link công khai thì gặp thêm hai điểm chỉ trang ấy mới có: hai chân trang cùng một vai trò, và màn hình chờ giao diện tải về không có tiêu đề. Cả
hai nằm trong `pages/index.html`. Đã sửa, và có một ca kiểm riêng canh trang này.

Một chỗ axe-core không tự kết luận: chữ của tên bài nằm trên vệt vàng chuyển màu. Tính tay theo công thức của WCAG được 7,80 ở nền sáng và 4,54 ở nền tối, mức
AA đòi 4,5.

**Bằng chứng.** Trả lại mã cũ thì bộ soi báo đúng những chỗ vừa kể; mã mới thì không còn vi phạm nào. 962 ca đạt, trong đó 46 luồng
thao tác và 5 ca soi; độ phủ nhánh của lõi giữ nguyên 903/908. GitHub chạy bộ soi này ở mỗi lần cập nhật mã.

**Ý nghĩa.** Giao diện nhìn thì đẹp vẫn có thể nói sai với người không nhìn nó. Muốn biết thì phải đọc đúng thứ họ nghe, chứ không đọc ảnh chụp màn hình.

## Chặng 34. Bớt gần nửa số nhãn phải gán

**Mục tiêu.** N4 là yêu cầu duy nhất còn chờ con người. Phần ấy không làm thay được, nhưng xem được có nhãn nào phải gán mà không phép so nào cần tới.

### Đếm xem nhãn đến từ đâu

Danh sách gộp mười kết quả đầu của bốn hệ thống. Bỏ từng hệ thống ra rồi đếm lại:

| Danh sách gộp | Số tài liệu phải gán |
|---|---|
| cả bốn hệ thống | 1 178 |
| bỏ BM25 không cộng điểm tên bài | 1 175 |
| bỏ Lucene | 1 162 |
| bỏ BM25 | 1 147 |
| bỏ TF-IDF | 651 |

Riêng TF-IDF đòi 527 nhãn mà không hệ thống nào khác dùng tới. Nó không xét độ dài nên đưa những bài rất dài lên đầu, hầu như không trùng với ba hệ thống
kia. Trong khi đó N4 hỏi BM25 của ViSearch có kém Lucene không, còn BM25 hơn TF-IDF bao nhiêu thì E13 và E16 đã trả lời bằng 1 500 truy vấn và 3 769 câu hỏi có
sẵn đáp án. Vậy TF-IDF ra khỏi danh sách.

Có làm phép so N4 lỏng đi không? Không. Hai hệ thống được so đều có đủ nhãn cho mười kết quả đầu của mình, và ở mỗi truy vấn, nDCG@10 của hai bên chia cho cùng
một mẫu số là thứ tự lý tưởng. Nếu có bài liên quan mà chỉ TF-IDF tìm ra thì thiếu nó, mẫu số nhỏ đi: bên nào hơn vẫn hơn, còn độ lệch hiện ra rõ hơn chứ không
bị che bớt.

Việc này phải làm **trước khi có nhãn nào**. Đổi danh sách sau khi đã thấy kết quả thì thành chọn số.

Bốn người chia hai cặp thì mỗi người còn 314 hoặc 337 nhãn, khoảng một đến hai giờ. Bảng phân công của báo cáo và bản hướng dẫn ghi theo cách này.

### Đọc báo cáo như người chấm

Đọc trọn 40 trang, kiểm lại từng chứng minh, từng ví dụ tính tay và tổng của các bảng. Các chứng minh đứng vững. Có ba chỗ viết chưa đủ chặt:

- Mục 4.6 dùng E[i, j] mà chưa nói nó là gì. Nay có định nghĩa và hai biên.
- Mệnh đề 2.1 nói mỗi phép trên hai từ máy là một lệnh. Với phép hiệu thì điều đó chỉ hiển nhiên khi gọi tên lệnh ấy ra: ANDN.
- Chương 7 còn ghi trình đọc màn hình "mới kiểm qua mã trang", là tình trạng trước chặng 33. Cái thật sự còn thiếu là một người dùng trình đọc màn hình.

**Bằng chứng.** Lập lại danh sách từ đầu: thứ hạng của Lucene trùng từng byte với lần trước, thứ hạng của hai cấu hình ViSearch cũng vậy. Một ca kiểm mới đọc danh
sách thật rồi đối chiếu mọi con số trong bản hướng dẫn; một ca khác đòi kết quả đã lưu phải đúng bằng những hệ thống mà trang Đánh giá gộp. Đưa tệp cũ vào thì cả
hai cùng trượt. 963 ca đạt, độ phủ nhánh của lõi vẫn là 903/908. Sau khi đưa bản sửa của chặng 33 lên, bộ soi khả năng tiếp cận chạy 36 lượt trên link công khai
và không còn vi phạm nào.

**Ý nghĩa.** Trước khi nhờ người khác làm một việc, hãy hỏi kết quả nào cần tới nó.

## Chặng 35. Viết lại lời văn của báo cáo

**Mục tiêu.** Bản cũ đủ ý nhưng đọc mệt. Sửa câu chữ của cả báo cáo mà không đụng tới số liệu, định lý và nguồn trích dẫn, và vẫn trong 40 trang.

### Khó đọc ở chỗ nào

Đếm trên phần văn xuôi, không kể bảng, hình và công thức:

| | Bản cũ | Bản mới |
|---|---|---|
| dấu chấm phẩy | 138 | 7 |
| dấu hai chấm | 101 | 18 |
| câu dài hơn 40 chữ | 45 | 15 |
| đoạn mở bằng một cụm in đậm | 46 | 0 |

Bản cũ hay nối ba bốn ý bằng dấu chấm phẩy, và mở đoạn bằng một cụm in đậm thay cho câu chuyển ý. Nó cũng nhắc tới p95, MRR hay kappa mà không nói đó là gì.
Bản mới tách câu, viết phần phân tích thành đoạn văn, nói trước mỗi thuật toán xem nó gỡ khó khăn nào, và giải thích bốn chỉ số ở mục 6.2. Trong 15 câu dài còn
lại, hơn nửa nằm ở chương chứng minh, nơi cắt câu ra thì điều kiện rời khỏi kết luận.

### Vẫn trong 40 trang

Dễ đọc hơn thì dài hơn: văn xuôi tăng từ khoảng 15 100 lên 16 400 chữ. Cỡ chữ và lề giữ nguyên, nên chỗ phải lấy từ nơi khác. Bỏ những câu nhắc lại điều bảng đã
nói, rút chữ trong ô bảng, đổi thứ tự vài đoạn để bảng không bị đẩy sang trang sau và để lại khoảng trắng.

### Sửa lời mà không sửa nghĩa

Sửa một câu toán rất dễ làm rơi một điều kiện. Một tập lệnh so hai bản: 45 định nghĩa, định lý, ví dụ và thuật toán còn đủ, 33 cái giống hệt từng chữ. 12 cái đổi
cách nói thì đọc so từng cái, nghĩa không đổi. Mọi con số, 34 nguồn trích dẫn và 11 công thức đứng riêng dòng của bản cũ đều còn. Số đo vẫn do chương trình đọc từ
`experiments/results/`, không gõ tay.

### Bảng phân công ghi rõ khối lượng

Bảng cũ chỉ ghi "kiểm lại chứng minh T1, T2", không cho biết phải kiểm bao nhiêu. Bảng mới ghi bằng số: 30 định lý, mệnh đề, bổ đề và ví dụ chia cho bốn người kiểm
chứng, 1 302 nhãn trên 651 tài liệu, 17 thí nghiệm chạy lại, thêm một dòng tổng. Bốn phát biểu 8.1 tới 8.4 của phần mở rộng trước đây chưa giao cho ai, nay đi cùng
T4. Ca kiểm số nhãn của bản hướng dẫn nay đọc cả bảng này.

**Bằng chứng.** 82 ca kiểm tài liệu, giao diện và nhãn đạt, trong đó có ca tính lại ví dụ ở mục 3.6 bằng chính chương trình. Tệp Word đúng lược đồ. Trên một bản
sao, điền thử mọi ô còn trống rồi thêm nhãn giả để xem trước bố cục: cả hai trường hợp vẫn đúng 40 trang.

**Ý nghĩa.** Người làm ra hệ thống đọc bản nào cũng hiểu. Báo cáo thì viết cho người chưa thấy nó bao giờ.

## Chặng 36. Phim giới thiệu năm phút

**Mục tiêu.** Đề đòi một video không quá 5 phút, trình bày luồng sử dụng chính và một ca kiểm chứng tính đúng. Bản cũ quay lại màn hình nên đủ ý mà khó xem hết. Bản mới
kể thành chuyện: bốn sinh viên ôn Toán rời rạc đêm trước hôm thi.

### Đề cương ôn thi làm khung cho phim

Mỗi người chỉ nhớ một chữ của bài toán cuối: tháp, đĩa, cọc, Hà Nội. Bốn trí nhớ lấy phần giao thì được tập rỗng, lấy hợp rồi gõ vào ViSearch thì ra ngay bài "Tháp Hà
Nội". Đề cương có năm mục, và mỗi lần tháo một bộ phận của máy ra xem lại đánh dấu được một mục: danh sách bài của một chữ là tập hợp (1.5), câu hỏi có AND, NOT là cây
biểu thức (5.3.3), nhảy gấp đôi rồi chia đôi là độ phức tạp, ca đối chứng dẫn sang chứng minh. Mục cuối giải bằng bốn cái bát, 15 bước.

### Số trong phim đều đọc từ máy

Màn hình trong phim chụp từ ứng dụng đang chạy trên kho 100 000 bài. Các con số cũng lấy ở đó:

| Trong phim | Lấy từ đâu |
|---|---|
| 5,0 ms cho câu hỏi bốn chữ | trang kết quả của ứng dụng |
| dải 339, 3 340, 3 486 và 5 451 bài | chỉ mục của kho 100 000 bài |
| 113 lần nhìn thay vì 4 866 | đếm phép so sánh khi giao sáu bài với dải "hà nội" |
| 26 523 bài có ít nhất một chữ, chấm trọn 154 bài | bộ đếm của WAND, ngưỡng hạng mười 14,40 |
| 3 bài, 4,07 ms so với 43,2 giây, thừa 0, thiếu 0 | `experiments/run_case.py` |
| 2 000 câu hỏi Boole, 1 000 lượt xếp hạng trùng vét cạn | thí nghiệm N2 |
| 43 định lý | thư mục Lean 4 |

Số trong phim là của lần chạy trên máy dựng phim, nên thời gian lệch chút ít so với bảng đo ở chương 6.

### Soát trước khi xuất

Phim có 9 000 khung hình, dài đúng 300 giây. Tập lệnh soát tìm khung thiếu, khung hỏng, chỗ đứng hình và khung lạc. Nó bắt được ba khung mất quầng sáng ở chỗ nối giữa
các tiến trình dựng, sai đúng một phần ba mươi giây, mắt thường khó thấy nhưng vẫn dựng lại.

Bốn nhân vật và người dẫn mỗi người một giọng, đều tổng hợp bằng máy, cuối phim có ghi rõ. Hai bộ nhận dạng tiếng Việt nghe lại từng câu. Vòng đầu bản thu sạch sai 3,6%
số chữ, có chỗ "chuồng bồ câu" nghe thành "trùng bồ câu". 16 câu được thu lại, mỗi câu từ 12 đến 50 lượt, lấy lượt hai máy nghe ra đúng nhất rồi dựng lại phần hình cho khớp
miệng. Giờ bản thu sạch sai 21/796 chữ (2,6%), tệp phim cuối có đủ nhạc và tiếng động sai 22 chữ (2,8%), phần lớn là tên riêng và chữ đồng âm.
Một cảnh bị chớp một khung ở phút 1:04 vì máy quay xuất phát lẫn trong cái tủ cũng được dời lại và dựng lại.

Phim đi kèm tệp phụ đề, không nằm trong kho mã, như slide và lời nói.

**Ý nghĩa.** Phim quảng cáo thì chỉ cần khoe chạy nhanh. Phim cho môn Toán rời rạc phải trả lời câu "vì sao nó đúng", nên ca đối chứng và phần chứng minh chiếm ba mươi giây.
