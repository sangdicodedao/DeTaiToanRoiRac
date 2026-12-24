"""F6, N4: độ đo xếp hạng và kappa, so với kết quả tính tay."""

from __future__ import annotations

import math

import pytest
from hypothesis import given
from hypothesis import strategies as st

from visearch.core.metrics import (
    average_precision,
    cohen_kappa,
    dcg_at_k,
    mean_average_precision,
    ndcg_at_k,
    precision_at_k,
)

GRADES = {1: 2, 2: 0, 3: 1, 9: 2}
RANKING = [1, 2, 3, 4]

grade_maps = st.dictionaries(st.integers(0, 20), st.integers(0, 2), max_size=15)
rankings = st.lists(st.integers(0, 20), unique=True, max_size=15)


def test_by_hand() -> None:
    assert precision_at_k(RANKING, GRADES, 3) == pytest.approx(2 / 3)
    assert precision_at_k(RANKING, GRADES, 10) == pytest.approx(2 / 10), "mẫu số luôn là k"
    # Liên quan: 1, 3, 9. Gặp ở hạng 1 và 3, còn 9 không được trả về.
    assert average_precision(RANKING, GRADES) == pytest.approx((1 / 1 + 2 / 3) / 3)
    ideal = 2 + 2 / math.log2(3) + 1 / 2
    assert ndcg_at_k(RANKING, GRADES, 3) == pytest.approx((2 + 1 / 2) / ideal)
    assert dcg_at_k([3, 2], 1) == 3
    assert mean_average_precision([(RANKING, GRADES), ([5], GRADES)]) == pytest.approx((5 / 9) / 2)


def test_averaged_grades_below_one_are_not_relevant() -> None:
    assert precision_at_k([1, 2], {1: 0.5, 2: 1.0}, 2) == 0.5


def test_nothing_relevant() -> None:
    assert average_precision([1, 2], {}) == 0
    assert ndcg_at_k([1, 2], {1: 0}, 5) == 0
    assert mean_average_precision([]) == 0


@given(rankings, grade_maps, st.integers(1, 12))
def test_values_stay_between_zero_and_one(ranking: list[int], grades: dict[int, int], k: int) -> None:
    for value in (
        precision_at_k(ranking, grades, k),
        average_precision(ranking, grades),
        ndcg_at_k(ranking, grades, k),
    ):
        assert 0 <= value <= 1 + 1e-12


@given(grade_maps.filter(lambda g: any(g.values())), st.integers(1, 12))
def test_ideal_order_scores_one(grades: dict[int, int], k: int) -> None:
    ideal = sorted(grades, key=lambda doc: -grades[doc])
    assert ndcg_at_k(ideal, grades, k) == pytest.approx(1)
    assert average_precision(ideal, grades) == pytest.approx(1)


def test_kappa_by_hand() -> None:
    # Bảng 20/5/10/15: đồng ý 35/50, ngẫu nhiên 0,5 nên kappa = 0,4.
    first = [1] * 25 + [0] * 25
    second = [1] * 20 + [0] * 5 + [1] * 10 + [0] * 15
    assert cohen_kappa(first, second) == pytest.approx(0.4)


@given(st.lists(st.tuples(st.integers(0, 2), st.integers(0, 2)), min_size=1, max_size=40))
def test_kappa_properties(pairs: list[tuple[int, int]]) -> None:
    first, second = map(list, zip(*pairs, strict=True))
    assert cohen_kappa(first, first) == 1
    assert cohen_kappa(first, second) == pytest.approx(cohen_kappa(second, first))
    assert -1 <= cohen_kappa(first, second) <= 1


def test_invalid_arguments() -> None:
    for measure in (precision_at_k, ndcg_at_k):
        with pytest.raises(ValueError, match="k phải dương"):
            measure([1], {1: 1}, 0)
    with pytest.raises(ValueError, match="cùng độ dài"):
        cohen_kappa([1], [1, 2])
    with pytest.raises(ValueError, match="chưa có"):
        cohen_kappa([], [])
