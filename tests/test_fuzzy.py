"""T6, F4: khoảng cách Levenshtein là metric; cây BK không bỏ sót."""

from __future__ import annotations

from typing import Any

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from visearch.core import fuzzy
from visearch.core.fuzzy import UNIT, BKTree, distance
from visearch.core.textproc import symbol_codes

from .invariants import source, watch
from .oracle import edit_distance

ALPHABET = "aáàâấbcđo"
strings = st.text(ALPHABET, max_size=7)
vocabularies = st.lists(st.text(ALPHABET, min_size=1, max_size=6), max_size=40, unique=True)
radii = st.sampled_from([0, 0.5, 1, 1.5, 2])


@given(strings, strings)
def test_distance_agrees_with_the_recursive_definition(a: str, b: str) -> None:
    assert distance(a, b) == edit_distance(a, b)


@given(strings, strings, strings)
def test_metric_axioms(a: str, b: str, c: str) -> None:
    """Định lý 6.1."""
    assert distance(a, b) >= 0
    assert (distance(a, b) == 0) == (a == b)
    assert distance(a, b) == distance(b, a)
    assert distance(a, c) <= distance(a, b) + distance(b, c)


@pytest.mark.parametrize(
    ("a", "b", "expected"),
    [("trường", "trường", 0), ("trường", "trưởng", 0.5), ("trường", "trương", 0.5), ("hoc", "hocj", 1),
     ("nguyễn", "nguyên", 0.5), ("toan", "toán", 0.5), ("sông", "song", 1), ("đa", "da", 1),
     ("quy", "quyết", 2), ("", "abc", 3)],
)  # fmt: skip
def test_tone_errors_cost_half(a: str, b: str, expected: float) -> None:
    assert distance(a, b) == expected


@given(strings, strings)
def test_dynamic_programming_invariant(a: str, b: str) -> None:
    """Đầu vòng i, row[j] là khoảng cách giữa i chữ đầu của a và j chữ đầu của b."""
    x, y = (np.array(symbol_codes(s), dtype=np.int32) for s in (a, b))

    def invariant(v: dict[str, Any]) -> None:
        for j in range(len(b) + 1):
            assert v["row"][j] == UNIT * edit_distance(a[: v["i"]], b[:j])

    with watch(fuzzy._distance, "x = a[a0 + i]", invariant) as loop:
        source(fuzzy._distance)(x, 0, x.size, y, 0, y.size, np.empty(y.size + 1, dtype=np.int64))
    assert loop.count == len(a)


@given(vocabularies, strings.filter(bool), radii)
def test_tree_search_equals_brute_force(vocabulary: list[str], word: str, radius: float) -> None:
    """Định lý 6.2."""
    tree = BKTree(vocabulary)
    found, visited = tree.search(word, radius)
    expected = {w: edit_distance(word, w) for w in vocabulary if edit_distance(word, w) <= radius}
    assert dict(found) == expected
    assert len(found) == len(expected)
    # Một nút được xét khi mọi tổ tiên đều cho phép đi xuống nhánh dẫn tới nó.
    reached: list[bool] = []
    for parent, label in parents_and_edges(tree):
        gap = abs(edit_distance(word, tree.words[parent]) - label / UNIT) if parent >= 0 else 0
        reached.append(parent < 0 or (reached[parent] and gap <= radius))
    assert visited == sum(reached)


def parents_and_edges(tree: BKTree) -> list[tuple[int, int]]:
    child, sibling, edge = tree._tree.child, tree._tree.sibling, tree._tree.edge
    found = [(-1, 0)] * len(tree)
    for node in range(len(tree)):
        below = child[node]
        while below >= 0:
            found[below] = (node, int(edge[below]))
            below = sibling[below]
    return found


@given(vocabularies)
def test_every_subtree_lies_at_the_distance_of_its_edge(vocabulary: list[str]) -> None:
    """Bất biến của cây: mọi từ dưới cạnh nhãn k của nút x cách x đúng k."""
    tree = BKTree(vocabulary)
    parents = parents_and_edges(tree)
    for node in range(len(tree)):
        ancestor, label = parents[node]
        while ancestor >= 0:
            assert UNIT * edit_distance(tree.words[node], tree.words[ancestor]) == label
            ancestor, label = parents[ancestor]


@given(vocabularies.filter(bool), strings.filter(bool), radii)
def test_search_invariant(vocabulary: list[str], word: str, radius: float) -> None:
    """Đầu mỗi vòng, từ cần tìm nào chưa có trong kết quả thì nằm dưới một nút của ngăn xếp."""
    tree = BKTree(vocabulary)
    parents = [parent for parent, _ in parents_and_edges(tree)]
    wanted = {i for i, w in enumerate(tree.words) if edit_distance(word, w) <= radius}
    code = np.array(symbol_codes(word), dtype=np.int32)

    def covered(node: int, stack: set[int]) -> bool:
        while node >= 0:
            if node in stack:
                return True
            node = parents[node]
        return False

    def invariant(v: dict[str, Any]) -> None:
        found = set(v["found"][: v["count"]].tolist())
        stack = set(v["stack"][: v["top"]].tolist())
        assert found <= wanted
        assert all(covered(node, stack) for node in wanted - found)

    arrays = [np.empty(len(tree) + 1, dtype=np.int32) for _ in range(3)]
    row = np.empty(tree._tree.longest + 1, dtype=np.int64)
    with watch(fuzzy._search, "while top > 0", invariant) as loop:
        source(fuzzy._search)(*tree._tree[:5], code, round(radius * UNIT), row, *arrays)
    assert loop.count >= 2


@given(vocabularies, vocabularies, strings.filter(bool), radii)
def test_growing_a_tree_equals_building_it_at_once(
    first: list[str], second: list[str], word: str, radius: float
) -> None:
    grown = BKTree(first)
    before = grown._tree
    grown.extend(second)
    whole = BKTree([*first, *second])
    assert sorted(grown.words) == sorted(whole.words)
    assert sorted(grown.search(word, radius)[0]) == sorted(whole.search(word, radius)[0])
    if before.child.size and grown._tree is not before:
        assert before.child.size == len(set(first)), "bản cũ phải còn nguyên cho luồng đang đọc"


@given(vocabularies.filter(bool))
def test_nodes_are_stored_in_the_order_they_are_visited(vocabulary: list[str]) -> None:
    tree = BKTree(vocabulary)
    n = len(tree)
    stack, order = np.empty(n, dtype=np.int32), np.empty(n, dtype=np.int32)
    fuzzy._visit_order(tree._tree.child, tree._tree.sibling, stack, order)
    assert order.tolist() == list(range(n))
    assert tree.words[0] == vocabulary[0], "gốc vẫn là từ được chèn đầu tiên"


def test_empty_tree() -> None:
    tree = BKTree()
    assert len(tree) == 0
    assert tree.search("a", 2) == ([], 0)


def test_pruning_skips_most_of_a_large_vocabulary() -> None:
    rng = np.random.default_rng(6)
    letters = np.array(list("abcdeghiklmnopqrstuvxy"))
    vocabulary = {"".join(rng.choice(letters, size=rng.integers(3, 8))) for _ in range(4000)}
    _, visited = BKTree(sorted(vocabulary)).search("abcde", 1)
    assert visited < 0.5 * len(vocabulary)
