"""Nén danh sách tài liệu bằng mã khoảng cách VByte (T4).

Dãy tăng ngặt x_0 < x_1 < ... được thay bằng các khoảng cách g_i = x_i - x_{i-1} - 1 >= 0
(quy ước x_{-1} = -1). Mỗi g_i ghi theo cơ số 128, chữ số thấp trước; bit cao nhất của
byte bằng 1 nghĩa là còn byte tiếp theo.
"""

from __future__ import annotations

import numpy as np
from numba import njit

SKIP_BLOCK = 128  # cứ 128 phần tử có một mốc nhảy


@njit(cache=True)
def vbyte_length(values):
    """Số byte cần để mã hóa dãy số không âm."""
    total = 0
    for i in range(values.size):
        v = np.int64(values[i])
        total += 1
        while v >= 128:
            v >>= 7
            total += 1
    return total


@njit(cache=True)
def _write(out, position, v):
    while v >= 128:
        out[position] = (v & 127) | 128
        position += 1
        v >>= 7
    out[position] = v
    return position + 1


@njit(cache=True)
def _read(data, position):
    value = np.int64(0)
    shift = 0
    while data[position] >= 128:
        value |= np.int64(data[position] & 127) << shift
        shift += 7
        position += 1
    return value | (np.int64(data[position]) << shift), position + 1


@njit(cache=True)
def _encode(values, out):
    position = 0
    for i in range(values.size):
        position = _write(out, position, np.int64(values[i]))


@njit(cache=True)
def _decode(data, n):
    out = np.empty(n, dtype=np.int64)
    position = 0
    for i in range(n):
        out[i], position = _read(data, position)
    return out


def encode_numbers(values: np.ndarray) -> np.ndarray:
    """Mã hóa một dãy số không âm bất kỳ (không cần tăng)."""
    out = np.empty(int(vbyte_length(values)), dtype=np.uint8)
    _encode(values, out)
    return out


def decode_numbers(data: np.ndarray, n: int) -> np.ndarray:
    return _decode(data, n)


@njit(cache=True)
def _build_skips(gaps, skip_value, skip_offset):
    position = 0
    last = np.int64(-1)
    for i in range(gaps.size):
        if i % SKIP_BLOCK == 0:
            skip_value[i // SKIP_BLOCK] = last
            skip_offset[i // SKIP_BLOCK] = position
        g = np.int64(gaps[i])
        last += g + 1
        position += 1
        while g >= 128:
            g >>= 7
            position += 1


@njit(cache=True)
def _next_geq(data, skip_value, skip_offset, n, x):
    # Khối cuối cùng có phần tử đứng ngay trước nó nhỏ hơn x: đáp án không nằm trước khối này.
    low = 0
    high = skip_value.size
    while high - low > 1:
        mid = (low + high) >> 1
        if skip_value[mid] < x:
            low = mid
        else:
            high = mid
    value = np.int64(skip_value[low])
    position = np.int64(skip_offset[low])
    for _ in range(low * SKIP_BLOCK, n):
        gap, position = _read(data, position)
        value += gap + 1
        if value >= x:
            return value
    return -1


class VByteList:
    """Danh sách tăng ngặt nén bằng khoảng cách VByte, có mốc nhảy để tìm nhanh."""

    def __init__(self, values: np.ndarray) -> None:
        values = np.asarray(values, dtype=np.int64)
        gaps = np.diff(values, prepend=-1) - 1
        if np.any(gaps < 0):
            raise ValueError("dãy phải tăng ngặt và không âm")
        self.n = int(values.size)
        self.data = encode_numbers(gaps)
        blocks = (self.n + SKIP_BLOCK - 1) // SKIP_BLOCK
        self._skip_value = np.empty(blocks, dtype=np.int32)
        self._skip_offset = np.empty(blocks, dtype=np.int32)
        _build_skips(gaps, self._skip_value, self._skip_offset)

    def __len__(self) -> int:
        return self.n

    def to_array(self) -> np.ndarray:
        return np.cumsum(decode_numbers(self.data, self.n) + 1) - 1

    def next_geq(self, x: int) -> int | None:
        """Phần tử nhỏ nhất không nhỏ hơn x, hoặc None; chỉ giải nén một khối."""
        if self.n == 0:
            return None
        value = int(_next_geq(self.data, self._skip_value, self._skip_offset, self.n, x))
        return None if value < 0 else value

    def size_in_bits(self) -> int:
        return int(self.data.size) * 8

    def directory_bits(self) -> int:
        return int(self._skip_value.size) * 64
