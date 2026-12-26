"""Tìm Boole, tìm chịu lỗi, giải thích điểm và gợi ý chính tả trên lõi hoàn chỉnh."""

from __future__ import annotations

import importlib
import pkgutil
from collections import Counter

import pytest
from hypothesis import example, given
from hypothesis import strategies as st

import visearch.core
from visearch.core.engine import MAX_RANKED_TERMS, Options, SearchEngine, compile_kernels
from visearch.core.evaluator import Trace
from visearch.core.fm_index import FMIndex
from visearch.core.index import Index
from visearch.core.query import And, Node, Not, Or, Phrase, QueryError, Term, positive_leaves, to_text
from visearch.core.ranking import Model
from visearch.core.resolver import MAX_FUZZY_LENGTH, MAX_RANKED_VARIANTS, FuzzyIndex, Memo, Resolver
from visearch.core.snippet import Hit

from .conftest import JIT_ENABLED
from .oracle import Oracle, unaccented, without
from .strategies import corpora, patterns, queries, without_accents, words

options = st.builds(
    Options,
    fold=st.booleans(),
    delta=st.sampled_from([0, 0, 1, 2]),
    model=st.sampled_from(["bm25", "tfidf"]),
    titles=st.booleans(),
)


def make_engine(documents: dict[int, str], pieces: int = 4, dead: set[int] | None = None) -> SearchEngine:
    """Tên bài là dòng đầu của văn bản, nếu văn bản có nhiều dòng."""
    engine = SearchEngine()
    names = {doc: title_of(text) for doc, text in documents.items()}
    for index, texts in ((engine.index, documents), (engine.titles, names)):
        items = list(texts.items())
        for start in range(0, len(items), pieces):
            index.add_many(items[start : start + pieces])
        for doc in dead or ():
            index.delete(doc, texts[doc])
    return engine


def title_of(text: str) -> str:
    return text.split("\n")[0] if "\n" in text else ""


@st.composite
def engines(draw: st.DrawFn) -> tuple[dict[int, str], SearchEngine]:
    documents = draw(corpora())
    for doc in draw(st.sets(st.sampled_from(sorted(documents)))):
        documents[doc] = draw(st.lists(words, max_size=3).map(" ".join)) + "\n" + documents[doc]
    dead = draw(st.sets(st.sampled_from(sorted(documents)), max_size=len(documents) - 1))
    engine = make_engine(documents, draw(st.integers(1, 6)), dead)
    return {doc: text for doc, text in documents.items() if doc not in dead}, engine


def scores_by_definition(
    documents: dict[int, str], docs: list[int], query: Node, typed: list[str], chosen: Options, fold: bool
) -> dict[int, float]:
    """F(d) = S(d), cộng thêm T(d) nếu riêng tên bài đã thỏa truy vấn, cộng hai lần nếu tên trùng khít các từ đã gõ."""
    leaves = positive_leaves(query)
    in_text = Oracle(documents, fold, chosen.delta)
    in_title = Oracle({doc: title_of(text) for doc, text in documents.items()}, fold, chosen.delta)
    named = in_title.docs_of(query) if chosen.titles else []
    times = {doc: 1 + in_title.is_exactly(typed, doc) for doc in named}
    return {
        doc: in_text.score(leaves, doc, chosen.model) + times.get(doc, 0) * in_title.score(leaves, doc, chosen.model)
        for doc in docs
    }


@given(engines(), st.one_of(queries, queries.map(without_accents)), options)
def test_boolean_search_equals_brute_force(
    case: tuple[dict[int, str], SearchEngine], query: Node, chosen: Options
) -> None:
    documents, engine = case
    fold = chosen.fold and unaccented([to_text(query)])
    expected = Oracle(documents, fold, chosen.delta).docs_of(query)
    assert engine.match(to_text(query), chosen).tolist() == expected

    result = engine.boolean(to_text(query), 100, options=chosen)
    assert result.total == len(expected)
    assert sorted(result.docs) == expected
    typed = [word for leaf in positive_leaves(query) for word in leaf.words]
    scores = scores_by_definition(documents, expected, query, typed, chosen, fold)
    assert result.scores == pytest.approx([scores[doc] for doc in result.docs], rel=1e-9, abs=1e-9)
    pairs = list(zip(result.scores, result.docs, strict=True))
    assert pairs == sorted(pairs, key=lambda pair: (-pair[0], pair[1]))


