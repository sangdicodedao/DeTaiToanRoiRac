# Giải thích mã nguồn lõi

Tài liệu này đi qua từng tệp trong `visearch/core/` theo thứ tự nên đọc, rồi tới phần chứng minh trong `lean/`. Mỗi phần
nói tệp đó làm gì, đưa một ví dụ tính được bằng tay, dừng lại ở những dòng mã đáng dừng, và nói điều gì sẽ hỏng nếu đổi
chúng.

- Chứng minh đầy đủ nằm ở chương 4 của báo cáo `docs/bao-cao.pdf`. Số hiệu định lý ở đây là số hiệu trong báo cáo.
- Những lỗi đã gặp khi viết và cách tìm ra chúng nằm trong `docs/nhat-ky.md`.
- Các đoạn mã dưới đây được `tests/test_docs.py` so từng dòng với mã nguồn. Sửa mã mà quên sửa tài liệu thì kiểm thử báo
  lỗi. Dòng `...` là chỗ đã lược bớt.

| Phần | Tệp | Nội dung | Bài toán |
|---|---|---|---|
| 1 | `bits.py` | Đếm bit, tìm bit, đọc ghi số trong dãy bit | nền cho T2, T4 |
| 2 | `setops.py` | Giao, hợp, hiệu trên danh sách sắp xếp | T1 |
| 3 | `bitset.py` | Tập hợp là xâu bit | T2 |
| 4 | `elias_fano.py`, `vbyte.py` | Nén dãy tăng và tìm trên dữ liệu nén | T4 |
| 5 | `segment.py` | Một đoạn chỉ mục: ba dãy nén cho mỗi từ | F1, F5 |
| 6 | `index.py`, `files.py` | Thêm, xóa, gộp, lưu | F5 |
| 7 | `textproc.py` | Văn bản tiếng Việt thành dãy âm tiết | F1 |
| 8 | `query.py`, `optimizer.py`, `evaluator.py` | Từ chuỗi truy vấn tới tập kết quả | F2, T3 |
| 9 | `fuzzy.py`, `resolver.py` | Cây BK, biến thể, cụm từ | F4, T6 |
| 10 | `ranking.py`, `titles.py` | BM25, TF-IDF, WAND, điểm tên bài | F3, T5 |
| 11 | `snippet.py` | Đoạn trích và tô sáng | F3 |
| 12 | `engine.py`, `metrics.py` | Ghép mọi thứ lại; gợi ý; độ đo | F2–F4, F6 |
| 13 | `fm_index.py` | Từ nào khớp mẫu có dấu * | phần mở rộng |
| 14 | `lean/` | Chứng minh mà máy kiểm được | M6 |

## Năm quy ước dùng khắp nơi

**Tập tài liệu là một mảng `int32` tăng ngặt.** Tăng ngặt nghĩa là không có phần tử lặp, nên mảng đúng là một tập hợp, và
mỗi tập chỉ có một cách viết. Ba phép toán tập hợp nhờ vậy chỉ cần đi một lượt từ trái sang phải.

**Khoảng luôn nửa mở.** `[low, high)` gồm `low` và không gồm `high`. Độ dài là `high - low`, hai khoảng kề nhau ghép lại
không trùng không hụt.

**`@njit` và `@kernel`.** Numba dịch hàm có dấu này ra mã máy trong lần chạy đầu tiên rồi lưu lại. `@kernel` là `@njit` kèm
một lời hứa: hàm chỉ đọc và ghi mảng có sẵn, không tạo mảng mới. Đổi lại, Numba bỏ được bộ đếm tham chiếu, thứ từng chiếm
hơn 80% thời gian của vòng lặp nóng. Đặt `NUMBA_DISABLE_JIT=1` thì chính những hàm này chạy như Python thường, chậm hơn
nhiều nhưng đo được độ phủ và dừng được từng dòng.

**Vì sao nhiều `U(...)` thế.** Từ máy có kiểu `uint64`. Trong Numba, `uint64` cộng với số nguyên thường (`int64`) cho ra số
thực `float64`, làm mất các bit cuối. Vì vậy mọi hằng số đứng cạnh một từ máy đều được bọc `U(...)`, tức `np.uint64`.

**Đọc không cần khóa.** Trạng thái của chỉ mục là một đối tượng `Snapshot` không bao giờ bị sửa. Muốn thay đổi thì tạo bản
mới rồi gán đè lên biến `snapshot`. Truy vấn cầm một bản từ đầu tới cuối, nên không bao giờ thấy chỉ mục đang sửa dở.

---

## 1. `bits.py`: làm việc trên từ máy 64 bit

Mọi mã nén và xâu bit đều dựa trên sáu hàm nhỏ. Ví dụ với `x = 1011000` (nhị phân): có ba bit 1, bit 1 thấp nhất ở vị trí
3, và các bit 1 nằm ở 3, 4, 6.

### Đếm số bit 1

```python
# bits.py
def popcount64(x):
    """Số bit 1 của x: cộng dồn theo cặp, bộ bốn, byte, rồi gom bằng một phép nhân."""
    x = x - ((x >> U(1)) & U(0x5555555555555555))
    x = (x & U(0x3333333333333333)) + ((x >> U(2)) & U(0x3333333333333333))
    x = (x + (x >> U(4))) & U(0x0F0F0F0F0F0F0F0F)
    return np.int64((x * U(0x0101010101010101)) >> U(56))
```

Bốn dòng, không vòng lặp:

1. Chia 64 bit thành 32 ô hai bit. Ô chứa hai bit *ab* có giá trị 2a + b; trừ đi *a* còn a + b, đúng là số bit 1 trong ô.
   Mặt nạ `0x5555…` (nhị phân 0101…) giữ lại bit *a* của mọi ô.
2. Cộng hai ô kề nhau thành ô bốn bit. Giá trị không quá 4 nên không tràn.
3. Cộng tiếp thành ô tám bit. Giá trị không quá 8, vừa bốn bit, nên có thể cộng trước rồi mới lọc.
4. Nhân với `0x0101…01` làm tám byte dồn hết vào byte cao nhất. Tổng không quá 64 nên cũng không tràn; dịch phải 56 bit
   để lấy byte đó.

### Tìm bit 1 thấp nhất

```python
# bits.py
def ctz64(x):
    """Vị trí bit 1 thấp nhất của x (yêu cầu x khác 0)."""
    return popcount64(~x & (x - U(1)))
```

Trừ 1 làm bit 1 thấp nhất thành 0 và mọi bit 0 đứng sau nó thành 1; phần phía trên giữ nguyên. Giao với `~x` chỉ còn đúng
các bit 0 ở cuối. Đếm chúng là ra vị trí cần tìm.

### Đọc một số nằm giữa dãy bit

```python
# bits.py
    index = pos >> 6
    shift = U(pos & 63)
    high = (words[index + 1] << U(1)) << (U(63) - shift)
    return np.int64(((words[index] >> shift) | high) & ((U(1) << U(width)) - U(1)))
```

`pos >> 6` là phép chia cho 64: số bắt đầu ở từ máy nào. `pos & 63` là số dư: bắt đầu ở bit thứ mấy của từ ấy. Số có thể
vắt sang từ máy kế tiếp, nên phần còn thiếu lấy từ `words[index + 1]`.

Dòng thứ ba dịch trái 1 rồi dịch tiếp 63 − shift, thay vì dịch thẳng 64 − shift. Khi số bắt đầu đúng đầu từ máy, `shift`
bằng 0 và ta sẽ phải dịch 64 bit. Đó là phép không xác định: bộ xử lý x86 chỉ nhìn sáu bit thấp của số bước dịch, nên coi
như không dịch, và rác của từ kế tiếp lẫn vào kết quả. Tách làm hai thì mỗi phép đều hợp lệ và cho ra 0 như mong muốn.

Hàm luôn đọc cả hai từ máy, kể cả khi không cần. Vì thế **mọi mảng bit phải có thêm một từ đệm ở cuối**. Quên từ đệm thì
chương trình đọc quá mảng mà không báo lỗi, vì mã máy không kiểm tra biên. CI chạy một lượt kiểm thử với
`NUMBA_BOUNDSCHECK=1` để canh chỗ này.

