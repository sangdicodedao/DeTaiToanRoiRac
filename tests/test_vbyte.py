"""T4: mã khoảng cách VByte."""

from __future__ import annotations

from bisect import bisect_left

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from visearch.core.vbyte import SKIP_BLOCK, VByteList, decode_numbers, encode_numbers

numbers = st.lists(st.integers(0, 2**45), max_size=60)
gaps = st.lists(st.one_of(st.integers(0, 3), st.integers(0, 40_000)), max_size=4 * SKIP_BLOCK)


@given(numbers)
def test_numbers_round_trip_with_seven_bits_per_byte(values: list[int]) -> None:
    data = encode_numbers(np.array(values, dtype=np.int64))
    assert data.size == sum(max(1, -(-v.bit_length() // 7)) for v in values)
    assert decode_numbers(data, len(values)).tolist() == values


@given(gaps, st.lists(st.integers(-3, 200_000), max_size=20))
def test_list_round_trip_and_next_geq(steps: list[int], targets: list[int]) -> None:
    values = (np.cumsum(np.array(steps, dtype=np.int64) + 1) - 1).tolist()
    encoded = VByteList(np.array(values, dtype=np.int64))
    assert encoded.to_array().tolist() == values
    assert len(encoded) == len(values)
    assert encoded.size_in_bits() == 8 * sum(max(1, -(-g.bit_length() // 7)) for g in steps)
    assert encoded.directory_bits() == 64 * -(-len(values) // SKIP_BLOCK)
    for x in [*targets, *values[-2:]]:
        i = bisect_left(values, x)
        assert encoded.next_geq(x) == (values[i] if i < len(values) else None)


def test_long_lists_jump_to_the_right_block() -> None:
    values = np.cumsum(np.random.default_rng(3).integers(1, 400, size=10 * SKIP_BLOCK + 7))
    encoded = VByteList(values)
    for i in range(0, values.size, 37):
        assert encoded.next_geq(int(values[i])) == values[i]
        assert encoded.next_geq(int(values[i]) + 1) == (values[i + 1] if i + 1 < values.size else None)


@pytest.mark.parametrize("values", [[3, 3], [5, 2], [-1, 4]])
def test_invalid_sequences_are_rejected(values: list[int]) -> None:
    with pytest.raises(ValueError, match="tăng ngặt"):
        VByteList(np.array(values))