several_words = st.lists(st.one_of(words, words, patterns), min_size=1, max_size=4)
bare_words = several_words.map(lambda query: [without(word, None) for word in query])


@given(engines(), st.one_of(several_words, bare_words), options)
def test_ranked_search_equals_brute_force(
    case: tuple[dict[int, str], SearchEngine], query: list[str], chosen: Options
) -> None:
    documents, engine = case
    fold = chosen.fold and unaccented(query)
    leaves = tuple(Term(word) for word in dict.fromkeys(query))
    matching = Oracle(documents, fold, chosen.delta).docs_of(Or(leaves))
    expected = scores_by_definition(documents, matching, And(leaves), query, chosen, fold)
    result = engine.ranked(" ".join(query), 100, options=chosen)
    assert set(result.docs) == set(expected)
    assert result.scores == pytest.approx([expected[doc] for doc in result.docs], rel=1e-9, abs=1e-9)
    pairs = list(zip(result.scores, result.docs, strict=True))
    assert pairs == sorted(pairs, key=lambda pair: (-pair[0], pair[1]))
    for score, reasons in zip(result.scores, engine.explain(result), strict=True):
        shares = [float(reason["score"]) + float(reason["title_score"]) for reason in reasons]
        assert sum(shares) == pytest.approx(score)


@given(engines(), st.one_of(queries, queries.map(without_accents)), options, st.data())
def test_hits_equal_brute_force(
    case: tuple[dict[int, str], SearchEngine], query: Node, chosen: Options, data: st.DataObject
) -> None:
    """Chỗ khớp đọc từ chỉ mục nén trùng với chỗ khớp dò trên văn bản, kể cả ở tài liệu không khớp."""
    documents, engine = case
    oracle = Oracle(documents, chosen.fold and unaccented([to_text(query)]), chosen.delta)
    result = engine.boolean(to_text(query), 10, options=chosen)
    wanted = data.draw(st.sets(st.sampled_from(sorted(documents))))
    assert engine.hits(result, wanted) == {
        doc: [
            Hit(place, len(leaf.words), number)
            for number, leaf in enumerate(result.leaves)
            for place in oracle.places(leaf, doc)
        ]
        for doc in wanted
    }


@given(engines(), queries, st.integers(1, 5))
def test_pages_are_slices_of_the_full_ranking(
    case: tuple[dict[int, str], SearchEngine], query: Node, size: int
) -> None:
    _, engine = case
    for mode in ("boolean", "ranked"):
        text = to_text(query) if mode == "boolean" else "an ba học"
        whole = engine.search(text, 100, 0, mode)
        for start in range(0, len(whole.docs) + 1, size):
            page = engine.search(text, size, start, mode)
            assert page.docs == whole.docs[start : start + size]
            assert page.scores == whole.scores[start : start + size]


def steps(trace: Trace) -> list[Trace]:
    return [step for child in trace.children for step in steps(child)] + [trace]


@given(engines(), queries)
def test_every_step_of_the_trace_reports_a_plausible_size(
    case: tuple[dict[int, str], SearchEngine], query: Node
) -> None:
    documents, engine = case
    result = engine.boolean(to_text(query), 10)
    assert result.trace is not None
    assert result.trace.size == result.total
    for step in steps(result.trace):
        assert 0 <= step.size <= len(documents)
        assert step.op in {"GIAO", "HỢP", "HIỆU", "BÙ", "TỪ", "CỤM TỪ", "BỎ QUA"}
        assert step.method, "bước nào cũng phải nói cách tính"


