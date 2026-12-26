"""T3 (Định lý 3.1): tối ưu không đổi ngữ nghĩa và đưa kế hoạch về dạng mong muốn."""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from itertools import permutations

import pytest
from hypothesis import example, given
from hypothesis import strategies as st

from visearch.core.optimizer import Plan, optimize
from visearch.core.query import And, Diff, Node, Not, Or, Phrase, Term, parse, to_text

from .strategies import queries

UNIVERSE = frozenset(range(12))
Sets = dict[Term | Phrase, frozenset[int]]


def leaves_of(node: Node) -> Iterator[Term | Phrase]:
    match node:
        case Term() | Phrase():
            yield node
        case Not(child):
            yield from leaves_of(child)
        case And(children) | Or(children):
            for child in children:
                yield from leaves_of(child)
        case Diff(left, right):
            yield from leaves_of(left)
            yield from leaves_of(right)


def meaning(node: Node, sets: Sets) -> frozenset[int]:
    """[[q]] theo đúng định nghĩa trong đề tài."""
    match node:
        case Term() | Phrase():
            return sets[node]
        case Not(child):
            return UNIVERSE - meaning(child, sets)
        case And(children):
            return frozenset.intersection(*(meaning(child, sets) for child in children))
        case Or(children):
            return frozenset.union(*(meaning(child, sets) for child in children))
        case Diff(left, right):
            return meaning(left, sets) - meaning(right, sets)


def plan_meaning(plan: Plan, sets: Sets) -> frozenset[int]:
    result = meaning(plan.node, sets)
    return UNIVERSE - result if plan.complemented else result


def operators(node: Node) -> Iterator[Node]:
    yield node
    match node:
        case And(children) | Or(children):
            for child in children:
                yield from operators(child)
        case Not(child):
            yield from operators(child)
        case Diff(left, right):
            yield from operators(left)
            yield from operators(right)


@st.composite
def queries_with_sets(draw: st.DrawFn) -> tuple[Node, Sets]:
    query = draw(queries)
    subset = st.frozensets(st.sampled_from(sorted(UNIVERSE)))
    return query, {leaf: draw(subset) for leaf in dict.fromkeys(leaves_of(query))}


@given(queries_with_sets())
def test_meaning_is_preserved(case: tuple[Node, Sets]) -> None:
    query, sets = case
    plan = optimize(query, lambda leaf: len(sets[leaf]))
    assert plan_meaning(plan, sets) == meaning(query, sets)


@given(queries_with_sets())
def test_plan_has_no_not_and_is_flat(case: tuple[Node, Sets]) -> None:
    query, sets = case
    plan = optimize(query, lambda leaf: len(sets[leaf]))
    for node in operators(plan.node):
        assert not isinstance(node, Not)
        if isinstance(node, (And, Or)):
            assert len(node.children) >= 2
            assert len(set(node.children)) == len(node.children)
            assert not any(type(child) is type(node) for child in node.children)


@given(queries_with_sets())
@example((parse("a AND NOT b"), {Term("a"): frozenset({1, 2}), Term("b"): frozenset({2})}))  # kế hoạch có phép hiệu
def test_optimizing_twice_changes_nothing(case: tuple[Node, Sets]) -> None:
    query, sets = case
    plan = optimize(query, lambda leaf: len(sets[leaf]))
    again = optimize(plan.node, lambda leaf: len(sets[leaf]))
    assert again == Plan(plan.node, False)


def test_small_lists_are_intersected_first() -> None:
    sizes: dict[Term | Phrase, int] = {Term("a"): 900, Term("b"): 5, Term("c"): 70}
    for order in permutations(sizes):
        plan = optimize(And(order), sizes.__getitem__)
        assert plan == Plan(And((Term("b"), Term("c"), Term("a"))), False)


def reading_cost(order: Sequence[frozenset[int]]) -> int:
    """Tổng độ dài các danh sách vào khi giao trộn lần lượt theo ``order``."""
    met, total = order[0], 0
    for one in order[1:]:
        total += len(met) + len(one)
        met &= one
    return total


@given(st.lists(st.frozensets(st.integers(0, 15)), min_size=2, max_size=5))
def test_small_first_is_close_to_the_best_order(sets: list[frozenset[int]]) -> None:
    """Mệnh đề 3.3: các tập lồng nhau là trường hợp xấu nhất, và khi đó cỡ tăng dần là tốt nhất. Mệnh đề 3.5: với
    mọi bộ tập, cỡ tăng dần tốn không quá 2 - 2/m lần thứ tự tốt nhất."""
    sets.sort(key=len)
    nested = [frozenset(range(len(one))) for one in sets]
    count, small_first = len(sets), reading_cost(sets)
    for order in permutations(range(count)):
        cost = reading_cost([sets[i] for i in order])
        assert small_first * count <= (2 * count - 2) * cost
        assert reading_cost(nested) <= reading_cost([nested[i] for i in order]) >= cost


def test_the_bound_on_the_order_is_reached() -> None:
    """Danh sách rời với mọi danh sách khác đứng cuối cùng thì tốn đúng 2 - 2/m lần."""
    for count in range(2, 8):
        sets = [frozenset(range(10))] * (count - 1) + [frozenset(range(10, 20))]
        assert reading_cost(sets) * count == (2 * count - 2) * reading_cost(sets[::-1])


@pytest.mark.parametrize(
    ("query", "plan", "complemented"),
    [
        ("NOT NOT a", "a", False),
        ("NOT a", "a", True),
        ("a AND NOT b", "a TRỪ b", False),
        ("NOT a AND NOT b", "a OR b", True),
        ("NOT a OR NOT b", "a AND b", True),
        ("NOT (a OR NOT b)", "b TRỪ a", False),
        ("a OR NOT b", "b TRỪ a", True),
        ("a AND (b AND a) AND NOT c AND NOT d", "(a AND b) TRỪ (c OR d)", False),
        ("a OR (b OR a)", "a OR b", False),
        ("a a", "a", False),
    ],
)
def test_de_morgan_rewrites(query: str, plan: str, complemented: bool) -> None:
    result = optimize(parse(query), lambda leaf: 1)
    assert (to_text(result.node), result.complemented) == (plan, complemented)


@pytest.mark.parametrize(
    ("query", "plan"),
    [
        ("c AND ((a AND NOT b) OR (a AND NOT c))", "((a TRỪ b) OR (a TRỪ c)) AND c"),
        ("c AND ((a AND b) OR d)", "((a AND b) OR d) AND c"),
        ("d AND ((a AND b) OR d)", "d AND ((a AND b) OR d)"),
    ],
)
def test_estimated_sizes_decide_the_order(query: str, plan: str) -> None:
    """Cỡ ước lượng của phép hiệu là vế trái, của phép giao là vế nhỏ nhất, của phép hợp là tổng các vế."""
    sizes = {"a": 3, "b": 50, "c": 10, "d": 2}
    result = optimize(parse(query), lambda leaf: sizes[leaf.text] if isinstance(leaf, Term) else 0)
    assert to_text(result.node) == plan
