"""T5, F3: WAND cho đúng top-k của cách vét cạn; điểm đúng công thức."""

from __future__ import annotations

from typing import Any

import numpy as np
import pytest
from hypothesis import assume, given
from hypothesis import strategies as st

from visearch.core import ranking
from visearch.core.index import Index, Snapshot
from visearch.core.query import Phrase, Term
from visearch.core.ranking import Model, Unit, best_first, doc_lengths, idf, score_all, tf_matrix, top_k, window_limits
from visearch.core.resolver import FuzzyIndex, Resolver
from visearch.core.segment import Block

from .invariants import source, watch
from .oracle import K1, B, Oracle
from .strategies import WORDS, corpora, leaves, words

models = st.sampled_from(["bm25", "tfidf"])
shifts = st.sampled_from([0, 1, 2, 6, 30])  # cửa sổ từ 1 tài liệu tới trọn đoạn (WAND gốc)
several_leaves = st.lists(leaves, min_size=1, max_size=5, unique=True)


def term_weight(model: Model, weight: float, tf: float, length: int, avgdl: float) -> float:
    """w(t, d) viết thẳng từ công thức."""
    if model == "tfidf":
        return weight * tf
    return weight * tf * (K1 + 1) / (tf + K1 * (1 - B + B * length / avgdl))


def make_index(documents: dict[int, str], pieces: int, dead: set[int]) -> Index:
    """Chỉ mục nhiều đoạn, có tài liệu đã xóa còn nằm trong danh sách nén."""
    index = Index()
    items = list(documents.items())
    for start in range(0, len(items), pieces):
        index.add_many(items[start : start + pieces])
    for doc in dead:
        index.delete(doc, documents[doc])
    return index


@st.composite
def ranked_cases(draw: st.DrawFn) -> tuple[dict[int, str], Snapshot, list[Term | Phrase], list[Unit]]:
    documents = draw(corpora(min_size=2))
    dead = draw(st.sets(st.sampled_from(sorted(documents)), max_size=len(documents) - 1))
    snapshot = make_index(documents, draw(st.integers(1, 6)), dead).snapshot
    alive = {doc: text for doc, text in documents.items() if doc not in dead}
    query = draw(several_leaves)
    resolver = Resolver(snapshot, FuzzyIndex(), fold=True)
    return alive, snapshot, query, [resolver.unit(leaf) for leaf in query]


@given(ranked_cases(), st.integers(1, 12), models, shifts)
def test_wand_equals_exhaustive_search_bit_for_bit(
    case: tuple[dict[int, str], Snapshot, list[Term | Phrase], list[Unit]], k: int, model: Model, shift: int
) -> None:
    """Định lý 5.2, kể cả khi nhiều tài liệu đồng điểm."""
    _, snapshot, _, units = case
    fast = top_k(snapshot, units, k, model, shift=shift)
    slow = top_k(snapshot, units, k, model, method="exhaustive")
    assert fast.docs.tolist() == slow.docs.tolist()
    assert fast.scores.tolist() == slow.scores.tolist()
    assert fast.scored <= slow.scored


@given(ranked_cases(), models)
def test_scores_follow_the_definition(
    case: tuple[dict[int, str], Snapshot, list[Term | Phrase], list[Unit]], model: Model
) -> None:
    alive, snapshot, query, units = case
    oracle = Oracle(alive)
    result = top_k(snapshot, units, len(alive), model)
    expected = dict(oracle.ranking(query, model))
    assert set(result.docs.tolist()) == set(expected)
    pairs = list(zip(result.docs.tolist(), result.scores.tolist(), strict=True))
    for doc, score in pairs:
        assert score == pytest.approx(expected[doc], rel=1e-9, abs=1e-9)
    assert pairs == sorted(pairs, key=lambda pair: (-pair[1], pair[0]))
    docs = np.array(sorted(expected), dtype=np.int32)
    scores = score_all(snapshot, units, docs, model)
    assert scores == pytest.approx([expected[doc] for doc in sorted(expected)], rel=1e-9, abs=1e-9)
    for unit, leaf in zip(units, query, strict=True):
        assert unit.df == pytest.approx(oracle.document_frequency(leaf))