def big_engine() -> SearchEngine:
    """Đủ lớn để bộ tính chọn giao nhảy, tìm trên dữ liệu nén và hợp bằng xâu bit."""
    texts = {doc: "của và" for doc in range(2000)}
    texts |= {doc: "của học toán" for doc in range(0, 2000, 400)}
    texts[7] = "của hòa bình"
    return make_engine(texts, 700)


@pytest.mark.parametrize(
    ("query", "count", "method"),
    [
        ("học AND của", 5, "tìm trên danh sách nén"),
        ("học AND NOT của", 0, "tìm trên danh sách nén"),
        ("học AND (của OR hòa)", 5, "trộn; giao nhảy"),
        ("học OR hòa OR bình", 6, "xâu bit"),
        ("toán AND hòa AND của", 0, "vế trước đã rỗng"),
        ("NOT của", 0, "xâu bit"),
        ('"của học"', 5, "giao địa chỉ"),
        ("*a", 2000, "hợp 3 từ"),
    ],
)
def test_the_evaluator_picks_the_expected_algorithm(query: str, count: int, method: str) -> None:
    result = big_engine().boolean(query, 10)
    assert result.total == count
    assert result.trace is not None
    assert method in {step.method for step in steps(result.trace)}


def test_mode_is_detected_from_the_text() -> None:
    engine = make_engine({1: "toán học", 2: "tin học and not"})
    for text in ("toán AND học", "NOT toán", '"toán học"', "“toán học”", "toán~1", "toán OR(học)", "t*n học"):
        assert engine.search(text).mode == "boolean", text
    for text in ("toán học", "ANDROID", "and not", "(toán)", "a~b", "toán (rời rạc", 'màn hình 24" và 27"', "2 * 3"):
        assert engine.search(text).mode == "ranked", text
    assert engine.search('"toán học" 24"').mode == "ranked", "ngoặc lẻ trong câu thường không phải là lỗi"
    assert engine.search("toán", mode="boolean").mode == "boolean"
    for text in ("toán AND", "toán~3", "(toán AND học"):
        with pytest.raises(QueryError):
            engine.search(text)


def test_unusable_ranked_queries() -> None:
    engine = make_engine({1: "an"})
    with pytest.raises(QueryError, match="ít nhất một từ"):
        engine.ranked(" ... ", 10)
    with pytest.raises(QueryError, match="quá"):
        engine.ranked(" ".join(f"t{i}" for i in range(MAX_RANKED_TERMS + 1)), 10)


def test_fold_and_fuzzy_options() -> None:
    engine = make_engine({1: "trường học", 2: "trưởng thành", 3: "truong", 4: "trong"})

    def found(text: str, **chosen: object) -> list[int]:
        return engine.match(text, Options(**chosen)).tolist()  # type: ignore[arg-type]

    assert found("truong") == [1, 2, 3]
    assert found("truong", fold=False) == [3]
    assert found("trường") == [1]
    assert found("trường~1") == [1, 2]
    assert found("trường~1", delta=2) == [1, 2], "mức ghi riêng thắng mức chung, kể cả khi nhỏ hơn"
    assert found('"trường"', delta=2) == [1], "trong ngoặc kép là khớp chính xác"
    assert found('"truong"', delta=2) == [1, 2, 3], "nhưng vẫn bỏ qua dấu nếu người gõ không gõ dấu"
    assert found("trường", delta=2) == [1, 2, 3, 4], "ườ thành uo, hoặc thành o, đều tốn 2"
    assert found("trươnng", delta=1) == []
    assert found("trươnng", delta=2) == [1, 2]
    assert found('"truong hoc"', delta=2) == [1], "cụm trong ngoặc kép không chịu lỗi chữ"
    assert found('"trưởng học"', delta=2) == []