`skip_ones` và `skip_zeros` nhảy qua k bit 1 (hoặc bit 0) bằng cách trừ dần số đếm của từng từ máy, tới từ chứa đích thì gọi
`select64`. Nhờ vậy bỏ qua 64 bit chỉ tốn một phép đếm.

---

## 2. `setops.py`: giao, hợp, hiệu

### Giao trộn

Hai con trỏ `i`, `j` cùng đi từ trái sang phải. Với A = 1 4 6 9 và B = 2 4 9 10:

| Bước | a[i] | b[j] | Việc làm | Kết quả |
|---|---|---|---|---|
| 1 | 1 | 2 | 1 nhỏ hơn, không thể có trong B nữa: tiến `i` | |
| 2 | 4 | 2 | 2 nhỏ hơn: tiến `j` | |
| 3 | 4 | 4 | bằng nhau: ghi, tiến cả hai | 4 |
| 4 | 6 | 9 | tiến `i` | 4 |
| 5 | 9 | 9 | ghi, tiến cả hai | 4 9 |

```python
# setops.py
    while i < a.size and j < b.size:
        if a[i] == b[j]:
            out[k] = a[i]
            i += 1
            j += 1
            k += 1
        elif a[i] < b[j]:
            i += 1
        else:
            j += 1
    return out[:k].copy()
```

Vì sao bỏ `a[i]` được khi nó nhỏ hơn `b[j]`? Các phần tử của B đứng trước `j` đều nhỏ hơn mọi phần tử còn lại của A (đó là
bất biến ghi trong chú thích của hàm), còn các phần tử từ `j` trở đi đều không nhỏ hơn `b[j]`. Vậy `a[i]` không nằm trong
B. Mỗi bước tiến ít nhất một con trỏ nên có nhiều nhất |A| + |B| bước (Định lý 1.1, cũng là định lý được chứng minh bằng
Lean 4).

`.copy()` ở dòng cuối không thừa: `out[:k]` chỉ là một cách nhìn vào mảng lớn đã cấp phát, giữ nó thì giữ luôn cả mảng.

### Giao nhảy

Khi A có 10 phần tử còn B có 50 000, trộn phải đọc cả 50 000. Tìm kiếm nhảy đi từ vị trí hiện tại với bước 1, 2, 4, 8…
tới khi vượt qua `x`, rồi tìm nhị phân trong khoảng cuối:

```python
# setops.py
    while high < b.size and b[high] < x:
        low = high + 1
        high += step
        step *= 2
    high = min(high, b.size)
```

Với B = 0, 2, 4, 6… và đang đứng ở chỉ số 3, tìm phần tử đầu tiên không nhỏ hơn 50: `high` lần lượt là 3, 4, 6, 10, 18,
34; tại 34 giá trị là 68, đủ lớn. Đáp án nằm trong [19, 34], tìm nhị phân ra 25. Đích cách chỗ đứng g bước thì chỉ tốn
khoảng 2 log₂ g phép so sánh, nên tổng chi phí là O(|A| log(1 + |B|/|A|)) (Định lý 1.4).

Hàm `intersect` tự chọn: B dài gấp 16 lần A trở lên thì nhảy, không thì trộn. Số 16 lấy từ phép đo E1. Đổi thành 15 hay 17
không làm sai kết quả, chỉ đổi tốc độ.

---

## 3. `bitset.py`: tập hợp là xâu bit

Phần tử v ứng với bit thứ `v & 63` của từ máy thứ `v >> 6`. Giao, hợp, hiệu của hai tập là phép AND, OR, AND NOT trên từng
từ máy, mỗi lần được 64 phần tử (Mệnh đề 2.1).

Chỗ đáng chú ý là cách đọc ngược lại thành danh sách:

```python
# bitset.py
        while word != U(0):
            out[k] = (i << 6) + ctz64(word)
            k += 1
            word &= word - U(1)
```

`word &= word - 1` tắt đúng bit 1 thấp nhất, vì trừ 1 làm bit ấy thành 0, mọi bit thấp hơn thành 1 và giữ nguyên các bit cao hơn.
Vòng lặp vì thế chạy đúng bằng số phần tử của tập, không phải 64 lần cho mỗi từ máy. `BitSet.lean` chứng minh cả mẹo này lẫn cách
`ctz64` tìm bit 1 thấp nhất bằng phép đếm bit.

ViSearch dùng xâu bit ở ba chỗ mà nó chắc chắn có lợi: tập tài liệu còn sống, phép bù ở gốc kế hoạch, và hợp của từ ba danh
sách trở lên. Mọi chỗ khác dùng danh sách, vì phần lớn tập kết quả rất thưa.

---

## 4. `elias_fano.py`: nén mà vẫn tìm được

Dãy 3, 4, 7, 13, 14, 15, 21, 43 trong khoảng [0, 44) có n = 8, u = 44, nên l = ⌊log₂(44/8)⌋ = 2. Mỗi số bị cắt đôi: hai bit
cuối chép nguyên, phần còn lại (số chia cho 4) ghi vào một xâu bit H bằng cách đặt bit thứ *phần cao + thứ tự* lên 1:

| Số | 3 | 4 | 7 | 13 | 14 | 15 | 21 | 43 |
|---|---|---|---|---|---|---|---|---|
| Phần thấp | 11 | 00 | 11 | 01 | 10 | 11 | 01 | 11 |
| Phần cao h | 0 | 1 | 1 | 3 | 3 | 3 | 5 | 10 |
| Vị trí h + i | 0 | 2 | 3 | 6 | 7 | 8 | 11 | 17 |

H = `101100111001000001`, dài 18 bit. Tổng 16 + 18 = 34 bit, thay cho 256 bit nếu dùng số 32 bit.

Đọc lại được là nhờ một nhận xét: đứng trước bit 1 thứ i có đúng i bit 1, nên có p − i bit 0, và đó chính là phần cao.

```python
# elias_fano.py
def ef_value(words, low, high, width, i, p):
    """Giá trị phần tử thứ i khi biết bit 1 của nó nằm ở vị trí ``p``."""
    return ((p - high - i) << width) | read_bits(words, low + i * width, width)
```

`low` và `high` là vị trí bit bắt đầu của phần thấp và phần cao. Hai số này là tham số vì nhiều danh sách nằm nối tiếp nhau
trong cùng một mảng.

### Tìm phần tử nhỏ nhất không nhỏ hơn x, không giải nén

Đây là phép toán quan trọng nhất của lõi: giao trên dữ liệu nén và WAND đều gọi nó. Con trỏ (i, p) đang ở một phần tử; cần
tiến tới phần tử đầu tiên ≥ x.

```python
# elias_fano.py
    target = x >> width
    current = p - high - i
    if target > current:
        p = skip_zeros(words, p, target - current)
        i = p - high - target
        if i >= n:
            return n, p, u
        p = next_one(words, p)
```

Phần tử cần tìm có phần cao ít nhất bằng `target`. Mỗi bit 0 trong H tăng phần cao thêm 1, nên phải nhảy qua đúng
`target - current` bit 0. Chỗ vừa nhảy tới cho biết luôn số thứ tự: có `p - high` bit đứng trước, trong đó `target` bit 0,
còn lại là bit 1, tức `i`. Sau đó chỉ còn duyệt vài phần tử có cùng phần cao.

Thử tìm x = 16 trong dãy trên từ đầu: `target` là 4; bit 0 thứ tư của H nằm ở vị trí 9, nên ta đứng ở vị trí 10 với
i = 10 − 4 = 6; bit 1 kế tiếp ở vị trí 11 cho phần tử thứ 6 (đếm từ 0) là 21. Các phần tử 7, 13, 14, 15 không bị đụng tới.

Trước đoạn này hàm thử ngay phần tử kế tiếp. Với danh sách dày, đáp án thường là nó, và thử trước rẻ hơn nhảy.

### Lớp `EliasFano`

