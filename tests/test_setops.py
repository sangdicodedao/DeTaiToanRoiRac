"""T1: giao, hợp, hiệu trên danh sách tăng ngặt, gồm cả bất biến vòng lặp và số bước."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from visearch.core import setops

from .invariants import source, watch
from .strategies import increasing

sorted_lists = increasing()


def as_list(values: Any) -> list[int]:
    return [int(v) for v in values]


@given(sorted_lists, sorted_lists)
def test_operations_agree_with_python_sets(a: np.ndarray, b: np.ndarray) -> None:
    x, y = set(as_list(a)), set(as_list(b))
    assert as_list(setops.intersect_merge(a, b)) == sorted(x & y)
    assert as_list(setops.intersect_gallop(a, b)) == sorted(x & y)
    assert as_list(setops.intersect(a, b)[0]) == sorted(x & y)
    assert as_list(setops.union_merge(a, b)) == sorted(x | y)
    assert as_list(setops.difference_merge(a, b)) == sorted(x - y)


def all_less(left: np.ndarray, right: np.ndarray) -> bool:
    return not left.size or not right.size or bool(left.max() < right.min())


def check_sorted_set(out: np.ndarray, expected: set[int]) -> None:
    assert as_list(out) == sorted(expected)


@given(sorted_lists, sorted_lists)
def test_intersection_invariant_and_step_count(a: np.ndarray, b: np.ndarray) -> None:
    def invariant(v: dict[str, Any]) -> None:
        i, j = v["i"], v["j"]
        check_sorted_set(v["out"][: v["k"]], set(as_list(a[:i])) & set(as_list(b[:j])))
        assert all_less(a[:i], b[j:]) and all_less(b[:j], a[i:])

    with watch(setops.intersect_merge, "while i < a.size", invariant) as loop:
        source(setops.intersect_merge)(a, b)
    assert loop.count - 1 <= a.size + b.size


def test_the_invariant_is_checked_before_every_iteration() -> None:
    a, b = np.array([1, 2, 3], dtype=np.int32), np.array([2, 3, 4], dtype=np.int32)
    seen: list[tuple[int, int]] = []
    with watch(setops.intersect_merge, "while i < a.size", lambda v: seen.append((v["i"], v["j"]))):
        source(setops.intersect_merge)(a, b)
    assert seen == [(0, 0), (1, 0), (2, 1), (3, 2)]


@given(sorted_lists, sorted_lists)
def test_union_invariant_and_step_count(a: np.ndarray, b: np.ndarray) -> None:
    def invariant(v: dict[str, Any]) -> None:
        i, j, out = v["i"], v["j"], v["out"][: v["k"]]
        check_sorted_set(out, set(as_list(a[:i])) | set(as_list(b[:j])))
        assert all_less(out, a[i:]) and all_less(out, b[j:])

    with watch(setops.union_merge, "while i < a.size and", invariant) as loop:
        source(setops.union_merge)(a, b)
    assert loop.count - 1 <= a.size + b.size


@given(sorted_lists, sorted_lists)
def test_difference_invariant_and_step_count(a: np.ndarray, b: np.ndarray) -> None:
    def invariant(v: dict[str, Any]) -> None:
        i, j = v["i"], v["j"]
        check_sorted_set(v["out"][: v["k"]], set(as_list(a[:i])) - set(as_list(b)))
        assert all_less(b[:j], a[i:])

    with watch(setops.difference_merge, "while j < b.size", invariant) as loop:
        source(setops.difference_merge)(a, b)
    assert loop.count <= a.size + b.size


def check_gallop(b: np.ndarray, start: int, x: int) -> None:
    """Kết quả, bất biến và cận số bước: với g = j - start, hai pha tốn ceil(log2(g+1)) và ít hơn một."""

    def before_doubling(v: dict[str, Any]) -> None:
        assert (b[start : v["low"]] < x).all()

    def before_halving(v: dict[str, Any]) -> None:
        assert (b[start : v["low"]] < x).all()
        assert v["high"] == b.size or b[v["high"]] >= x

    expected = max(start, int(np.searchsorted(b, x)))
    limit = math.ceil(math.log2(expected - start + 1))
    with watch(setops.gallop_geq, "while high < b.size", before_doubling) as doubling:
        assert source(setops.gallop_geq)(b, start, x) == expected
    with watch(setops.gallop_geq, "while low < high", before_halving) as halving:
        source(setops.gallop_geq)(b, start, x)
    # Mỗi vòng lặp chỉ so sánh một lần; lần kiểm cuối cùng làm vòng lặp dừng.
    assert doubling.count - 1 <= limit
    assert halving.count - 1 <= max(limit - 1, 0)


@given(increasing(max_value=5000, max_size=400), st.integers(0, 5001), st.data())
def test_gallop_invariants(b: np.ndarray, x: int, data: st.DataObject) -> None:
    check_gallop(b, data.draw(st.integers(0, b.size)), x)


def test_gallop_takes_logarithmic_steps_for_every_gap() -> None:
    b = np.arange(1030, dtype=np.int32)
    for gap in (*range(70), 127, 128, 129, 255, 256, 511, 512, 513, 1000, 1023, 1024, 1025):
        for start in (0, 3):
            check_gallop(b, start, start + gap)


@pytest.mark.parametrize(
    ("small", "large", "method"),
    [(10, 10 * setops.GALLOP_RATIO, "nhảy"), (10, 10 * setops.GALLOP_RATIO - 1, "trộn")],
)
def test_algorithm_is_chosen_by_size_ratio(small: int, large: int, method: str) -> None:
    a, b = np.arange(small, dtype=np.int32), np.arange(large, dtype=np.int32)
    for left, right in ((a, b), (b, a)):
        result, used = setops.intersect(left, right)
        assert as_list(result) == as_list(a)
        assert used == method