def test_patterns() -> None:
    engine = make_engine({1: "trường học", 2: "trưởng thành", 3: "truong", 4: "đại học 한국", 5: "đại hội"}, 2)

    def found(text: str, **chosen: object) -> list[int]:
        return engine.match(text, Options(**chosen)).tolist()  # type: ignore[arg-type]

    assert found("tr*ng") == [1, 2, 3]
    assert found("tr*ng", fold=False) == [1, 2, 3], "chữ không dấu trong mẫu chỉ thay cho chính nó"
    assert found("*ường") == [1]
    assert found("*uong") == [1, 2, 3]
    assert found("*uong", fold=False) == [3]
    assert found("*uong AND học") == [], "câu có dấu thì mẫu không dấu cũng tìm đúng như gõ"
    assert found("한*") == [4]
    assert found('"đại h*"') == [4, 5]
    assert found('"đại *c"') == [4]
    assert found("tr*ng", delta=2) == [1, 2, 3], "mẫu không chịu lỗi chữ"
    assert found("trường*") == [1], "dấu * thay được cho dãy rỗng"
    assert found("q* OR NOT đ*") == [1, 2, 3]
    assert engine.expansions(engine.search("*uong"))[0]["count"] == 3


def test_a_pattern_scores_every_word_it_matches() -> None:
    """Mọi từ khớp mẫu đều ngang nhau, nên tìm xếp hạng không được bỏ bớt như với các từ viết gần giống."""
    engine = crowded_engine()
    found = engine.match("b*").tolist()
    assert len(found) > MAX_RANKED_VARIANTS
    assert sorted(engine.ranked("b*", 1000).docs) == found


def test_a_pattern_may_be_too_broad(monkeypatch: pytest.MonkeyPatch) -> None:
    engine = make_engine({1: "trường học", 2: "trưởng thành", 3: "truong"})
    monkeypatch.setattr(FMIndex.candidates, "__defaults__", (2,))
    assert engine.match("h*").tolist() == [1]
    for text, chosen in (("NOT tr*", "boolean"), ("học tr*", "ranked"), ('"tr* h*"', "auto")):
        with pytest.raises(QueryError, match="“tr\\*” khớp quá nhiều từ") as caught:
            engine.search(text, mode=chosen)  # type: ignore[arg-type]
        assert caught.value.position is None


def test_a_query_never_looks_up_a_word_twice(monkeypatch: pytest.MonkeyPatch) -> None:
    """Kể cả khi lớp nhớ dùng chung nhỏ tới mức quên ngay những gì vừa nhớ."""
    engine = make_engine({1: "toán học", 2: "tin học"})
    asked: list[tuple[str, int]] = []
    find = Resolver._find_variants

    def counted(self: Resolver, word: str, delta: int) -> object:
        asked.append((word, delta))
        return find(self, word, delta)

    monkeypatch.setattr(Resolver, "_find_variants", counted)
    monkeypatch.setattr("visearch.core.engine.Memo", lambda: Memo(1))
    result = engine.boolean("t* AND h* AND NOT s*", 10)
    engine.hits(result, result.docs)
    engine.expansions(result)
    assert set(asked) == {("t*", 0), ("h*", 0), ("s*", 0)}
    assert max(Counter(asked).values()) <= 2, "một lần cho toàn văn, một lần cho tên bài"


def test_bare_words_are_literal_once_the_query_has_accents() -> None:
    engine = make_engine({1: "an toàn điện", 2: "bữa ăn toàn món điện tử", 3: "án phí"})
    assert sorted(engine.search("an").docs) == [1, 2, 3]
    assert engine.match("an AND dien").tolist() == [1, 2]
    assert engine.match("an AND điện").tolist() == [1]
    assert engine.search("an toàn điện", 1).docs == [1]
    assert engine.expansions(engine.search("an toàn điện")) == []


def test_results_follow_index_updates() -> None:
    engine = make_engine({1: "toán học"})
    assert engine.search("hoc", options=Options(delta=1)).docs == [1]
    engine.index.add(2, "khoa học")
    assert sorted(engine.search("hoc", options=Options(delta=1)).docs) == [1, 2]
    engine.index.delete(1, "toán học")
    assert engine.search("hoc", options=Options(delta=1)).docs == [2]
    assert engine.search("toán", options=Options(delta=1)).docs == []


