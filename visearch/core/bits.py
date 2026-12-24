"""Phép toán trên từ máy 64 bit, nền cho bitset và Elias-Fano.

Các hàm có ``@njit`` được Numba biên dịch ra mã máy. Đặt biến môi trường
``NUMBA_DISABLE_JIT=1`` thì chính mã nguồn này chạy như Python thường (dùng khi đo độ phủ).
Trong Numba, trộn int64 với uint64 cho ra float64, nên mọi số hạng đều ép kiểu tường minh.
"""

from __future__ import annotations

import numpy as np
from numba import njit

U = np.uint64
ALL_ONES = np.uint64(0xFFFFFFFFFFFFFFFF)

# Dành cho hạt nhân chỉ đọc/ghi mảng có sẵn, không tạo mảng mới: tắt bộ đếm tham chiếu của Numba.
# Bộ đếm dùng lệnh khóa nguyên tử; trong vòng lặp nóng nó từng chiếm hơn 80% thời gian.
kernel = njit(cache=True, nogil=True, _nrt=False)  # type: ignore[call-overload]


@kernel
def popcount64(x):
    """Số bit 1 của x: cộng dồn theo cặp, bộ bốn, byte, rồi gom bằng một phép nhân."""
    x = x - ((x >> U(1)) & U(0x5555555555555555))
    x = (x & U(0x3333333333333333)) + ((x >> U(2)) & U(0x3333333333333333))
    x = (x + (x >> U(4))) & U(0x0F0F0F0F0F0F0F0F)
    return np.int64((x * U(0x0101010101010101)) >> U(56))


@kernel
def ctz64(x):
    """Vị trí bit 1 thấp nhất của x (yêu cầu x khác 0)."""
    return popcount64(~x & (x - U(1)))


@kernel
def select64(x, r):
    """Vị trí của bit 1 thứ r (đếm từ 0) trong x: tìm nhị phân theo popcount."""
    position = 0
    width = 32
    while width > 0:
        low = x & ((U(1) << U(width)) - U(1))
        ones = popcount64(low)
        if r >= ones:
            r -= ones
            x = x >> U(width)
            position += width
        width >>= 1
    return position


@kernel
def read_bits(words, pos, width):
    """Đọc số ``width`` bit (0 đến 63) bắt đầu ở bit ``pos``.

    Luôn đọc hai từ máy nên ``words`` phải có ít nhất một từ sau từ chứa ``pos``. Cố ý không rẽ
    nhánh: có nhánh thì Numba giữ lại lệnh khóa đếm tham chiếu và hàm chậm đi nhiều lần.
    """
    index = pos >> 6
    shift = U(pos & 63)
    high = (words[index + 1] << U(1)) << (U(63) - shift)
    return np.int64(((words[index] >> shift) | high) & ((U(1) << U(width)) - U(1)))


@kernel
def write_bits(words, pos, width, value):
    """Ghi số ``value`` < 2^width vào vùng nhớ đang bằng 0; cũng luôn chạm tới hai từ máy."""
    index = pos >> 6
    shift = U(pos & 63)
    words[index] |= U(value) << shift
    words[index + 1] |= (U(value) >> U(1)) >> (U(63) - shift)


@kernel
def next_one(words, pos):
    """Vị trí bit 1 đầu tiên không nhỏ hơn ``pos`` (người gọi bảo đảm có tồn tại)."""
    index = pos >> 6
    word = words[index] & (ALL_ONES << U(pos & 63))
    while word == U(0):
        index += 1
        word = words[index]
    return (index << 6) + ctz64(word)


@kernel
def skip_ones(words, pos, k):
    """Vị trí của bit 1 thứ k (k >= 1) tính từ ``pos`` trở đi, kể cả ``pos``."""
    index = pos >> 6
    word = words[index] & (ALL_ONES << U(pos & 63))
    ones = popcount64(word)
    while ones < k:
        k -= ones
        index += 1
        word = words[index]
        ones = popcount64(word)
    return (index << 6) + select64(word, k - 1)


@kernel
def skip_zeros(words, pos, k):
    """Vị trí ngay sau bit 0 thứ k (k >= 1) tính từ ``pos`` trở đi, kể cả ``pos``."""
    index = pos >> 6
    word = ~words[index] & (ALL_ONES << U(pos & 63))
    zeros = popcount64(word)
    while zeros < k:
        k -= zeros
        index += 1
        word = ~words[index]
        zeros = popcount64(word)
    return (index << 6) + select64(word, k - 1) + 1
