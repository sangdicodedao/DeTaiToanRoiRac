"""Nén dãy tăng ngặt bằng Elias-Fano (T4; Elias 1974, Vigna 2013).

Dãy x_0 < x_1 < ... < x_{n-1} trong [0, u) được cắt mỗi số thành hai phần tại bit l:

* phần thấp: l bit cuối của từng số, xếp liền nhau (n*l bit);
* phần cao: h_i = x_i >> l, ghi đơn phân: bit thứ h_i + i bằng 1, các bit khác bằng 0.

Với l = floor(log2(u/n)), tổng số bit là n*l + n + ((u-1) >> l), không vượt quá
2n + n*ceil(log2(u/n)) (Định lý 4.1).

Các hàm hạt nhân nhận mảng từ máy dùng chung và vị trí bit, nên nhiều danh sách của chỉ mục
nằm nối tiếp trong một mảng mà không tốn bit đệm.
"""

from __future__ import annotations

import numpy as np
from numba import njit

from .bits import (
    ALL_ONES,
    U,
    ctz64,
    kernel,
    next_one,
    popcount64,
    read_bits,
    skip_ones,
    skip_zeros,
    write_bits,
)

DIRECTORY_BLOCK = 512  # số bit phần cao giữa hai mốc của thư mục rank


@kernel
def ef_low_width(n, u):
    """l = floor(log2(u/n)) tính bằng số nguyên; quy ước 0 khi n = 0 hoặc u <= n."""
    width = 0
    if n > 0:
        while (n << (width + 1)) <= u:
            width += 1
    return width


@kernel
def ef_bits(n, u):
    """Số bit đúng của biểu diễn (không kể thư mục phụ)."""
    if n == 0:
        return 0
    width = ef_low_width(n, u)
    return n * width + n + ((u - 1) >> width)


@kernel
def ef_put(words, low, high, width, i, value):
    """Ghi phần tử thứ i; ``low`` và ``high`` là vị trí bit đầu của phần thấp và phần cao."""
    write_bits(words, low + i * width, width, value & ((1 << width) - 1))
    p = high + (value >> width) + i
    words[p >> 6] |= U(1) << U(p & 63)


@kernel
def ef_value(words, low, high, width, i, p):
    """Giá trị phần tử thứ i khi biết bit 1 của nó nằm ở vị trí ``p``."""
    return ((p - high - i) << width) | read_bits(words, low + i * width, width)


@kernel
def ef_encode(words, offset, values, u):
    n = values.size
    width = ef_low_width(n, u)
    high = offset + n * width
    for i in range(n):
        ef_put(words, offset, high, width, i, np.int64(values[i]))


@kernel
def ef_decode(words, offset, n, u, out):
    """Giải nén toàn bộ n phần tử vào ``out``: quét lần lượt các bit 1 của phần cao."""
    if n == 0:
        return
    width = ef_low_width(n, u)
    high = offset + n * width
    index = high >> 6
    word = words[index] & (ALL_ONES << U(high & 63))
    for i in range(n):
        while word == U(0):
            index += 1
            word = words[index]
        p = (index << 6) + ctz64(word)
        word &= word - U(1)
        out[i] = ef_value(words, offset, high, width, i, p)


@kernel
def ef_next_geq(words, low, high, width, n, u, i, p, x):
    """Phần tử nhỏ nhất >= x tính từ con trỏ (i, p), đọc thẳng trên dữ liệu nén.

    (i, p) trỏ tới một phần tử đã có; trả về (i', p', giá trị), hoặc (n, p, u) nếu hết.
    Bước 1 bỏ qua nguyên từng số 0 của phần cao bằng popcount để tới nhóm có phần cao
    x >> l; bước 2 duyệt trong nhóm đó.
    """
    if x >= u or i >= n:
        return n, p, u
    if ef_value(words, low, high, width, i, p) >= x:
        return i, p, ef_value(words, low, high, width, i, p)
    # Thử phần tử kế tiếp trước: rất thường gặp khi duyệt danh sách dày.
    i += 1
    if i >= n:
        return n, p, u
    p = next_one(words, p + 1)
    target = x >> width
    current = p - high - i
    if target > current:
        p = skip_zeros(words, p, target - current)
        i = p - high - target
        if i >= n:
            return n, p, u
        p = next_one(words, p)
    while True:
        value = ef_value(words, low, high, width, i, p)
        if value >= x:
            return i, p, value
        i += 1
        if i >= n:
            return n, p, u
        p = next_one(words, p + 1)