def test_memo_never_outgrows_its_limit() -> None:
    memo = Memo(capacity=1000)
    made: list[int] = []

    def value(key: int) -> int:
        def make() -> int:
            made.append(key)
            return key

        return memo.get(key, make, lambda _: 200)

    for key in (0, 1, 0, 1, 2, 0, 3, 0):
        assert value(key) == key
        assert memo.used <= 1000
    assert made == [0, 1, 2, 3, 0], "bốn mục là đầy: nhớ mục thứ tư thì quên ba mục trước"


def test_results_do_not_depend_on_what_is_remembered(monkeypatch: pytest.MonkeyPatch) -> None:
    engine = make_engine({doc: f"từ{doc} học toán" for doc in range(20)})
    queries = [(f"tu{doc % 5}", Options(delta=doc % 3)) for doc in range(20)]
    remembered = [engine.search(text, 20, options=chosen).scores for text, chosen in queries]
    monkeypatch.setattr("visearch.core.engine.Memo", lambda: Memo(1))
    engine.forget()
    assert [engine.search(text, 20, options=chosen).scores for text, chosen in queries] == remembered


def test_expansions() -> None:
    engine = make_engine({1: "trường học", 2: "trưởng"})
    result = engine.search('truong AND ("hoc" OR hoc~1 OR zzz)')
    expansions = {row["term"]: [v["text"] for v in row["variants"]] for row in engine.expansions(result)}
    assert expansions == {"truong": ["trường", "trưởng"], "hoc": ["học"], "zzz": []}


def crowded_engine() -> SearchEngine:
    """Kho có rất nhiều từ gần giống nhau."""
    letters = "abcdefghiklmnopqrstuvxy"
    close = [a + b for a in letters for b in letters] + [f"b{a}{b}" for a in letters for b in letters]
    return make_engine({doc: word for doc, word in enumerate(close)}, 200)


@pytest.mark.parametrize(("word", "delta"), [("ba", 1), ("ba", 2), ("bax", 2), ("qqxyz", 2), ("ba", 0)])
def test_ranked_search_uses_the_nearest_variants(word: str, delta: int) -> None:
    """Dừng ở bán kính nhỏ khi đã đủ biến thể mà không đổi kết quả; con số báo ra là số từ đã dùng thật."""
    engine = crowded_engine()
    everything = Resolver(engine.index.snapshot, engine.fuzzy, delta=delta).variants(Term(word))
    nearest = Resolver(engine.index.snapshot, engine.fuzzy, delta=delta, ranked=True).variants(Term(word))
    assert nearest == everything[:MAX_RANKED_VARIANTS]

    result = engine.ranked(word, 1000, options=Options(delta=delta))
    assert len(result.docs) == len(nearest) == engine.matched(result)
    if delta:
        assert [row["count"] for row in engine.expansions(result)] == [len(nearest)]
    assert engine.boolean(word, 1, options=Options(delta=delta)).total == len(everything)


def test_very_long_words_stay_out_of_the_fuzzy_index() -> None:
    long = "x" * (MAX_FUZZY_LENGTH + 1)
    engine = make_engine({1: f"{long} học", 2: "y" * MAX_FUZZY_LENGTH, 3: "x" * 30_000})
    fuzzy = FuzzyIndex()
    fuzzy.sync(engine.index.snapshot)
    assert sorted(fuzzy.exact.words) == ["học", "y" * MAX_FUZZY_LENGTH]
    assert engine.match(long).tolist() == engine.match(f"{long}~1").tolist() == [1], "gõ đúng thì vẫn tìm thấy"
    assert engine.match("y" * (MAX_FUZZY_LENGTH - 1) + "~1").tolist() == [2]


