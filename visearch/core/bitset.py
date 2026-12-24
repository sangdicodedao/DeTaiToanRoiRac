"""Biểu diễn tập con của {0, ..., n-1} bằng xâu bit độ dài n (T2, giáo trình 1.5.6)."""

from __future__ import annotations

import numpy as np
from numba import njit

from .bits import U, ctz64, popcount64


@njit(cache=True)
def _set_all(words, values):
    for i in range(values.size):
        v = np.int64(values[i])
        words[v >> 6] |= U(1) << U(v & 63)


@njit(cache=True)
def _count(words):
    total = 0
    for i in range(words.size):
        total += popcount64(words[i])
    return total


@njit(cache=True)
def _to_sorted(words, size):
    out = np.empty(size, dtype=np.int32)
    k = 0
    for i in range(words.size):
        word = words[i]
        while word != U(0):
            out[k] = (i << 6) + ctz64(word)
            k += 1
            word &= word - U(1)
    return out


@njit(cache=True)
def _combine(a, b, op):
    out = np.empty(a.size, dtype=np.uint64)
    if op == 0:
        for i in range(a.size):
            out[i] = a[i] & b[i]
    elif op == 1:
        for i in range(a.size):
            out[i] = a[i] | b[i]
    else:
        for i in range(a.size):
            out[i] = a[i] & ~b[i]
    return out


@njit(cache=True)
def keep_members(values, words):
    """Lọc các phần tử của danh sách tăng ngặt ``values`` có mặt trong xâu bit ``words``."""
    out = np.empty(values.size, dtype=np.int32)
    k = 0
    for i in range(values.size):
        v = np.int64(values[i])
        if (words[v >> 6] >> U(v & 63)) & U(1):
            out[k] = values[i]
            k += 1
    return out[:k].copy()


class BitSet:
    """Tập con của {0, ..., n-1}; các phép toán tốn O(n/64) phép tính từ máy."""

    __slots__ = ("n", "words")

    def __init__(self, n: int, words: np.ndarray | None = None) -> None:
        self.n = n
        self.words = np.zeros((n + 63) >> 6, dtype=np.uint64) if words is None else words

    @classmethod
    def from_sorted(cls, values: np.ndarray, n: int) -> BitSet:
        result = cls(n)
        _set_all(result.words, values)
        return result

    def to_sorted(self) -> np.ndarray:
        return _to_sorted(self.words, _count(self.words))

    def __len__(self) -> int:
        return int(_count(self.words))

    def __contains__(self, value: int) -> bool:
        if not 0 <= value < self.n:
            return False
        return bool((int(self.words[value >> 6]) >> (value & 63)) & 1)

    def add_all(self, values: np.ndarray) -> None:
        _set_all(self.words, values)

    def discard(self, value: int) -> None:
        self.words[value >> 6] &= ~(np.uint64(1) << np.uint64(value & 63))

    def resized(self, n: int) -> BitSet:
        """Bản sao trên tập nền lớn hơn hoặc bằng (dùng khi thêm tài liệu)."""
        result = BitSet(n)
        result.words[: self.words.size] = self.words
        return result

    def _binary(self, other: BitSet, op: int) -> BitSet:
        if self.n != other.n:
            raise ValueError("hai xâu bit phải có cùng tập nền")
        return BitSet(self.n, _combine(self.words, other.words, op))

    def __and__(self, other: BitSet) -> BitSet:
        return self._binary(other, 0)

    def __or__(self, other: BitSet) -> BitSet:
        return self._binary(other, 1)

    def __sub__(self, other: BitSet) -> BitSet:
        return self._binary(other, 2)

    def size_in_bits(self) -> int:
        return int(self.words.size) * 64


def union_many(lists: list[np.ndarray], n: int) -> np.ndarray:
    """Hợp của nhiều danh sách: đánh dấu lên một xâu bit, O(tổng độ dài + n/64)."""
    marks = BitSet(n)
    for values in lists:
        marks.add_all(values)
    return marks.to_sorted()