def larger_case(seed: int) -> tuple[dict[int, str], Snapshot, list[Term | Phrase]]:
    """Vài trăm bài, từ phân bố lệch như văn bản thật, nhiều đoạn và một phần bài đã xóa."""
    rng = np.random.default_rng(seed)
    share = 1 / np.arange(1, len(WORDS) + 1) ** 1.5
    lengths = rng.choice([1, 5, 40], size=330)
    texts = {doc: " ".join(rng.choice(WORDS, p=share / share.sum(), size=length)) for doc, length in enumerate(lengths)}
    index = Index()
    for start, stop in ((0, 260), (260, 320), (320, 330)):
        index.add_many((doc, texts[doc]) for doc in range(start, stop))
    for doc in rng.choice(330, size=40, replace=False).tolist():
        index.delete(doc, texts.pop(doc))
    assert len(index.snapshot.segments) == 3 and index.snapshot.has_deleted
    query = rng.choice(WORDS, size=rng.integers(1, 5), replace=False).tolist()
    return texts, index.snapshot, [Term(word) for word in query]


Part = tuple[Block, float, int]


def parts_of(snapshot: Snapshot, units: list[Unit], s: int, model: Model) -> dict[int, Part]:
    """Các đơn vị có mặt trong đoạn thứ s, đúng dạng ``window_limits`` nhận."""
    weights = ranking.weights(snapshot, units, model)
    return {
        r: (block, float(weights[r]), unit.scale)
        for r, unit in enumerate(units)
        if (block := unit.blocks[s]) is not None
    }