@pytest.fixture(scope="module")
def suggesting() -> SearchEngine:
    texts = ["trường đại học hà nội"] * 700 + ["chiến tranh thế giới"] * 700 + ["trương phi"] * 3
    texts += ["trưong đại học", "cơm chiên"]  # một lỗi gõ và một từ khác nghĩa có thật trong kho
    return make_engine(dict(enumerate(texts)), 1000)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("trưong đại học", "trường đại học"),
        ("trường đại hocj", "trường đại học"),
        ("chiên tranh", "chiến tranh"),
        ("truong dai hocc", "truong dai hoc"),
        ("truong đại học", "trường đại học"),
        ("trường đại học", None),
        ("truong dai hoc", None),
        ("trương phi", None),
        ("covid 19", None),
        ("học", None),
        ("cơm chiên", None),
        ("zzzzzz", None),
        ("trường đại hcọ", "trường đại học"),
        ("truong dai hco", "truong dai hoc"),
        ("chiến tranh thế giới thứ hay", None),
        ("truowngf ddaij hocj haf nooij", "trường đại học hà nội"),
        ("truong72 d9ai5 hoc5", "trường đại học"),
        ("chien61 tranh", "chiến tranh"),
        ("hocj", "học"),
        ("chiênn tranh", "chiến tranh"),
        ("truowngf dai hocj", "trường đại học"),
        ("truowngf ddai hocj", "trường đại học"),
        ("cowm chieen", "cơm chiên"),
        ("boots of spanish leather", None),
    ],
)
def test_suggestions(suggesting: SearchEngine, text: str, expected: str | None) -> None:
    assert suggesting.suggest(text) == expected


syllables = st.sampled_from("ban bán bàn bạn cam cám cảm nam năm nấm".split())
typed = st.one_of(syllables, st.sampled_from("bna cma nma bánn năn cảnm".split()))


@given(st.lists(st.tuples(st.lists(syllables, min_size=2, max_size=3), st.sampled_from([1, 40, 90])), max_size=5),
       st.lists(typed, min_size=1, max_size=3))  # fmt: skip
@example([(["ban", "cảm"], 1), (["bán", "cảm"], 90)], ["bna", "cảm"])
def test_a_suggestion_needs_no_further_suggestion(phrases: list[tuple[list[str], int]], query: list[str]) -> None:
    texts = [" ".join(words) for words, count in phrases for _ in range(count)]
    engine = make_engine(dict(enumerate(texts)))
    suggestion = engine.suggest(" ".join(query))
    assert suggestion is None or engine.suggest(suggestion) is None


def test_suggestions_work_on_a_tiny_collection() -> None:
    engine = make_engine({1: "nội quy phòng đọc", 2: "kế hoạch kiểm kê", 3: "phòng máy"})
    assert engine.suggest("phongf đọc") == "phòng đọc"
    assert engine.suggest("phòng đọcc") == "phòng đọc"
    assert engine.suggest("quy hoạchh") == "quy hoạch", "không bài nào viết liền hai từ này"
    assert engine.suggest("quy hoạchhh") is None, "sai hai chữ mà không có ngữ cảnh thì không đoán"
    assert engine.suggest("kiemr") == "kiem", "gõ không dấu thì gợi ý cũng không dấu"
    assert engine.suggest("phòng đọc") is None
    assert engine.suggest("phòng họp") is None, "từ đúng mà kho chưa có thì để yên"
    assert engine.suggest("quy chế phòng ngừa") is None
    assert engine.suggest("phòng đcọ") == "phòng đọc"
    assert engine.suggest("quy hạoch") == "quy hoạch", "đảo hai chữ kề nhau là một lần gõ nhầm"


def test_queries_with_operators_get_no_suggestion(suggesting: SearchEngine) -> None:
    assert suggesting.suggest("trường đại hocj") == "trường đại học"
    for query in ("trường AND hocj", "hocj~1", "NOT hocj", "tr* hocj"):
        assert suggesting.suggest(query) is None


@given(st.lists(st.lists(st.sampled_from("abc"), max_size=6).map(" ".join), min_size=1, max_size=12),
       st.lists(st.sampled_from("abc"), min_size=2, max_size=3), st.integers(1, 12), st.integers(1, 5))  # fmt: skip
