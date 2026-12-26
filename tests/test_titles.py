"""Mệnh đề 5.4: cộng điểm tên bài vẫn cho đúng top-k mà không phải chấm mọi tài liệu."""

from __future__ import annotations

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from visearch.core.engine import Options, SearchEngine
from visearch.core.index import Index
from visearch.core.query import Phrase, Term
from visearch.core.ranking import Model, best_first, score_all
from visearch.core.resolver import FuzzyIndex, Resolver
from visearch.core.textproc import strip_diacritics
from visearch.core.titles import TitleBonus, same_name, top_k_with_bonus

from .strategies import WORDS, increasing


@given(st.lists(st.floats(0, 3).map(lambda v: round(v, 1)), max_size=30), st.integers(0, 35))
def test_best_first_is_a_partial_sort(values: list[float], k: int) -> None:
    docs = np.arange(len(values)) * 3
    scores = np.array(values, dtype=np.float64)
    expected = sorted(range(len(values)), key=lambda i: (-values[i], i))[:k]
    assert best_first(docs, scores, k).tolist() == expected


@given(increasing(max_value=40), increasing(max_value=40))
def test_bonus_reaches_exactly_the_shared_documents(named: np.ndarray, docs: np.ndarray) -> None:
    bonus = TitleBonus(named, np.array([named + 1.0, named * 0.5]))
    given_to = {doc: (doc + 1.0, doc * 0.5) for doc in named.tolist()}
    assert bonus.of(docs).T.tolist() == [list(given_to.get(doc, (0.0, 0.0))) for doc in docs.tolist()]
    scores = np.ones(docs.size)
    bonus.add_to(scores, docs)
    assert scores.tolist() == [1.0 + sum(given_to.get(doc, ())) for doc in docs.tolist()]


