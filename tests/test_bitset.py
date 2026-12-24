"""T2: xâu bit cho cùng kết quả với tập hợp của Python."""

from __future__ import annotations

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from visearch.core.bitset import BitSet, keep_members, union_many

from .strategies import increasing

UNIVERSE = 301
subsets = increasing(UNIVERSE - 1)


def members(bitset: BitSet) -> set[int]:
    return set(bitset.to_sorted().tolist())


@given(subsets, subsets)
def test_operations_agree_with_python_sets(a: np.ndarray, b: np.ndarray) -> None:
    x, y = BitSet.from_sorted(a, UNIVERSE), BitSet.from_sorted(b, UNIVERSE)
    p, q = set(a.tolist()), set(b.tolist())
    assert members(x & y) == p & q
    assert members(x | y) == p | q
    assert members(x - y) == p - q
    assert len(x) == len(p)
    assert [v in x for v in range(-1, UNIVERSE + 1)] == [v in p for v in range(-1, UNIVERSE + 1)]
    assert keep_members(a, y.words).tolist() == sorted(p & q)


@given(subsets)
def test_round_trip_is_sorted(a: np.ndarray) -> None:
    assert BitSet.from_sorted(a, UNIVERSE).to_sorted().tolist() == a.tolist()


@given(subsets.filter(lambda a: a.size), st.integers(0, 200))
def test_discard_and_resize(a: np.ndarray, extra: int) -> None:
    bitset = BitSet.from_sorted(a, UNIVERSE)
    grown = bitset.resized(UNIVERSE + extra)
    grown.discard(int(a[0]))
    assert members(grown) == set(a[1:].tolist())
    assert members(bitset) == set(a.tolist()), "bản gốc không được đổi"


@given(st.lists(subsets, max_size=5))
def test_union_of_many(lists: list[np.ndarray]) -> None:
    expected = sorted({v for values in lists for v in values.tolist()})
    assert union_many(lists, UNIVERSE).tolist() == expected


def test_size_depends_only_on_the_universe() -> None:
    assert BitSet(0).size_in_bits() == 0
    assert BitSet(64).size_in_bits() == 64
    assert BitSet(65).size_in_bits() == 128


def test_different_universes_are_rejected() -> None:
    with pytest.raises(ValueError, match="cùng tập nền"):
        BitSet(10) & BitSet(20)
