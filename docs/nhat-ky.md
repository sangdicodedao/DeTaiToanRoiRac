# Nhật ký tiến độ ViSearch

Nhật ký ghi theo từng chặng: chặng đó định làm gì, vướng ở đâu, nguyên nhân thật là gì, dòng mã nào đã đổi, lấy gì làm
bằng chứng, và điều đó có ý nghĩa gì. Phát biểu và chứng minh đầy đủ nằm trong báo cáo `docs/bao-cao.pdf`. Số đo chính
thức nằm trong `experiments/results/`. Số đo trong nhật ký lấy ngay lúc làm, có khi máy còn chạy việc khác, nên chỉ
dùng để so trước với sau.

- Máy: Intel Core i7-1165G7 (4 nhân, 8 luồng), RAM 31,7 GB, Windows 10.
- Kho thử lớn: 100 000 bài Wikipedia tiếng Việt, 77 274 609 âm tiết, 714 807 từ khác nhau.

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
bằng chứng ngữ cảnh nào, chấp nhận biến thể chỉ sai một chữ.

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