`ef_next_geq` cần một con trỏ đang đi tiến. Lớp `EliasFano` cho phép nhảy tới chỗ bất kỳ nhờ một thư mục ghi số bit 1 đứng
trước mỗi mốc 512 bit. Hai lần gọi `_count_below` cho biết nhóm phần tử có phần cao đúng bằng `target` bắt đầu và kết thúc
ở đâu, rồi tìm nhị phân trong nhóm. Nhờ thế trường hợp xấu nhất là O(log n) (Mệnh đề 4.2). Danh sách tài liệu không cần lớp
này vì luôn duyệt tiến; nó phục vụ thí nghiệm T4 và làm đối chứng trong kiểm thử.

`EliasFanoLists` là cùng ý ấy cho nhiều dãy nối nhau, chung một thư mục. Chỉ mục FM ở phần 13 cần nó vì mỗi bước tìm lại nhảy tới
một chỗ bất kỳ.

### `vbyte.py`

Mã đối chứng. Lưu khoảng cách giữa hai số kề nhau trừ 1, theo cơ số 128, mỗi chữ số một byte; bit cao nhất bằng 1 nghĩa là
còn byte nữa. Số 300 = 2 × 128 + 44 thành hai byte `10101100 00000010`. Khoảng cách nào cũng tốn ít nhất 8 bit, nên danh
sách dày thì thua Elias–Fano. Mã này vẫn được dùng thật khi ghi tệp, cho các dãy số nhỏ như độ dài tài liệu.

---

## 5. `segment.py`: một đoạn chỉ mục

Đoạn là một chỉ mục ngược hoàn chỉnh cho các tài liệu có số hiệu trong `[base, base + span)`, dựng xong thì không sửa nữa.
Lấy ba tài liệu:

    0: học toán rời rạc      1: toán học là học      2: đại học

Từ "học" xuất hiện 1, 2, 1 lần. Đoạn lưu ba dãy tăng ngặt, mỗi dãy một mã Elias–Fano:

| Dãy | Giá trị | Ý nghĩa |
|---|---|---|
| tài liệu | 0, 1, 2 | số hiệu trừ `base` |
| tổng dồn tần suất trừ 1 | 0, 2, 3 | tần suất là hiệu hai số kề nhau: 1, 2, 1 |
| vị trí cộng dồn | 0, 2, 4, 6 | tài liệu sau bắt đầu ngay sau vị trí cuối của tài liệu trước |

Tần suất và vị trí vốn không tăng. Cộng dồn lên thì thành tăng ngặt, và cả chỉ mục chỉ cần đúng một loại mã.

**Không lưu con trỏ.** Kích thước của mỗi dãy tính được từ số phần tử và giá trị lớn nhất, nên chỗ bắt đầu của mọi danh
sách suy ra bằng một phép cộng dồn:

```python
# segment.py
    for t in range(df.size):
        out[t] = bit
        n = np.int64(df[t])
        bit += ef_bits(n, span) + ef_bits(n, cf[t]) + ef_bits(cf[t], pos_total[t])
```

**Dựng đoạn bằng sắp xếp đếm.** `_scatter` quét các âm tiết theo thứ tự (tài liệu, vị trí) và bỏ mỗi âm tiết vào ngăn của từ
tương ứng. Vì quét theo thứ tự ấy nên trong mỗi ngăn, các lần xuất hiện tự có thứ tự; không cần gọi hàm sắp xếp nào. Chi phí
tỷ lệ với số âm tiết.

**Địa chỉ của âm tiết.** Để tìm cụm từ, mọi âm tiết trong đoạn được đánh địa chỉ trên một trục số chung, giữa hai tài liệu
chừa một ô trống:

```python
# segment.py
        start = np.zeros(self.span, dtype=np.int64)
        np.cumsum(self.doc_len[:-1].astype(np.int64) + 1, out=start[1:])
```

Ba tài liệu trên bắt đầu ở địa chỉ 0, 5, 10. "toán" có địa chỉ 1, 5; "học" có địa chỉ 0, 6, 8, 11. Tìm cụm "toán học" là
tìm địa chỉ p sao cho "toán" ở p và "học" ở p + 1, tức {1, 5} ∩ {0, 6, 8, 11} − 1 = {1, 5} ∩ {5, 7, 10} = {5}: đầu tài liệu
1 (Mệnh đề 2.2). Bỏ số `+ 1` đi thì âm tiết cuối của tài liệu này dính vào âm tiết đầu của tài liệu sau, và máy tìm thấy
những cụm từ không hề có.

**Gộp hai đoạn.** `merge_segments` đi hai lượt trên cùng một hàm: lượt đầu chỉ đo kích thước, lượt sau mới ghi. Kích thước
bit của một danh sách chỉ biết được sau khi đã bỏ các tài liệu đã xóa, nên không thể cấp phát trước. Đo trước rồi ghi vào
đúng chỗ thì không phải giữ dữ liệu đã giải nén của cả đoạn trong bộ nhớ.

---

## 6. `index.py`: thêm, xóa, lưu

### Thêm

Mỗi lần thêm tạo một đoạn mới ở cuối. Để số đoạn không tăng mãi, hai đoạn cuối được gộp khi đoạn trước không lớn hơn hai
lần đoạn sau:

```python
# index.py
        while len(self.snapshot.segments) >= self.fixed + 2:
            before, last = self.snapshot.segments[-2:]
            if before.n_tokens > 2 * last.n_tokens:
                break
            self._merge_at(len(self.snapshot.segments) - 2)
```

Lúc vòng lặp dừng, mỗi đoạn lớn hơn hai lần đoạn đứng sau, nên một chỉ mục n âm tiết có không quá 2 + log₂ n đoạn. Chi phí
gộp chia đều ra là O(log n) cho mỗi âm tiết được thêm (Mệnh đề 7.1). Gộp hết thành một đoạn sau mỗi lần thêm thì tìm nhanh hơn
một chút, nhưng thêm một tài liệu phải chép lại cả chỉ mục. `fixed` là số đoạn đầu không bao giờ gộp: bằng 0 ở bản cài, bằng
1 ở bản trực tuyến, nơi đoạn 100.000 bài có sẵn không nằm trọn trong bộ nhớ.

### Xóa

Danh sách nén không sửa được, nên xóa một tài liệu chỉ là tắt một bit trong `live`. Còn một việc: công thức điểm cần đúng
số tài liệu chứa mỗi từ. `deleted_df` ghi số tài liệu đã xóa của từng từ, và `df` trừ nó đi:

```python
# index.py
        return total - self.deleted_df.get(term, 0)
```

Vì vậy hàm `delete` đòi đúng văn bản đã dùng khi thêm, và từ chối nếu số âm tiết không khớp. Khi quá 20% tài liệu trong các
đoạn là đã xóa, `compact` gộp lại và bỏ hẳn chúng.

Kết quả sau mọi chuỗi thêm, xóa, gộp giống hệt chỉ mục dựng lại từ đầu (Mệnh đề 7.2). Kiểm thử trạng thái trong
`tests/test_index.py` sinh các chuỗi như vậy và so từng danh sách.

### Lưu

Thứ tự ghi quyết định việc máy tắt giữa chừng có làm hỏng dữ liệu hay không:

1. ghi các tệp đoạn mới (chưa ai trỏ tới chúng);
2. thay `manifest.json` bằng một phép đổi tên, thời điểm duy nhất mà trạng thái trên đĩa thay đổi;
3. xóa các tệp đoạn không còn dùng.

Dừng ở bước nào thì `manifest.json` cũng trỏ tới một bộ tệp đầy đủ, cũ hoặc mới. `files.py` lo phần đổi tên cho chắc:

```python
# files.py
    with open(temporary, "wb") as handle:
        write(handle)
        handle.flush()
        os.fsync(handle.fileno())
```

Thiếu `fsync` thì hệ điều hành có thể đổi tên trước khi nội dung kịp xuống đĩa; mất điện đúng lúc đó để lại một tệp đúng tên
nhưng rỗng.