def random_index(rng: np.random.Generator, size: int = 900) -> Index:
    """Bài dài ngắn khác nhau, vài từ rất phổ biến, một phần mười đã bị xóa."""
    share = 1 / np.arange(1, len(WORDS) + 1) ** 1.3
    texts = {
        doc: " ".join(rng.choice(WORDS, p=share / share.sum(), size=rng.integers(1, 40)).tolist())
        for doc in range(size)
    }
    index = Index()
    index.add_many(texts.items())
    for doc in rng.choice(size, size=size // 10, replace=False).tolist():
        index.delete(doc, texts[doc])
    return index


@pytest.mark.parametrize("model", ["bm25", "tfidf"])
@pytest.mark.parametrize("seed", range(6))
def test_same_answer_as_scoring_everything(seed: int, model: Model) -> None:
    """Mệnh đề đúng với mọi điểm thưởng không âm, nên điểm thưởng ở đây lấy ngẫu nhiên, nhiều giá trị bằng nhau."""
    rng = np.random.default_rng(seed)
    snapshot = random_index(rng).snapshot
    everything = snapshot.live.to_sorted()
    for _ in range(20):
        resolver = Resolver(snapshot, FuzzyIndex(), fold=False)
        units = [resolver.unit(Term(w)) for w in rng.choice(WORDS, size=rng.integers(1, 4), replace=False).tolist()]
        total = score_all(snapshot, units, everything, model)
        matching = everything[total > 0]
        named = np.sort(rng.choice(matching, size=rng.integers(0, matching.size), replace=False))
        bonus = TitleBonus(
            named, rng.choice([0.0, 0.5, 1.0, 4.0, 9.0], p=[0.1, 0.5, 0.2, 0.17, 0.03], size=(1, named.size))
        )
        bonus.add_to(total, everything)
        for k in (1, 3, 20):
            order = best_first(matching, total[np.searchsorted(everything, matching)], k)
            found = top_k_with_bonus(snapshot, units, k, model, bonus)
            assert found.docs.tolist() == matching[order].tolist()
            assert found.scores.tolist() == total[np.searchsorted(everything, found.docs)].tolist()


def engine_with(documents: list[tuple[str, str]]) -> SearchEngine:
    engine = SearchEngine()
    engine.index.add_many((i, f"{title}\n\n{text}") for i, (title, text) in enumerate(documents))
    engine.titles.add_many((i, title) for i, (title, _) in enumerate(documents))
    return engine


def test_the_article_named_in_the_query_comes_first() -> None:
    """Bài chính dài nên chỉ tính toàn văn thì thua một mẩu tin ngắn nhắc tới cùng tên."""
    engine = engine_with(
        [("Hà Nội", "phố cổ " * 300 + "hà nội " * 30), ("Tin", "món ngon hà nội"), ("Hà Giang", "cao nguyên đá")]
        + [("Khác", "bài khác")] * 30
    )
    for query in ("hà nội", "ha noi", "hà AND nội", '"hà nội"'):
        assert engine.search(query, 2, options=Options(titles=False)).docs == [1, 0]
        found = engine.search(query, 2)
        assert found.docs == [0, 1]
        in_title = [sum(float(reason["title_score"]) for reason in reasons) for reasons in engine.explain(found)]
        assert in_title[0] > 0 and in_title[1] == 0


def test_the_same_words_in_another_order_come_second() -> None:
    """Hai tên cùng các từ thì cùng điểm tên bài, nên tên trùng khít truy vấn phải được cộng hai lần."""
    engine = engine_with(
        [("Kỳ Hoa", "xã kỳ hoa"), ("Hoa Kỳ", "quốc gia " * 40 + "hoa kỳ " * 3), ("Quốc kỳ Hoa Kỳ", "lá cờ")]
        + [("Khác", "bài khác " * 9)] * 30
    )
    assert engine.search("hoa kỳ", 3, options=Options(titles=False)).docs[0] == 0, "chỉ tính nội dung thì bài ngắn hơn"
    for query in ("hoa kỳ", "hoa ky", "Hoa Kỳ!", "hoa AND kỳ", "hoa k*"):
        found = engine.search(query, 3)
        assert found.docs == [1, 0, 2], query
        assert found.bonus.exact == {1}
        first, second = ([float(reason["title_score"]) for reason in reasons] for reasons in engine.explain(found)[:2])
        assert first == [2 * part for part in second], "cùng các từ, cùng độ dài"
    assert engine.search("kỳ hoa", 1).docs == [0]
    assert engine.search("hoa kỳ hoa kỳ", 3).bonus.exact == set(), "gõ lặp thì không còn là tên ấy"
    assert engine.search("hoa~1 kỳ", 3).bonus.exact == {1}
    assert engine.search("hoà~1 kỳ", 3).bonus.exact == set(), "từ gần giống không phải là trùng khít"
    alone = engine_with([("Hoa", "hoa nở"), ("Khác", "bài khác")])
    assert alone.search("hoa", 1).bonus.exact == {0}
    assert alone.search("hoà~1", 1).bonus.exact == set(), "tên một từ cũng vậy"


@given(
    st.lists(st.lists(st.sampled_from(WORDS[:4]), max_size=4), max_size=12),
    st.lists(st.sampled_from(WORDS[:4]), min_size=1, max_size=4),
    st.booleans(),
)
def test_same_name_is_equality_of_word_sequences(names: list[list[str]], typed: list[str], fold: bool) -> None:
    index = Index()
    for start in range(0, len(names), 5):  # nhiều đoạn
        index.add_many((i, " ".join(names[i])) for i in range(start, min(start + 5, len(names))))
    if names:
        index.delete(0, " ".join(names[0]))
    typed = [strip_diacritics(word) for word in typed] if fold else typed
    resolver = Resolver(index.snapshot, FuzzyIndex(), fold=fold)
    docs = resolver.docs(Phrase(tuple(typed)))
    seen = (lambda words: list(map(strip_diacritics, words))) if fold else list
    expected = [i for i, name in enumerate(names) if i and seen(name) == typed]
    assert docs[same_name(resolver, typed, docs)].tolist() == expected


def test_sharing_one_word_with_a_title_earns_nothing() -> None:
    engine = engine_with([("Huế", "cố đô"), ("Chùa", "chùa thiên đà ở huế")] + [("Khác", "bài khác")] * 30)
    assert engine.ranked("thiên đà huế", 2).docs == [1, 0]
    assert engine.ranked("thiên đà huế", 2).bonus.docs.size == 0
    assert engine.boolean("thiên OR huế", 2).bonus.docs.tolist() == [0], "Boole: tên phải thỏa chính truy vấn"
    assert engine.boolean("huế AND NOT cố", 2).bonus.docs.tolist() == [0]
    assert engine.boolean("huế AND NOT cố", 2).docs == [1], "tên thỏa nhưng nội dung không thỏa thì không khớp"


def test_titles_out_of_step_with_the_text() -> None:
    """Hai chỉ mục được cập nhật lần lượt: tên của bài vừa xóa hay vừa thêm phải bị bỏ qua."""
    engine = SearchEngine()
    engine.index.add_many([(1, "an ba"), (2, "an ca")])
    engine.titles.add_many([(1, "an"), (2, "an"), (90, "an")])
    engine.index.delete(2, "an ca")
    assert engine.ranked("an", 5).docs == [1]
    assert engine.boolean("an OR ba", 5).docs == [1]