@njit(cache=True)
def ef_intersect(words, offset, n, u, base, a):
    """Giao danh sách thường ``a`` với danh sách nén {base + x_i}, không giải nén toàn bộ."""
    out = np.empty(min(a.size, n), dtype=np.int32)
    if n == 0:
        return out
    width = ef_low_width(n, u)
    high = offset + n * width
    i = k = 0
    p = next_one(words, high)
    for j in range(a.size):
        x = np.int64(a[j]) - base
        if x < 0:
            continue
        i, p, value = ef_next_geq(words, offset, high, width, n, u, i, p, x)
        if i >= n:
            break
        if value == x:
            out[k] = a[j]
            k += 1
    return out[:k].copy()


@njit(cache=True)
def _build_directory(words, bits):
    """directory[b] = số bit 1 trong b * DIRECTORY_BLOCK bit đầu của phần cao."""
    size = bits // DIRECTORY_BLOCK + 1
    directory = np.zeros(size, dtype=np.int32)
    ones = 0
    for w in range(words.size):
        if w % (DIRECTORY_BLOCK >> 6) == 0 and w // (DIRECTORY_BLOCK >> 6) < size:
            directory[w // (DIRECTORY_BLOCK >> 6)] = ones
        ones += popcount64(words[w])
    return directory


@kernel
def _seek(directory, k, count_zeros):
    """Khối cuối cùng có số bit cần đếm đứng trước nhỏ hơn k (tìm nhị phân)."""
    low = 0
    high = directory.size
    while high - low > 1:
        mid = (low + high) >> 1
        before = np.int64(directory[mid])
        if count_zeros:
            before = mid * DIRECTORY_BLOCK - before
        if before < k:
            low = mid
        else:
            high = mid
    return low


class EliasFano:
    """Dãy tăng ngặt nén, cho phép đọc phần tử thứ i và tìm phần tử nhỏ nhất >= x.

    Phần cao nằm riêng để bắt đầu ở biên từ máy; nhờ thư mục rank (một số 32 bit mỗi 512 bit) cả hai phép truy
    cập đều tốn O(log n) phép tính trên từ máy, kể cả trường hợp xấu nhất.
    """

    def __init__(self, values: np.ndarray, universe: int | None = None) -> None:
        values = np.asarray(values, dtype=np.int64)
        self.n = int(values.size)
        self.universe = int(universe) if universe is not None else int(values[-1]) + 1 if self.n else 0
        if self.n and (values[0] < 0 or values[-1] >= self.universe or np.any(np.diff(values) <= 0)):
            raise ValueError("dãy phải tăng ngặt và nằm trong [0, u)")
        self.width = int(ef_low_width(self.n, self.universe))
        self.high_bits = int(ef_bits(self.n, self.universe)) - self.n * self.width
        # Một từ đệm ở cuối, kể cả khi phần thấp rộng 0 bit: read_bits luôn đọc hai từ máy.
        self._low = np.zeros(self.n * self.width // 64 + 2, dtype=np.uint64)
        self._high = np.zeros((self.high_bits + 63) // 64 + 1, dtype=np.uint64)
        self._fill(values)
        self._directory = _build_directory(self._high, self.high_bits)

    def _fill(self, values: np.ndarray) -> None:
        for_low = values & ((1 << self.width) - 1)
        _write_low(self._low, for_low, self.width)
        _write_high(self._high, values >> self.width)

    def __len__(self) -> int:
        return self.n

    def __getitem__(self, i: int) -> int:
        if not 0 <= i < self.n:
            raise IndexError(i)
        return int(ef_get(self._low, self._high, self._directory, self.width, 0, 0, i))

    def next_geq(self, x: int) -> int | None:
        """Phần tử nhỏ nhất không nhỏ hơn x, hoặc None."""
        if self.n == 0 or x >= self.universe:
            return None
        value = int(_next_geq(self._low, self._high, self._directory, self.width, self.n, max(x, 0)))
        return None if value < 0 else value

    def to_array(self) -> np.ndarray:
        return _decode_all(self._low, self._high, self.width, self.n)

    def size_in_bits(self) -> int:
        """Số bit theo Định lý 4.1 (chưa kể thư mục)."""
        return self.n * self.width + self.high_bits

    def directory_bits(self) -> int:
        return int(self._directory.size) * 32

    def bound_in_bits(self) -> int:
        """Vế phải của Định lý 4.1: 2n + n * ceil(log2(u/n)), tính bằng số nguyên."""
        if self.n == 0:
            return 0
        exponent = 0
        while (self.n << exponent) < self.universe:
            exponent += 1
        return 2 * self.n + self.n * exponent


@kernel
def _write_low(words, values, width):
    for i in range(values.size):
        write_bits(words, i * width, width, values[i])


@kernel
def _write_high(words, highs):
    for i in range(highs.size):
        p = highs[i] + i
        words[p >> 6] |= U(1) << U(p & 63)


@kernel
def ef_get(low, high, directory, width, zeros, shift, i):
    """Phần tử thứ i. Một dãy đứng riêng có ``zeros`` = ``shift`` = 0; ``EliasFanoLists`` nói về nhiều dãy nối nhau."""
    block = _seek(directory, i + 1, False)
    p = skip_ones(high, block * DIRECTORY_BLOCK, i + 1 - np.int64(directory[block]))
    return ((p - i - zeros) << width) | read_bits(low, shift + i * width, width)


@kernel
def _count_below(high, directory, h):
    """Số phần tử có phần cao nhỏ hơn h: vị trí ngay sau bit 0 thứ h, trừ đi h."""
    if h == 0:
        return 0
    block = _seek(directory, h, True)
    start = block * DIRECTORY_BLOCK
    return skip_zeros(high, start, h - (start - np.int64(directory[block]))) - h


@kernel
def ef_rank(low, high, directory, width, zeros, shift, x):
    """Số thứ tự của phần tử nhỏ nhất >= x, tức là số phần tử nhỏ hơn x.

    Các phần tử có phần cao bằng x >> l đứng liền nhau và tăng theo phần thấp, nên tìm nhị phân trong nhóm ấy. Cả
    nhóm đều nhỏ hơn x thì đáp án là phần tử đứng ngay sau nhóm.
    """
    target = zeros + (x >> width)
    rest = x & ((1 << width) - 1)
    first = _count_below(high, directory, target)
    after = _count_below(high, directory, target + 1)
    while first < after:
        middle = (first + after) >> 1
        if read_bits(low, shift + middle * width, width) < rest:
            first = middle + 1
        else:
            after = middle
    return first


@kernel
def _next_geq(low, high, directory, width, n, x):
    """Phần tử nhỏ nhất >= x, hoặc -1."""
    i = ef_rank(low, high, directory, width, 0, 0, x)
    return ef_get(low, high, directory, width, 0, 0, i) if i < n else -1


@njit(cache=True)
def _decode_all(low, high, width, n):
    out = np.empty(n, dtype=np.int64)
    p = 0
    for i in range(n):
        p = next_one(high, p)
        out[i] = ((p - i) << width) | read_bits(low, i * width, width)
        p += 1
    return out


class EliasFanoLists:
    """Nhiều dãy tăng ngặt trong cùng tập nền [0, u), nén nối tiếp nhau và dùng chung một thư mục rank.

    Phần tử được đánh số chung: dãy c gồm các phần tử start[c], ..., start[c + 1] - 1. Phần cao của mỗi dãy có thêm một
    bit 0 ở cuối, nên trước bit 1 của phần tử thứ i có đúng i bit 1 và zeros[c] + (x_i >> l_c) bit 0; phần thấp của nó
    bắt đầu ở bit shift[c] + i * l_c. Vì vậy ``ef_get`` và ``ef_rank`` dùng được cho cả nhiều dãy, với x < u.
    """

    def __init__(self, start: np.ndarray, universe: int, low: np.ndarray, high: np.ndarray) -> None:
        """Mở các dãy đã nén; mọi thứ ngoài hai mảng bit đều suy ra từ độ dài từng dãy."""
        self.start, self.low, self.high = start, low, high
        self.width, self.zeros, self.shift = _layout(start, universe)
        self.directory = _build_directory(high, _high_bits(start, universe, self.width))

    @classmethod
    def packed(cls, values: np.ndarray, start: np.ndarray, universe: int) -> EliasFanoLists:
        width, zeros, shift = _layout(start, universe)
        low = np.zeros(int(width @ np.diff(start)) // 64 + 2, dtype=np.uint64)
        high = np.zeros(_high_bits(start, universe, width) // 64 + 1, dtype=np.uint64)
        _write_lists(values, start, width, zeros, shift, low, high)
        return cls(start, universe, low, high)

    @property
    def arrays(self) -> tuple[np.ndarray, ...]:
        """Các đối số đầu của những hạt nhân đọc nhiều dãy."""
        return self.low, self.high, self.directory, self.start, self.width, self.zeros, self.shift


def _layout(start: np.ndarray, universe: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(l_c, zeros, shift) của từng dãy."""
    size = np.diff(start)
    width = np.array([ef_low_width(int(n), universe) for n in size], dtype=np.int64)
    zeros, low = ((universe - 1) >> width) + 1, width * size
    return width, np.cumsum(zeros) - zeros, np.cumsum(low) - low - start[:-1] * width


def _high_bits(start: np.ndarray, universe: int, width: np.ndarray) -> int:
    return int(start[-1] + np.sum(((universe - 1) >> width) + 1))


@kernel
def _write_lists(values, start, width, zeros, shift, low, high):
    for c in range(width.size):
        for i in range(start[c], start[c + 1]):
            write_bits(low, shift[c] + i * width[c], width[c], values[i] & ((1 << width[c]) - 1))
            p = (values[i] >> width[c]) + zeros[c] + i
            high[p >> 6] |= U(1) << U(p & 63)