Mỗi `fsync` phải chờ đĩa ghi xong, nên `Library.add` không lưu chỉ mục. Dịch vụ gọi `Library.save` một lần sau cả lượt nạp:
50 tệp cần 8 lần `fsync` cho chỉ mục thay vì 200. Máy tắt giữa lượt cũng không mất gì, vì tài liệu đã nằm trong kho và lần mở
sau sẽ lập chỉ mục bù.

---

## 7. `textproc.py`: tiếng Việt thành dãy âm tiết

`tokenize("Hoà bình ở ÐÔNG á")` cho `hòa bình ở đông á`. Bốn việc xảy ra theo thứ tự:

1. **Bỏ ký tự ẩn** (gạch nối mềm, khoảng trắng rộng 0) rồi **chuẩn hóa NFC**. Phải bỏ trước: một ký tự ẩn có thể chen giữa
   chữ cái và dấu của nó, làm phép chuẩn hóa không ghép được hai thứ lại.
2. **Cắt âm tiết** bằng biểu thức `[^\W_]+`: mọi dãy chữ và số liền nhau.
3. **Viết thường**, đổi chữ Eth thành đ, đổi số mũ và chỉ số thành số thường ("m²" thành "m2").
4. **Đặt lại dấu thanh** vào một chỗ duy nhất cho mỗi vần.

Việc thứ tư là phần đặc thù của tiếng Việt:

```python
# textproc.py
    marked = [i for i in range(start, end) if letters[i] in _MARKED_VOWELS]
    if marked:
        return marked[-1]
    if end < n:
        return end - 1
    return start + (1 if end - start == 3 else 0)
```

`start` và `end` bao quanh cụm nguyên âm. Có chữ mang dấu phụ (ă â ê ô ơ ư) thì dấu thanh ở chữ như vậy cuối cùng: "thuở",
"khuyến". Có phụ âm cuối thì ở nguyên âm cuối: "toán", "hoàng". Âm tiết mở thì ở giữa nếu có ba nguyên âm ("khoái"), còn lại
ở nguyên âm đầu ("hòa", "thúy", "là").

Hai trường hợp dễ sai nằm ngay trên đoạn này:

```python
# textproc.py
    glide = letters[: start + 1]
    if glide == "qu" or (glide == "gi" and start + 1 < n and letters[start + 1] in _VOWELS):
        start += 1
```

Chữ u trong "quý" thuộc âm đầu, nên dấu ở y. Chữ i trong "già" cũng thuộc âm đầu, nhưng trong "gì" thì i lại là nguyên âm;
phân biệt bằng việc sau nó còn nguyên âm hay không.

**Cắt khúc trước khi chuẩn hóa.** `_CHUNKS` chia văn bản thành khúc tối đa 100 000 ký tự, cắt ngay trước một ký tự ASCII.
Hàm NFC của Python trên Windows chậm bậc hai khi văn bản dài vài triệu ký tự. Cắt ở chỗ đó an toàn vì ký tự ASCII không bao
giờ ghép với ký tự đứng trước nó.

**`symbol_codes`** đổi mỗi chữ thành `8 × mã chữ nền + số hiệu dấu thanh`. Hai chữ chỉ khác dấu thanh có cùng thương khi chia
cho 8, nên phần sau so sánh được chúng bằng một phép dịch bit.

---

## 8. Truy vấn Boole: `query.py`, `optimizer.py`, `evaluator.py`

### Phân tích cú pháp

Mỗi luật của văn phạm là một hàm: `parse_or` gọi `parse_and`, `parse_and` gọi `parse_not`, `parse_not` gọi `parse_atom`.
Hàm gọi sâu hơn thì phép toán gắn chặt hơn, nên `a OR b AND c` được hiểu là `a OR (b AND c)` mà không cần bảng độ ưu tiên.

```python
# query.py
        while self.current.kind in ("AND", "NOT", "(", "PHRASE", "WORD"):
            if self.current.kind == "AND":
                self.advance()
            children.append(self.parse_not())
```

Hai từ đứng cạnh nhau được hiểu là AND, nên vòng lặp tiếp tục khi gặp bất cứ thứ gì mở đầu được một toán hạng.

Mỗi ký hiệu nhớ vị trí của nó trong **chuỗi người dùng gõ**, trước khi chuẩn hóa. Có thế con trỏ báo lỗi mới chỉ đúng chỗ
trong ô nhập.

### Tối ưu

`visit` trả về một cặp (cây, có phải lấy phần bù không). Cây trả về không bao giờ chứa NOT. Với AND, các vế được chia hai
nhóm: P_i không bù và D∖N_j có bù.

```python
# optimizer.py
            case And(children):
                positive, negative = _split([visit(child) for child in children])
                if not positive:  # giao các (D trừ N_j) = D trừ (hợp các N_j)
                    return Plan(union(negative), True)
                node = intersection(positive)
                return Plan(Diff(node, union(negative)) if negative else node, False)
```

Đó là hai đẳng thức: ∩(D∖N_j) = D∖(∪N_j), và P ∩ (D∖N) = P∖N. Bốn ví dụ chạy thật:

| Người dùng viết | Kế hoạch | Bù ở gốc |
|---|---|---|
| `NOT a AND NOT b` | a OR b | có |
| `NOT (NOT a AND NOT b)` | a OR b | không |
| `(a OR b) AND NOT c` | (a OR b) trừ c | không |
| `NOT (a OR NOT b) AND c` | c AND (b trừ a) | không |

Phép bù phải đụng tới cả kho; nhờ các biến đổi này nó xuất hiện nhiều nhất một lần, ở gốc (Mệnh đề 3.2). Ngữ nghĩa không
đổi: Định lý 3.1, chứng minh bằng quy nạp theo cây và kiểm lại bằng Lean 4.

`unique.sort(key=size)` xếp các vế của phép giao theo cỡ tăng dần, vì kết quả trung gian không bao giờ lớn hơn tập nhỏ nhất.
Thứ tự này tốt nhất trong trường hợp xấu nhất (Mệnh đề 3.3), và trên mọi dữ liệu cũng không đọc quá 2 − 2/m lần thứ tự tốt nhất
của m danh sách (Mệnh đề 3.5).

### Tính

`_run` tính từng nút và ghi lại một bước nhật ký để giao diện vẽ cây. Ba chỗ tiết kiệm:

- vế trước đã rỗng thì bỏ qua các vế sau;
- vế trước nhỏ hơn vế sau 16 lần trở lên thì không giải nén vế sau mà tìm từng phần tử ngay trên dữ liệu nén;
- phép trừ được đổi thành L ∖ R = L ∖ (L ∩ R):

```python
# evaluator.py
            before = docs
            common, second = _intersect_with(docs, right, resolver)
            docs = difference_merge(before, common)
```

Nhìn thì thừa một phép giao. Nhưng `L ∩ R` tính được trên dữ liệu nén khi L nhỏ, nên `rau AND NOT của` không phải giải nén
danh sách gần 90 000 phần tử của "của".

---

## 9. Gõ sai và gõ không dấu: `fuzzy.py`, `resolver.py`

### Khoảng cách

Chi phí được nhân đôi để luôn là số nguyên: một phép sửa thường tốn 2, đổi dấu thanh tốn 1.

```python
# fuzzy.py
            cost = 0 if x == y else (TONE if (x >> 3) == (y >> 3) else UNIT)
            best = min(diagonal + cost, row[j] + UNIT, row[j + 1] + UNIT)
            diagonal = row[j + 1]
            row[j + 1] = best
```

`x >> 3` là phép chia cho 8, bỏ phần dấu thanh. Bảng quy hoạch động chỉ giữ một hàng: `row[j + 1]` lúc chưa ghi đè là ô phía
trên, `row[j]` là ô bên trái, còn `diagonal` giữ ô chéo sắp bị mất. Quên dòng `diagonal = row[j + 1]` thì ô chéo của cột sau
sẽ sai.

### Cây BK

Gốc là một từ bất kỳ. Mọi từ nằm dưới cạnh nhãn k đều cách nút cha đúng k. Khi tìm các từ cách q không quá δ, tại một nút
cách q khoảng d, chỉ các nhánh có nhãn trong [d − δ, d + δ] mới có thể chứa đáp án:

```python
# fuzzy.py
        next_node = child[node]
        while next_node >= 0:
            if d - radius <= edge[next_node] <= d + radius:
                stack[top] = next_node
                top += 1
            next_node = sibling[next_node]
```

Ví dụ: tìm "tưởng" với δ = 0,5, gốc là "trường". Khoảng cách tới gốc là 1,5 (thừa chữ r và sai dấu), nên chỉ đi vào các cạnh
có nhãn từ 1 tới 2. Từ "trương" nằm ở cạnh 0,5: bất đẳng thức tam giác cho biết nó cách "tưởng" ít nhất 1, nên cả nhánh ấy bị
bỏ mà không phải tính thêm khoảng cách nào (Định lý 6.2).

Phép cắt tỉa chỉ đúng khi khoảng cách là một metric (Định lý 6.1). Đây không phải chuyện hình thức: cho "đổi dấu này thành
dấu khác" giá 1,5 và "thêm bỏ dấu" giá 0,5 thì tam giác hỏng, và cây bỏ sót từ (Ví dụ 6.3 trong báo cáo).

Cây được lưu bằng các mảng số nguyên theo kiểu con đầu, em kế, không có đối tượng Python nào. Sau khi xây, `_in_visit_order`
đánh số lại các nút theo đúng thứ tự phép tìm sẽ đi qua. Số phép tính không đổi, nhưng nút kế tiếp thường đã có sẵn trong bộ
nhớ đệm, nên tìm nhanh hơn khoảng hai lần.

### Từ một lá tới tập tài liệu

`Resolver` trả lời câu hỏi "từ người dùng gõ ứng với những từ nào của kho". Gõ không dấu "truong" ứng với trường, trưởng,
trương…; bật chịu lỗi thì thêm các từ trong bán kính δ. Kết quả của lá là hợp các danh sách của chúng.

Có hai cây BK: một trên từ nguyên dấu, một trên dạng bỏ dấu. Truy vấn không dấu phải so với dạng bỏ dấu, nếu không thì
"truong" cách "trường" tới 2 (ư, ơ là hai chữ khác u, o).

Khi tính điểm, một biến thể ở khoảng cách d được tính bằng 4^(−d) lần của từ gõ đúng:

```python
# resolver.py
                (segment.vocab[v.text], VARIANT_SCALE >> round(2 * v.distance))
```

`VARIANT_SCALE` là 16, nên khoảng cách 0; 0,5; 1; 1,5; 2 cho các số nguyên 16, 8, 4, 2, 1. Tần suất nhân sẵn 16 vẫn là số
nguyên, nên nén được như danh sách thường. Mọi biến thể gộp thành **một** đơn vị tính điểm. Nếu để chúng thành các từ riêng,
tài liệu chứa một từ hiếm viết sai sẽ đứng đầu, vì từ càng hiếm thì idf càng lớn.

---

## 10. Xếp hạng: `ranking.py`, `titles.py`

### Một phép tính tay

Tìm "toán học" trong ba tài liệu ở phần 5. N = 3, độ dài trung bình 10/3.

| | "toán" | "học" |
|---|---|---|
| số tài liệu chứa | 2 | 3 |
| idf = ln(1 + (N − n + 0,5)/(n + 0,5)) | ln 1,6 = 0,4700 | ln(8/7) = 0,1335 |

Tài liệu 1 ("toán học là học") dài 4, nên K = 1,2 × (0,25 + 0,75 × 4 / 3,333) = 1,38. "toán" xuất hiện 1 lần:
0,4700 × 1 × 2,2 / (1 + 1,38) = 0,4345. "học" xuất hiện 2 lần: 0,1335 × 2 × 2,2 / (2 + 1,38) = 0,1738. Tổng 0,6083, cao nhất
trong ba tài liệu. Bảng "vì sao?" trên giao diện hiện đúng các con số này.

### Đống giữ k kết quả tốt nhất

```python
# ranking.py
def _worse(score_a, doc_a, score_b, doc_b):
    return score_a < score_b or (score_a == score_b and doc_a > doc_b)
```

Đây là quy tắc phá hòa cố định: điểm bằng nhau thì số hiệu nhỏ đứng trước. Gốc của đống là kết quả **kém nhất** trong k kết
quả đang giữ, nên xét một tài liệu mới chỉ cần so với gốc.

### WAND trong một cửa sổ

Mỗi đoạn được chia thành cửa sổ 16 tài liệu. `limits[r, w]` là cận trên của điểm mà đơn vị r có thể đóng góp cho một tài liệu
trong cửa sổ w. Ngưỡng là điểm của kết quả kém nhất đang giữ. Các con trỏ được xếp theo tài liệu chúng đang chỉ, rồi cộng dồn
cận từ trái sang:

```python
# ranking.py
            threshold = scores[0] if size == k else -1.0
            total = 0.0
            pivot = -1
            for a in range(m):
                r = order[a]
                if cur[r, DOC] >= stop:
                    break
                total += limits[r, w]
                if total >= threshold:
                    pivot = a
                    break
            if pivot < 0:
                break
```

Vị trí đầu tiên mà tổng dồn đạt ngưỡng gọi là *trục*. Mọi tài liệu nhỏ hơn tài liệu của trục chỉ có thể chứa các đơn vị đứng
trước trục, tổng cận của chúng chưa tới ngưỡng, nên các con trỏ đứng trước nhảy thẳng tới tài liệu của trục. Không có trục
thì cả phần còn lại của cửa sổ bị bỏ.

Ba chi tiết quyết định đúng hay sai:

- **`>=`, không phải `>`.** Tài liệu có điểm bằng đúng ngưỡng vẫn có thể thắng nhờ số hiệu nhỏ hơn, nhất là khi các cửa sổ
  không được xét theo thứ tự số hiệu.
- **`-1.0` khi chưa đủ k kết quả.** Mọi tổng cận đều không âm nên luôn đạt ngưỡng, và mọi tài liệu khớp đều được chấm. Dùng 0
  ở đây thì vẫn đúng, nhưng −1 nói rõ ý hơn.
- **`_SLACK`.** Cận được nhân với 1 + 10⁻⁹. Cộng số thực có sai số làm tròn; không nới thì cận có thể nhỏ hơn điểm thật ở chữ
  số cuối và WAND bỏ sót một tài liệu đáng được chọn.

### Xét cửa sổ hứa hẹn trước

```python
# ranking.py
        first = min(max(FIRST_WINDOWS, k), totals.size)
        wanted = np.sort(np.argpartition(-totals, first - 1)[:first])
        for _ in range(2):
            cursors = _open_cursors(*packed, segment.span)
            size, count = _wand(packed[0], cursors, wanted, shift, limits, totals, order, *fixed, size)
            scored += count
            totals[wanted] = -math.inf
            wanted = np.flatnonzero(totals >= (scores[0] if size == k else 0.0))
```

Lượt đầu xét 32 cửa sổ có tổng cận lớn nhất. Kết quả tốt thường nằm ở đó, nên ngưỡng lên cao ngay. Lượt sau chỉ còn các cửa sổ
đủ sức vượt ngưỡng, thường là rất ít. `np.sort` là bắt buộc: con trỏ trên dữ liệu nén chỉ đi tiến. Gán −∞ cũng bắt buộc: thiếu
nó thì một cửa sổ được xét hai lần và cùng một tài liệu vào đống hai lần.

Tài liệu bị bỏ luôn có điểm dưới ngưỡng, và ngưỡng không bao giờ giảm. Vì vậy kết quả trùng với vét cạn dù xét cửa sổ theo thứ
tự nào (Định lý 5.2).

### Cận còn đúng khi kho thay đổi

BM25 phụ thuộc độ dài trung bình của cả kho, số này đổi sau mỗi lần thêm hoặc xóa. Tính lại mọi cận sau mỗi lần như vậy thì mất
hết ý nghĩa của cập nhật tăng dần. Đoạn lưu đỉnh theo độ dài trung bình của **riêng nó**, vốn không đổi, rồi khi tìm thì nhân
với một tỷ số:

```python
# ranking.py
    ratio = max(1.0, avgdl / segment.avgdl) if bm25 and segment.avgdl else 1.0
```

Bổ đề 5.1 chứng minh rằng nhân như thế luôn cho một cận trên đúng.

### Điểm tên bài

`titles.py` cộng điểm cho bài có tên chứa đủ mọi từ của truy vấn. WAND chỉ biết điểm toàn văn, nên phải hỏi: cộng thêm rồi thì
k bài đầu có còn tìm được không? Mệnh đề 5.4 trả lời có: chỉ cần chấm lại hợp của k bài đầu theo toàn văn và các bài được cộng.

```python
# titles.py
    candidates = np.union1d(best.docs, bonus.docs).astype(np.int32)
    scores = score_all(snapshot, units, candidates, model)
    bonus.add_to(scores, candidates)
    ranked = best_first(candidates, scores, k)
```

Điểm tên bài chỉ biết tên có những từ nào, không biết thứ tự, nên "Hoa Kỳ" và "Kỳ Hoa" được cộng như nhau. Vì vậy tên trùng khít
truy vấn được cộng hai lần. Muốn biết tên có trùng khít không thì chẳng cần đọc lại tên: tên dài đúng m từ mà chứa cụm gồm m từ
thì tên chính là cụm ấy, và cả hai điều đều có sẵn trong chỉ mục.

```python
# titles.py
    same = doc_lengths(resolver.snapshot, docs) == len(words)
    if same.any():
        held = [found for found, _ in resolver.places(Phrase(tuple(words)), docs[same])]
        same[:] = False
        same[np.searchsorted(docs, np.concatenate(held))] = True
```

Chứng minh Mệnh đề 5.4 chỉ dùng một điều về điểm thưởng là nó không âm, nên nhân đôi vẫn đúng.

---

## 11. `snippet.py`: đoạn trích

Chỗ khớp lấy thẳng từ danh sách vị trí của chỉ mục, tính bằng số thứ tự âm tiết. Văn bản chỉ phải quét một lượt để đổi số thứ
tự âm tiết sang vị trí ký tự, và lượt quét ấy làm trên cả mảng:

```python
# snippet.py
    edges = np.flatnonzero(inside[1:] != inside[:-1])
    return edges[::2], edges[1::2]
```

`inside[i]` cho biết ký tự có thuộc một âm tiết hay không. Âm tiết bắt đầu và kết thúc đúng ở những chỗ hai ký tự kề nhau khác
loại, nên các chỗ đổi ở vị trí chẵn là đầu, ở vị trí lẻ là cuối.

`_best_window` chọn cửa sổ 45 âm tiết chứa nhiều từ khóa khác nhau nhất, rồi tới chỗ các từ ấy nối liền nhau đúng thứ tự gõ,
rồi tới chỗ sớm nhất. Dời một cửa sổ sang trái tới khi mép phải chạm chỗ khớp cuối cùng bên trong thì không mất chỗ khớp nào,
nên chỉ cần thử các cửa sổ kết thúc ở một chỗ khớp:

```python
# snippet.py
        streak = streak + 1 if first == reached and leaf > previous else 1
        reached, previous = first + length, leaf
        last[leaf] = first
        starts = [start for start in last.values() if start >= reached - width]
        found = len(starts), streak >= len(starts)
```

`last` giữ chỗ bắt đầu gần mép phải nhất của từng từ khóa, nên `min(starts)` là chỗ bắt đầu muộn nhất mà cửa sổ vẫn còn đủ các
từ ấy. `streak` đếm các chỗ khớp cuối đang nối đuôi nhau theo thứ tự gõ. Nó bằng số từ khóa trong cửa sổ đúng khi cửa sổ là
nguyên văn các từ ấy.

Bản trước ưu tiên nơi có nhiều chỗ khớp nhất. Quy tắc ấy hay chọn trúng danh sách và mục liên kết ở cuối bài: gõ "hoa kỳ" thì
đoạn trích là một dãy đường dẫn thay vì câu đầu tiên nói Hoa Kỳ là gì.

Chỗ khớp được đặt gần giữa đoạn trích để người đọc thấy cả phần trước lẫn phần sau. Gần đó có đầu câu thì bắt đầu ở đầu câu.

---

## 12. `engine.py`: ghép lại

`SearchEngine.search` chọn cách tìm. Ở chế độ tự nhận biết, có AND, OR, NOT viết hoa hoặc `~1`, `~2` thì chắc chắn là truy vấn
Boole. Chỉ có ngoặc kép thì thử Boole trước, sai cú pháp thì tìm như câu thường, vì người gõ có thể chỉ dùng ngoặc kép như
trong lời văn.

### Theo một truy vấn từ đầu tới cuối

Người dùng gõ `học AND NOT (đại OR rạc)` trên ba tài liệu mẫu ở phần 5:

1. `parse` dựng cây: AND có hai con, từ "học" và phép NOT; dưới NOT là OR của hai từ.
2. `_resolver` thấy truy vấn có dấu nên không mở rộng sang từ khác dấu.
3. `optimize` đổi thành `học trừ (đại OR rạc)`, không cần phần bù.
4. `evaluate` giải nén "học" được {0, 1, 2}; hợp "đại" với "rạc" được {0, 2}; trừ đi còn {1}.
5. Các lá không nằm dưới NOT, ở đây chỉ có "học", được dùng để tính điểm và tô sáng.
6. `hits` đọc vị trí của "học" trong tài liệu 1 từ chỉ mục: âm tiết thứ 1 và thứ 3, đếm từ 0.
7. Lớp dịch vụ lấy văn bản của tài liệu 1 từ SQLite, gọi `make_snippet`, rồi trả JSON.

### Câu gợi ý

`suggest` chỉ thay một từ khi có bằng chứng. Bằng chứng là số tài liệu mà biến thể đứng cạnh các âm tiết bên cạnh nó trong truy
vấn: "chiên tranh" bị sửa thành "chiến tranh" vì cụm thứ hai có trong nhiều tài liệu gấp bội, còn "chiên" đứng một mình thì được
để yên vì là một từ có thật. Các ngưỡng 30 và 300 lần chọn từ thí nghiệm E12, thiên về im lặng: gợi ý sai làm phiền hơn không
gợi ý.

Mỗi lần chỉ được thay bằng từ sai một chữ, mà "dicj" vừa mất dấu vừa nhầm một chữ. Vì vậy cả câu được sửa hết lượt này tới lượt
khác cho tới khi đứng yên: lượt đầu ra "dich", lượt sau ra "dịch". Vòng lặp chắc chắn dừng, vì mỗi lần thay thì một trong hai
điều xảy ra. Hoặc từ cũ không có trong kho còn từ mới thì có, nên số từ vắng mặt giảm đi một. Hoặc từ cũ có trong kho, khi đó số
tài liệu làm bằng chứng cho từ mới phải lớn hơn hẳn của từ cũ, nên tổng bằng chứng của cả câu tăng lên. Số từ vắng mặt không bao
giờ tăng lại, và tổng bằng chứng không vượt quá số tài liệu nhân với số cặp từ kề nhau, nên chỉ có hữu hạn lần thay.

Quên bật bộ gõ thì câu được giải mã phím trước, rồi chỉ những chữ chưa có dấu thanh mới được sửa tiếp. Đã gõ "quaanj" thì người gõ
đã tự chọn dấu nặng, nên "quận" được giữ nguyên dù "quân" hay gặp hơn; còn "ddai" chưa có dấu thanh thì có thể là gõ sót phím.

### `metrics.py`

Precision@k, độ chính xác trung bình, nDCG@k và kappa của Cohen, viết đúng theo định nghĩa. Tài liệu chưa có nhãn được coi là
không liên quan; giao diện luôn ghi kèm tỷ lệ kết quả đã có nhãn để người đọc biết con số đáng tin tới đâu.

---

## 13. `fm_index.py`: từ nào khớp mẫu?

