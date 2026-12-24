"""Phép toán trên từ máy, đối chiếu với số nguyên lớn của Python."""

from __future__ import annotations

import numpy as np
from hypothesis import given
from hypothesis import strategies as st

from visearch.core import bits
from visearch.core.bits import U

any_word = st.integers(0, 2**64 - 1)
bit_strings = st.lists(st.booleans(), min_size=1, max_size=300)


def pack(flags: list[bool]) -> np.ndarray:
    """Xâu bit thành mảng từ máy, có một từ đệm ở cuối như mọi mảng của lõi."""
    value = sum(1 << i for i, flag in enumerate(flags) if flag)
    count = len(flags) // 64 + 2
    return np.array([(value >> (64 * i)) & (2**64 - 1) for i in range(count)], dtype=np.uint64)


@given(any_word)
def test_popcount(x: int) -> None:
    assert bits.popcount64(U(x)) == x.bit_count()


@given(any_word.filter(bool))
def test_ctz(x: int) -> None:
    assert bits.ctz64(U(x)) == (x & -x).bit_length() - 1


@given(any_word.filter(bool), st.data())
def test_select(x: int, data: st.DataObject) -> None:
    ones = [i for i in range(64) if x >> i & 1]
    r = data.draw(st.integers(0, len(ones) - 1))
    assert bits.select64(U(x), r) == ones[r]


@given(st.lists(st.integers(0, 63).flatmap(lambda w: st.tuples(st.just(w), st.integers(0, 2**w - 1)))))
def test_fields_written_side_by_side_are_read_back(fields: list[tuple[int, int]]) -> None:
    words = np.zeros(sum(w for w, _ in fields) // 64 + 2, dtype=np.uint64)
    position = 0
    for width, value in fields:
        bits.write_bits(words, position, width, value)
        position += width
    position = 0
    for width, value in fields:
        assert bits.read_bits(words, position, width) == value
        position += width


@given(bit_strings, st.data())
def test_scanning_for_ones_and_zeros(flags: list[bool], data: st.DataObject) -> None:
    words = pack(flags)
    start = data.draw(st.integers(0, len(flags) - 1))
    ones = [i for i in range(start, len(flags)) if flags[i]]
    zeros = [i for i in range(start, len(flags)) if not flags[i]]
    if ones:
        assert bits.next_one(words, start) == ones[0]
        k = data.draw(st.integers(1, len(ones)))
        assert bits.skip_ones(words, start, k) == ones[k - 1]
    if zeros:
        k = data.draw(st.integers(1, len(zeros)))
        assert bits.skip_zeros(words, start, k) == zeros[k - 1] + 1