@pytest.mark.parametrize("shift", [2, 4, 30])
@pytest.mark.parametrize("model", ["bm25", "tfidf"])
@pytest.mark.parametrize("seed", range(8))
def test_wand_scores_exactly_the_documents_whose_limits_reach_the_threshold(
    seed: int, model: Model, shift: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Mệnh đề 5.3: d được chấm khi và chỉ khi tổng cận các đơn vị có trong d đạt ngưỡng lúc tới d."""
    texts, snapshot, query = larger_case(seed)
    resolver = Resolver(snapshot, FuzzyIndex(), fold=False)
    units = [resolver.unit(leaf) for leaf in query]
    scores = dict(Oracle(texts, fold=False).ranking(query, model))
    visited: list[list[int]] = []
    kernel = ranking._wand

    def spy(words: Any, cur: Any, wanted: np.ndarray, *rest: Any) -> Any:
        visited.append(wanted.tolist())
        return kernel(words, cur, wanted, *rest)

    monkeypatch.setattr(ranking, "_wand", spy)
    for k in (1, 2, 4, 10):
        visited.clear()
        fast = top_k(snapshot, units, k, model, shift=shift)
        calls = iter(visited)
        best: list[tuple[float, int]] = []  # top-k của các tài liệu đã xét
        scored = 0
        for s, segment in enumerate(snapshot.segments):
            parts = parts_of(snapshot, units, s, model)
            if not parts:
                continue
            limits, totals = window_limits(segment, list(parts.values()), model, snapshot.avgdl, shift)
            first, second = next(calls), next(calls)
            rest = [w for w in range(totals.size) if w not in first]
            assert set(second) <= set(rest)
            for w in [*first, *rest]:
                start = segment.base + (w << shift)
                for doc in range(start, min(segment.base + segment.span, start + (1 << shift))):
                    if doc not in scores:
                        continue
                    threshold = best[-1][0] if len(best) == k else -1.0
                    words_here = set(texts[doc].split())
                    here = sum(limits[i, w] for i, r in enumerate(parts) if units[r].label in words_here)
                    scored += here >= threshold
                    best = sorted([*best, (scores[doc], doc)], key=lambda pair: (-pair[0], pair[1]))[:k]
        assert next(calls, None) is None
        assert [round(score, 9) for score in fast.scores] == [round(score, 9) for score, _ in best]
        assert fast.scored == scored
        slow = top_k(snapshot, units, k, model, method="exhaustive")
        assert (slow.docs.tolist(), slow.scores.tolist()) == (fast.docs.tolist(), fast.scores.tolist())
        assert slow.scored == len(scores)


@given(ranked_cases(), models, st.integers(0, 6))
def test_limits_hold_after_the_average_length_has_changed(
    case: tuple[dict[int, str], Snapshot, list[Term | Phrase], list[Unit]], model: Model, shift: int
) -> None:
    """Bổ đề 5.1: đỉnh tính theo độ dài trung bình của đoạn vẫn cho cận đúng khi cả kho đã khác."""
    alive, snapshot, _, units = case
    docs = np.array(sorted(alive), dtype=np.int64)
    lengths, tf = doc_lengths(snapshot, docs), tf_matrix(snapshot, units, docs)
    for s, segment in enumerate(snapshot.segments):
        parts = parts_of(snapshot, units, s, model)
        limits, totals = window_limits(segment, list(parts.values()), model, snapshot.avgdl, shift)
        assert totals.tolist() == pytest.approx(np.where(limits > 0, limits, 0).sum(axis=0).tolist())
        for i, (r, (_, weight, _)) in enumerate(parts.items()):
            for j in np.flatnonzero((docs >= segment.base) & (docs < segment.base + segment.span)):
                limit = limits[i, (docs[j] - segment.base) >> shift]
                if tf[r, j]:
                    assert term_weight(model, weight, tf[r, j], int(lengths[j]), snapshot.avgdl) <= limit


@given(corpora(), words, models, st.integers(0, 4))
def test_limits_are_attained_while_the_average_length_stands(
    documents: dict[int, str], word: str, model: Model, shift: int
) -> None:
    index = Index()
    index.add_many(documents.items())
    unit = Resolver(index.snapshot, FuzzyIndex(), fold=False).unit(Term(word))
    assume(unit.df)
    segment = index.snapshot.segments[0]
    limits, _ = window_limits(
        segment, list(parts_of(index.snapshot, [unit], 0, model).values()), model, index.snapshot.avgdl, shift
    )
    found = top_k(index.snapshot, [unit], len(documents), model)
    best = np.full(limits.shape[1], -1.0)  # cửa sổ không chứa từ thì cận âm
    np.maximum.at(best, (found.docs - segment.base) >> shift, found.scores)
    assert limits[0].tolist() == pytest.approx(best.tolist(), rel=2e-9)
    assert np.all(limits[0] >= best)


def test_limits_grow_when_short_documents_are_joined_by_long_ones() -> None:
    """Đoạn cũ toàn bài một âm tiết: độ bão hòa của nó tăng mạnh khi độ dài trung bình tăng."""
    index = Index()
    index.add_many((doc, "an") for doc in range(2000))
    index.add_many([(2000, "ba " * 990)])
    snapshot = index.snapshot
    unit = Resolver(snapshot, FuzzyIndex()).unit(Term("an"))
    old = snapshot.segments[0]
    assert old.avgdl == 1.0 < snapshot.avgdl
    parts = parts_of(snapshot, [unit], 0, "bm25")
    limits, _ = window_limits(old, list(parts.values()), "bm25", snapshot.avgdl, 6)
    assert np.all(limits >= term_weight("bm25", parts[0][1], 1, 1, snapshot.avgdl))


@given(st.lists(st.integers(0, 5), max_size=60), st.integers(1, 9))
def test_heap_keeps_the_best_of_everything_offered(points: list[int], k: int) -> None:
    scores, docs = np.empty(k), np.empty(k, dtype=np.int64)
    size = 0
    for doc, score in enumerate(points):
        size = ranking._offer(scores, docs, size, float(score), doc)
        best = sorted(((s, d) for d, s in enumerate(points[: doc + 1])), key=lambda pair: (-pair[0], pair[1]))[:k]
        assert sorted(zip(scores[:size].tolist(), docs[:size].tolist(), strict=True)) == sorted(best)
        assert (scores[0], docs[0]) == best[-1], "gốc của đống là kết quả kém nhất"


@given(
    corpora(min_size=3), st.lists(words, min_size=2, max_size=4, unique=True), st.integers(1, 4), models, shifts
)  # fmt: skip
def test_heap_invariant_of_wand(documents: dict[int, str], query: list[str], k: int, model: Model, shift: int) -> None:
    """Đầu mỗi vòng, đống chứa đúng top-k của mọi tài liệu đã xét xong."""
    index = Index()
    index.add_many(documents.items())
    snapshot = index.snapshot
    resolver = Resolver(snapshot, FuzzyIndex(), fold=False)
    units = [unit for word in query if (unit := resolver.unit(Term(word))).df]
    assume(units)
    segment = snapshot.segments[0]
    everything = top_k(snapshot, units, len(documents), model, method="exhaustive")
    ranked = list(zip(everything.scores.tolist(), (everything.docs - segment.base).tolist(), strict=True))
    done: set[int] = set()  # các cửa sổ đã xét trong lượt trước

    def invariant(v: dict[str, Any]) -> None:
        here = {*done, *(w for w in v["wanted"].tolist() if w < v["w"])}
        reached = min((int(v["cur"][r, ranking.DOC]) for r in v["order"][: v["m"]]), default=v["stop"])
        passed = [
            (score, doc) for score, doc in ranked if doc >> shift in here or (doc >> shift == v["w"] and doc < reached)
        ]
        size = v["size"]
        heap = zip(v["scores"][:size].tolist(), (v["docs"][:size] - segment.base).tolist(), strict=True)
        assert sorted(heap) == sorted(passed[:k])

    # Chạy bản Python của _wand; các hạt nhân nhỏ mà nó gọi vẫn là mã máy.
    original = ranking._wand

    def slowly(words: Any, cur: Any, wanted: np.ndarray, *rest: Any) -> Any:
        result = source(original)(words, cur, wanted, *rest)
        done.update(wanted.tolist())
        return result

    ranking._wand = slowly
    try:
        with watch(original, "threshold = scores[0]", invariant) as loop:
            top_k(snapshot, units, k, model, shift=shift)
    finally:
        ranking._wand = original
    assert loop.count >= 1


def test_pruning_skips_documents_that_cannot_win() -> None:
    index = Index()
    index.add_many((doc, "hiếm hoi " * 5 if doc < 5 else "của và là") for doc in range(2000))
    resolver = Resolver(index.snapshot, FuzzyIndex(), fold=False)
    units = [resolver.unit(Term(word)) for word in ("hiếm", "của")]
    result = top_k(index.snapshot, units, 5)
    assert result.docs.tolist() == [0, 1, 2, 3, 4]
    assert result.scored < 20


def test_ties_are_broken_by_document_id() -> None:
    index = Index()
    index.add_many((doc, "an ba") for doc in range(50))
    units = [Resolver(index.snapshot, FuzzyIndex()).unit(Term("an"))]
    for model in ("bm25", "tfidf"):
        assert top_k(index.snapshot, units, 7, model).docs.tolist() == list(range(7))


@pytest.mark.parametrize("shift", [0, 1])
def test_limits_equal_to_the_threshold_are_not_skipped(shift: int) -> None:
    """Từ có trong mọi bài thì TF-IDF cho nó 0 điểm: cận của cửa sổ đúng bằng ngưỡng, số hiệu nhỏ vẫn phải thắng.

    Các cửa sổ được xét trước chứa "hiếm", nhưng gần như mọi bài có "hiếm" đã xóa: với ``shift`` bằng 0 chúng không
    đủ k bài, bằng 1 thì chúng đưa vào đống những bài 0 điểm có số hiệu lớn.
    """
    index = Index()
    rare = range(337, 400, 2)
    index.add_many((doc, "an hiếm" if doc in rare else "an") for doc in range(400))
    for doc in rare[:-1]:
        index.delete(doc, "an hiếm")
    assert index.snapshot.has_deleted
    units = [Resolver(index.snapshot, FuzzyIndex()).unit(Term(word)) for word in ("an", "hiếm")]
    assert top_k(index.snapshot, units, 5, "tfidf", shift=shift).docs.tolist() == [399, 0, 1, 2, 3]


def test_a_word_may_be_missing_from_the_first_segment() -> None:
    index = Index()
    index.add_many((doc, "an") for doc in range(40))
    index.add_many([(40, "ba")])
    assert len(index.snapshot.segments) == 2
    units = [Resolver(index.snapshot, FuzzyIndex()).unit(Term("ba"))]
    assert top_k(index.snapshot, units, 3).docs.tolist() == [40]
    assert tf_matrix(index.snapshot, units, np.array([0, 40])).tolist() == [[0, 1]]


@given(st.lists(st.integers(0, 4), max_size=30), st.integers(0, 35))
def test_best_first_equals_sorting_everything(points: list[int], k: int) -> None:
    docs = 3 * np.arange(len(points))
    expected = sorted(range(len(points)), key=lambda i: (-points[i], i))[:k]
    assert best_first(docs, np.array(points, dtype=np.float64), k).tolist() == expected


def test_nothing_to_rank() -> None:
    index = Index()
    index.add(0, "an")
    unknown = [Resolver(index.snapshot, FuzzyIndex()).unit(Term("zz"))]
    known = [Resolver(index.snapshot, FuzzyIndex()).unit(Term("an"))]
    assert top_k(index.snapshot, unknown, 5).docs.size == 0
    assert top_k(index.snapshot, [], 5).docs.size == 0
    assert top_k(index.snapshot, known, 0).docs.size == 0
    assert top_k(Index().snapshot, [], 5).docs.size == 0
    assert tf_matrix(index.snapshot, [], np.array([0])).shape == (0, 1)
    assert idf("bm25", 10, 0) == idf("tfidf", 10, 0) == 0.0


def test_weights_by_hand() -> None:
    """N = 4, n = 1: idf = ln(1 + 3,5/1,5) = 1,2039728; tf = 2, |d| = avgdl nên mẫu số là 2 + 1,2."""
    index = Index()
    index.add_many([(0, "an an"), (1, "ba ba"), (2, "ba ca"), (3, "ca ba")])
    units = [Resolver(index.snapshot, FuzzyIndex(), fold=False).unit(Term("an"))]
    assert top_k(index.snapshot, units, 1, "bm25").scores == pytest.approx([1.2039728 * 2 * 2.2 / 3.2])
    assert top_k(index.snapshot, units, 1, "tfidf").scores == pytest.approx([2 * np.log(4)])