`th*ng` hỏi những từ nào của kho bắt đầu bằng "th" và kết thúc bằng "ng". Từ điển xếp theo thứ tự chữ cái chỉ giúp được phần
đầu; với `*egger` thì phải đọc hết các từ. Chỉ mục FM trả lời được mọi dạng mẫu bằng cùng một phép toán, và chiếm ít chỗ hơn
chính từ điển.

### Một ví dụ tính tay

Từ điển có bốn từ: an, ba, ban, lan. Viết chúng nối nhau, mỗi từ kẹp giữa hai dấu $, rồi khép lại bằng #:
`$an$ba$ban$lan$#`. Xếp mọi hậu tố tăng dần, dấu $ nhỏ hơn mọi chữ, dấu # lớn hơn mọi chữ:

| Hàng | Hậu tố | Đứng ngay trước | Hàng | Hậu tố | Đứng ngay trước |
|---|---|---|---|---|---|
| 0 | `$an$ba$ban$lan$#` | | 8 | `an$#` | l |
| 1 | `$ba$ban$lan$#` | n | 9 | `ba$ban$lan$#` | $ |
| 2 | `$ban$lan$#` | a | 10 | `ban$lan$#` | $ |
| 3 | `$lan$#` | n | 11 | `lan$#` | $ |
| 4 | `$#` | n | 12 | `n$ba$ban$lan$#` | a |
| 5 | `a$ban$lan$#` | b | 13 | `n$lan$#` | a |
| 6 | `an$ba$ban$lan$#` | $ | 14 | `n$#` | a |
| 7 | `an$lan$#` | b | 15 | `#` | $ |

Các hậu tố cùng bắt đầu bằng một chuỗi luôn đứng liền nhau: "an" chiếm hàng 6, 7, 8. Các từ đã xếp tăng, nên dấu $ đứng trước
từ thứ k (đếm từ 0) nằm đúng ở hàng k.

Chỉ mục không giữ bảng này. Nó chỉ giữ cột "đứng ngay trước", viết thành một danh sách hàng cho mỗi ký hiệu:

A($) = 6, 9, 10, 11, 15; A(a) = 2, 12, 13, 14; A(b) = 5, 7; A(l) = 8; A(n) = 1, 3, 4.

Đó lại là một chỉ mục ngược, nên nén được bằng Elias–Fano như mọi danh sách khác.

### Tìm lùi

Tìm `*an`, tức mọi từ kết thúc bằng "an". Đọc mẫu từ phải sang trái:

1. Các dấu $ đứng sau một từ nằm ở hàng [1, 5).
2. Hậu tố nào là chữ n đứng trước một trong các hàng ấy? A(n) có 0 phần tử nhỏ hơn 1 và 3 phần tử nhỏ hơn 5. Các hậu tố bắt
   đầu bằng n đứng từ hàng 12. Vậy "n$" chiếm hàng [12 + 0, 12 + 3) = [12, 15).
3. Làm lại với chữ a: A(a) có 1 phần tử nhỏ hơn 12 và 4 phần tử nhỏ hơn 15, các hậu tố bắt đầu bằng a đứng từ hàng 5. Vậy "an$"
   chiếm hàng [6, 9): có ba từ như thế.

Mỗi chữ của mẫu chỉ tốn hai phép đếm "có bao nhiêu phần tử nhỏ hơn x" ngay trên danh sách nén, dù kho có bao nhiêu từ:

```python
# fm_index.py
    while i > 0:
        i -= 1
        c = piece[i]
        first = ef_rank(low, high, directory, width[c], zeros[c], shift[c], first)
        last = ef_rank(low, high, directory, width[c], zeros[c], shift[c], last)
```

Không thấy phép cộng 12 và 5 vì `EliasFanoLists` đánh số chung cho phần tử của mọi danh sách, theo đúng thứ tự các ký hiệu. Phần
tử đầu của A(n) mang số 12, nên `ef_rank` trả lời luôn bằng số hàng.

### Có cả phần đầu lẫn phần đuôi

Với `b*n`, tìm "$b" trước, được hàng [1, 3): dấu $ đứng trước "ba" và trước "ban". Dấu $ đứng **sau** một từ chính là dấu $ đứng
trước từ kế tiếp, nên chỉ cần dịch khoảng thêm một. Hàng [2, 4) là các dấu $ đứng sau những từ bắt đầu bằng b. Tìm lùi tiếp "n" từ
đó được hàng [13, 14): đúng một từ.

```python
# fm_index.py
        if tail:
            found.append(self._rows(tail, first + 1, last + 1))
```

Từ nào thì `_owners` đi ngược lại để biết. Hàng 13 là hàng thứ 1 của nhóm bắt đầu bằng n, nên bỏ chữ đầu đi thì còn hậu tố ở hàng
A(n)[1] = 3, một dấu $. Dấu $ ở hàng 3 đứng sau từ thứ 2, tức "ban".

Mẫu có nhiều mảnh như `b*a*n` cho nhiều nhóm từ. Đếm một nhóm chưa phải liệt kê từ nào, nên `candidates` đếm hết rồi chỉ liệt kê
nhóm nhỏ nhất, sau đó `matches` so lại từng từ. Cũng nhờ đếm trước mà mẫu quá rộng như `*a*` bị từ chối ngay.

### Một chỉ mục cho cả hai cách gõ

Chỉ mục được lập trên dạng bỏ dấu của các từ. Mẫu có dấu thì tìm bằng dạng bỏ dấu của nó rồi lọc lại theo dấu. Không sót từ nào vì
bỏ dấu thay từng chữ một: từ khớp mẫu thì dạng bỏ dấu của nó khớp dạng bỏ dấu của mẫu (Mệnh đề 8.4).

### Sắp hậu tố

So hai hậu tố bằng cách đọc từng chữ thì quá chậm. `_sort_suffixes` nhân đôi số ký hiệu được so sau mỗi vòng: đã biết hạng khi so
`step` ký hiệu thì hạng khi so gấp đôi là thứ tự của cặp (hạng của hậu tố i, hạng của hậu tố i + `step`).

```python
# fm_index.py
        key = rank[tied] * rank.size + rank[tied + step]
```

Hậu tố nào đã đứng riêng một hạng thì không phải xếp nữa. Mỗi dấu $ có sẵn hạng cuối cùng, nên không cặp hậu tố nào phải so quá
một dấu $: số vòng phụ thuộc độ dài của từ dài nhất, không phụ thuộc số từ.

---

## 14. `lean/`: chứng minh mà máy kiểm được

Chứng minh trên giấy có thể thiếu một trường hợp mà không ai nhận ra. Lean 4 là ngôn ngữ dùng để viết cả hàm lẫn chứng minh về
hàm ấy, và trình biên dịch kiểm từng bước suy luận: thiếu một trường hợp là báo lỗi.

| Tệp trong `lean/ViSearch` | Mô tả lại | Điều được chứng minh |
|---|---|---|
| `SetOps.lean` | ba phép trộn của `setops.py` | kết quả đúng; không quá \|A\| + \|B\| vòng lặp |
| `Gallop.lean` | `gallop_geq`, `intersect_gallop` | kết quả đúng; cả lượt giao không quá n(2⌈log₂(1 + m/n)⌉ + 4) phép so sánh |
| `BitSet.lean` | `bitset.py` | giao, hợp, hiệu trên từ máy cho cùng kết quả với ba phép trộn, sau đúng ⌈N/64⌉ phép tính |
| `Phrase.lean` | `_phrase_in` trong `resolver.py` | giao các danh sách địa chỉ đã dời chỗ ra đúng những chỗ cụm từ khớp |
| `Query.lean` | `optimizer.py` | kế hoạch cùng dấu của nó giữ đúng nghĩa của truy vấn |
| `Compression.lean` | `elias_fano.py`, `vbyte.py` | số bit theo Định lý 4.1; giải nén ra đúng dãy cũ; tìm đúng trên dữ liệu nén |
| `Wand.lean` | `_wand` trong `ranking.py` | cùng danh sách kết quả với vét cạn |
| `BKTree.lean` | cây BK trong `fuzzy.py` | không sót, không thừa từ nào trong bán kính r |
| `EditDistance.lean` | `_distance` trong `fuzzy.py` | vòng lặp tính đúng khoảng cách, và khoảng cách ấy là một mêtric |
| `FMIndex.lean` | `fm_index.py` | tìm theo mẫu ra đúng những từ khớp mẫu |