def test_counting_a_phrase_may_stop_early_but_never_lies(
    texts: list[str], words: list[str], enough: int, chunk: int
) -> None:
    engine = make_engine(dict(enumerate(texts)), chunk)
    if len(texts) > 2:
        engine.index.delete(1, texts[1])
    phrase = Phrase(tuple(words))
    resolver = Resolver(engine.index.snapshot, engine.fuzzy)
    exact, count = resolver.docs(phrase).size, resolver.count_phrase(phrase, enough)
    assert count == exact or enough <= count <= exact


def test_suggestions_keep_accents_when_folding_is_off() -> None:
    """Tắt tìm không dấu thì "chien tranh" không ra kết quả nào, nên gợi ý phải là chữ có dấu."""
    engine = make_engine(dict(enumerate(["chiến tranh thế giới"] * 40)))
    assert engine.suggest("chien tranh the gioi", Options(fold=False)) == "chiến tranh thế giới"
    assert engine.suggest("chien tranh the gioi") is None


def test_typing_without_an_input_method_needs_more_than_a_coincidence() -> None:
    engine = make_engine({1: "bốt điện thoại", 2: "mã nguồn", 3: "bà trưng"})
    assert engine.suggest("boots ddieenj thoaij") == "bốt điện thoại"
    assert engine.suggest("boots phone") is None, "một chữ tình cờ khớp quy tắc gõ thì chưa đủ"
    assert engine.suggest("hai baf trwng") == "hai bà trưng"
    assert engine.suggest("quyeenr maxx nguoonf") == "quyển mã nguồn", "đã chắc là quên bật bộ gõ thì sửa cả câu"
    assert engine.suggest("boots") == "bốt"
    assert engine.suggest("boots nam") is None
    engine.index.add_many((doc, "boots") for doc in range(4, 6))
    assert engine.suggest("boots") is None, "kho có sẵn chữ này thì đó không phải lỗi gõ"


def test_a_typed_tone_key_is_taken_at_its_word() -> None:
    """Quên bật bộ gõ mà đã gõ phím dấu thanh thì giữ đúng dấu ấy; chữ chưa có dấu thanh thì có thể là sót phím."""
    engine = make_engine(dict(enumerate(["quân pháp"] * 40 + ["quận một"] * 40)))
    assert engine.suggest("quaanj phaps") == "quận pháp"
    assert engine.suggest("quaan mootj") == "quận một"
    assert engine.suggest("quân một") == "quận một", "bộ gõ đang bật thì sai dấu thanh vẫn được sửa"


def overloads() -> dict[str, set[str]]:
    """Các hạt nhân đã nạp, theo từng kiểu tham số."""
    found = {}
    for module in pkgutil.iter_modules(visearch.core.__path__):
        members = vars(importlib.import_module(f"visearch.core.{module.name}"))
        for name, value in members.items():
            if hasattr(value, "overloads"):
                found[f"{module.name}.{name}"] = {str(signature) for signature in value.overloads}
    return found


@pytest.mark.skipif(not JIT_ENABLED, reason="chỉ có nghĩa khi Numba biên dịch")
def test_first_queries_do_not_wait_for_the_compiler() -> None:
    """Sau ``compile_kernels`` không truy vấn nào phải nạp thêm mã máy."""
    compile_kernels()
    before = overloads()
    engine = big_engine()
    engine.index.delete(7, "của hòa bình")
    engine.warm_up()
    for text in (
        "cua hoc",
        "học AND của",
        "(học OR hoa OR và) AND NOT bình",
        '"của học" OR toán~1',
        "NOT của",
        '"*a h*c" OR *o*',
    ):
        for delta in (0, 1, 2):
            result = engine.search(text, options=Options(delta=delta))
            engine.explain(result)
            engine.hits(result, result.docs)
    engine.suggest("cuả hocj")
    engine.index.compact()
    assert overloads() == before


def test_compile_kernels_leaves_no_trace() -> None:
    engine = SearchEngine(Index())
    compile_kernels()
    assert engine.index.snapshot.n_docs == 0


def test_tree_nodes_are_hashable_and_comparable() -> None:
    tree: Node = Or((And((Term("a"), Not(Term("b")))), Phrase(("c", "d"))))
    assert tree in {tree}
    model: Model = "bm25"
    assert Options().model == model