### Đọc một định lý

```lean
-- Wand.lean
theorem search_eq_exhaustive {k n : Nat} {live : Nat → Bool} {window : Nat → Nat}
    {terms : List Term} (ht : ∀ t ∈ terms, t.Valid window) {windows : List Nat}
    (hnodup : windows.Nodup)
    (hcover : ∀ t ∈ terms, ∀ p ∈ t.postings, window p.1 ∈ windows ∧ p.1 < n) :
    search k live window terms windows = exhaustive k live (terms.map (·.postings)) n := by
```

Trong các dấu ngoặc tròn là giả thiết. `ht`: danh sách của mỗi từ xếp tăng, và cận của một cửa sổ không nhỏ hơn phần điểm nào
trong cửa sổ ấy. `hnodup` và `hcover`: mỗi cửa sổ có dữ liệu được xét đúng một lần. Dòng cuối là kết luận: WAND và vét cạn trả về
cùng một danh sách, giống cả tài liệu, điểm lẫn thứ tự.

Định lý không nói gì về thứ tự của `windows`. Vì vậy chương trình được phép xét những cửa sổ hứa hẹn trước mà không cần thêm chứng
minh nào.

### Chứng minh một vòng lặp

Vòng lặp được viết thành một hàm gọi lại chính nó, còn bất biến thành một đẳng thức. Đây là bất biến của vòng lặp trong khi tính
khoảng cách giữa hai từ:

```lean
-- EditDistance.lean
theorem sweep_eq (x : α) (p q b : List α) :
    sweep m gap x b (lev m gap p q) (lev m gap (x :: p) q) (table m gap p q b) =
      table m gap (x :: p) q b := by
  induction b generalizing q with
  | nil => rfl
  | cons y b ih => simp only [table, sweep, ← lev_cons, ih]
```

`table m gap p q b` là hàng quy hoạch động ứng với phần đã đọc `p` của từ thứ nhất. Đẳng thức nói: đưa cho vòng lặp hàng của `p` và
một chữ `x`, nó trả lại hàng của `p` thêm chữ `x`. Chứng minh bằng quy nạp theo phần chưa đọc `b` của từ thứ hai. Hết chữ thì hai
vế cùng rỗng; còn chữ `y` thì ô vừa ghi đúng bằng công thức của khoảng cách, phần sau theo giả thiết quy nạp `ih`.

### Từ mô hình tới chương trình

Lean không đọc tệp `.py`, nên chứng minh đúng về mô hình chưa nói gì về chương trình. `lean/compare.py` nối hai bên: nó sinh hơn
hai mươi hai nghìn ca ngẫu nhiên, đưa cùng dữ liệu cho mô hình và cho mã Python rồi so từng câu trả lời. Với giao nhảy, nó so cả số
phép so sánh. Với Elias–Fano, nó so từng bit. Với WAND, trọng số được thay bằng số nguyên để hai bên cộng ra đúng cùng một điểm.

`lean/check.py` hỏi Lean xem từng định lý dựa vào tiên đề nào. Chỉ ba tiên đề chuẩn được chấp nhận: `propext` (hai mệnh đề tương
đương thì bằng nhau), `Quot.sound` (hai phần tử tương đương cho cùng một lớp) và `Classical.choice` (biết có phần tử thì lấy ra
được một phần tử). Chỗ nào bỏ dở bằng `sorry` sẽ hiện ra thành tiên đề `sorryAx` và bị từ chối.

---

## Câu hỏi hay gặp khi bảo vệ

**Vì sao không dùng luôn bộ tách từ tiếng Việt?** Tách từ ghép cần mô hình thống kê, có lúc sai, và khi sai thì người dùng không
hiểu vì sao tìm không ra. Lấy âm tiết làm đơn vị thì không có sai số nào; từ ghép được tìm bằng cụm từ nhờ chỉ mục vị trí. Giá
phải trả là chỉ mục phải lưu vị trí, chiếm khoảng ba phần tư dung lượng.

**Elias–Fano hơn VByte ở đâu, thua ở đâu?** VByte không thể dùng ít hơn 8 bit mỗi phần tử, còn Elias–Fano tốn khoảng
2 + log₂(u/n) bit, nên danh sách càng dày thì càng hơn. Trên kho thật nó gọn hơn ở mọi nhóm độ dài (E3). Nó thua khi các số mọc
thành từng cụm sít nhau trong một khoảng rất rộng: kích thước của nó chỉ phụ thuộc n và u nên không tận dụng được các cụm, còn
VByte thì được.

**Cận 2n + n⌈log₂(u/n)⌉ có chặt không?** Mọi cách mã hóa đều cần ít nhất log₂ C(u, n) ≥ n log₂(u/n) bit cho một tập nào đó, nên
Elias–Fano hơn mức tối thiểu không quá 3 bit mỗi phần tử (Mệnh đề 4.4). Trên kho thật khoảng cách nhỏ hơn một bit.

**Bộ tối ưu có luôn tìm ra kế hoạch tốt nhất không?** Không, và không thể kỳ vọng như vậy: chỉ riêng việc biết một truy vấn có
luôn rỗng hay không đã là co-NP-khó (Mệnh đề 3.4). Chương trình dùng luật biến đổi và một quy tắc tham lam có bảo đảm: tốt nhất
trong trường hợp xấu nhất (Mệnh đề 3.3) và không bao giờ đọc quá 2 − 2/m lần thứ tự tốt nhất (Mệnh đề 3.5). Đo trên 623 truy vấn
thật (E14) thì trung bình chỉ hơn 0,2%.

**WAND có thể chấm lại toàn bộ không?** Có. Nếu mọi tài liệu đồng điểm thì không cận nào nhỏ hơn ngưỡng và mọi tài liệu khớp đều
bị chấm. Trường hợp xấu nhất bằng vét cạn; trường hợp thường gặp nhanh hơn nhiều là nhận định thực nghiệm (E7), không phải định
lý. Mệnh đề 5.3 nói chính xác những tài liệu nào không thể tránh.

**Lean đã chứng minh những gì, chưa chứng minh những gì?** Đã: tính đúng của các thuật toán trong cả sáu bài toán T1–T6 và của phép
tìm theo mẫu, như bảng ở phần 14; chi phí của giao trộn, giao nhảy và xâu bit. Chưa: chi phí của WAND và của cây BK; các phép AND, OR
nhiều vế; sai số khi cộng số thực, mà mã bù bằng cách nới cận thêm một phần tỷ; cách xếp bit vào từ máy và thư mục rank của
Elias–Fano; cách sắp hậu tố nhanh. Những phần ấy có chứng minh trên giấy và kiểm thử so với vét cạn. Bản Lean chứng minh thuật toán,
không chứng minh mã Python; cầu nối giữa hai bên là hơn hai mươi hai nghìn ca so kết quả.

**Vì sao chỉ mục FM đặt trên từ điển mà không đặt trên cả kho văn bản?** Đặt trên cả văn bản thì tìm được chuỗi con bất kỳ, nhưng
phải lưu mọi chữ của kho, trong khi chỉ mục ngược chỉ lưu mỗi từ một lần rồi trỏ tới chỗ nó xuất hiện. Người dùng nhớ mang máng
một từ, không nhớ một đoạn chữ cắt ngang từ. Mẫu trên từ điển cộng với cụm từ, như `"đại h* quốc gia"`, trả lời được câu hỏi ấy.

**Vì sao chọn Python mà vẫn nhanh?** Phần nặng là vài chục hàm vòng lặp trên mảng số, được Numba dịch ra mã máy. Phần còn lại
của mỗi truy vấn chỉ là vài trăm lệnh Python. E7 có số đo của cùng mã nguồn khi tắt biên dịch.
