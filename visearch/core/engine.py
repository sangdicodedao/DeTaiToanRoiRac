"""Mặt tiền của thư viện lõi: tìm Boole, tìm xếp hạng, giải thích điểm, gợi ý chính tả."""

from __future__ import annotations

from collections.abc import Iterable
from contextlib import suppress
from dataclasses import dataclass, field
from itertools import pairwise
from time import perf_counter
from typing import Any, Literal

import numpy as np

from .bitset import union_many
from .evaluator import Trace, evaluate
from .index import Index, Snapshot
from .optimizer import Plan, optimize
from .query import Node, Phrase, QueryError, Term, has_operators, has_phrase, parse, positive_leaves
from .ranking import Model, Unit, best_first, doc_lengths, idf, score_all, score_parts, tf_matrix
from .resolver import FuzzyIndex, Memo, Resolver, Variant, intersect_all
from .setops import GALLOP_RATIO, intersect
from .snippet import Hit
from .textproc import canonical, decode_keys, has_tone, is_syllable, query_words, strip_diacritics, tokenize
from .titles import TitleBonus, same_name, top_k_with_bonus
from .vbyte import decode_numbers, encode_numbers

Mode = Literal["auto", "ranked", "boolean"]
MAX_RANKED_TERMS = 64  # đủ để dán cả một câu dài vào ô tìm kiếm
# Gợi ý chính tả; các ngưỡng được chọn và kiểm lại bằng experiments/run_suggest.py
ENOUGH_EVIDENCE = 30  # từ đứng cạnh hàng xóm trong từng này tài liệu thì coi là gõ đúng
MIN_SUGGESTED_DF = 20
MIN_RATIO = {0.5: 30, 1.0: 300}  # biến thể càng xa càng cần bằng chứng mạnh
MAX_CANDIDATES = 6


@dataclass(frozen=True)
class Options:
    """Tùy chọn chung của mọi cách tìm.

    * ``fold``: khớp bỏ dấu, chỉ có tác dụng với truy vấn gõ hoàn toàn không dấu. Người đã gõ dấu thì
      "an" trong "an toàn" đúng là "an", không phải "ăn" hay "án".
    * ``delta``: bán kính lỗi chính tả của những từ không ghi mức riêng. Tìm Boole nhận mọi từ trong bán kính;
      tìm xếp hạng chỉ dùng ``MAX_RANKED_VARIANTS`` từ gần nhất.
    * ``titles``: cộng điểm cho bài có tên thỏa truy vấn.
    """

    fold: bool = True
    delta: int = 0
    model: Model = "bm25"
    titles: bool = True


@dataclass
class Result:
    mode: Literal["ranked", "boolean"]
    docs: list[int]  # một trang kết quả, đúng thứ tự hiển thị
    scores: list[float]
    total: int | None  # số tài liệu khớp; None với tìm xếp hạng (WAND không đếm)
    leaves: list[Term | Phrase]  # các lá dùng để tính điểm và tô sáng
    resolver: Resolver
    options: Options
    bonus: TitleBonus
    millis: float
    scored: int = 0  # số tài liệu WAND phải chấm trọn vẹn
    postings: int = 0  # tổng độ dài các danh sách tham gia
    query: Node | None = None
    plan: Plan | None = None
    trace: Trace | None = None
    units: list[Unit] = field(default_factory=list)


class SearchEngine:
    """Tìm trên toàn văn; tên bài có thêm một chỉ mục riêng để bài đúng tên đứng trước."""

    resolver = Resolver

    def __init__(self, index: Index | None = None, titles: Index | None = None) -> None:
        self.index = index or Index()
        self.titles = titles or Index()
        self.fuzzy = FuzzyIndex()
        self._shared: dict[str, tuple[int, Memo]] = {}  # tên chỉ mục -> (phiên bản, kết quả nhớ sẵn)

    # ---- tìm kiếm ----------------------------------------------------------------------

    def search(
        self, text: str, k: int = 10, offset: int = 0, mode: Mode = "auto", options: Options | None = None
    ) -> Result:
        """Tìm theo chế độ yêu cầu; ``auto`` chọn Boole khi truy vấn có toán tử hoặc cụm từ trong ngoặc kép."""
        options = options or Options()
        if mode == "boolean" or (mode == "auto" and has_operators(text)):
            return self.boolean(text, k, offset, options)
        if mode == "auto" and has_phrase(text):
            with suppress(QueryError):  # câu thường có dấu ngoặc lẻ thì không phải lỗi của người gõ
                return self.boolean(text, k, offset, options)
        return self.ranked(text, k, offset, options)

    def ranked(self, text: str, k: int, offset: int = 0, options: Options | None = None) -> Result:
        """Top-k của truy vấn coi như tập từ; dùng WAND."""
        options = options or Options()
        started = perf_counter()
        typed = query_words(text)
        words = list(dict.fromkeys(typed))
        if not words:
            raise QueryError("Hãy nhập ít nhất một từ.", 0)
        if len(words) > MAX_RANKED_TERMS:
            raise QueryError(f"Truy vấn có quá {MAX_RANKED_TERMS} từ khác nhau.", 0)
        resolver = self._resolver(options, words, ranked=True)
        leaves: list[Term | Phrase] = [Term(word) for word in words]
        units = [resolver.unit(leaf) for leaf in leaves]
        bonus = self._bonus(options, typed, leaves, None, resolver.snapshot)
        top = top_k_with_bonus(resolver.snapshot, units, offset + k, options.model, bonus)
        return Result(
            mode="ranked",
            docs=top.docs[offset:].tolist(),
            scores=top.scores[offset:].tolist(),
            total=None,
            leaves=leaves,
            resolver=resolver,
            options=options,
            bonus=bonus,
            millis=(perf_counter() - started) * 1000,
            scored=top.scored,
            postings=_postings(units),
            units=units,
        )

    def boolean(self, text: str, k: int, offset: int = 0, options: Options | None = None) -> Result:
        """Mọi tài liệu thỏa truy vấn Boole; trang kết quả xếp theo điểm của các lá dương."""
        options = options or Options()
        started = perf_counter()
        query = parse(text)
        words = query_words(text)
        resolver = self._resolver(options, words)
        plan = optimize(query, resolver.size_bound)
        docs, trace = evaluate(plan, resolver)
        leaves = positive_leaves(query)
        units = [resolver.unit(leaf) for leaf in leaves]
        scores = score_all(resolver.snapshot, units, docs, options.model)
        bonus = self._bonus(options, words, leaves, query, resolver.snapshot)
        bonus.add_to(scores, docs)
        order = best_first(docs, scores, offset + k)[offset:]
        return Result(
            mode="boolean",
            docs=docs[order].tolist(),
            scores=scores[order].tolist(),
            total=int(docs.size),
            leaves=leaves,
            resolver=resolver,
            options=options,
            bonus=bonus,
            millis=(perf_counter() - started) * 1000,
            scored=int(docs.size),
            postings=_postings(units),
            query=query,
            plan=plan,
            trace=trace,
            units=units,
        )

    def match(self, text: str, options: Options | None = None) -> np.ndarray:
        """Chỉ tập kết quả của truy vấn Boole (không tính điểm)."""
        resolver = self._resolver(options or Options(), query_words(text))
        return evaluate(optimize(parse(text), resolver.size_bound), resolver)[0]

    def _resolver(self, options: Options, words: Iterable[str], titles: bool = False, ranked: bool = False) -> Resolver:
        name, index = ("tên bài", self.titles) if titles else ("toàn văn", self.index)
        snapshot = index.snapshot
        version, shared = self._shared.get(name, (-1, None))
        if shared is None or version != snapshot.version:
            shared = Memo()
            self._shared[name] = (snapshot.version, shared)
        fold = options.fold and _unaccented(words)
        return self.resolver(snapshot, self.fuzzy, fold, options.delta, shared, ranked)

    def forget(self) -> None:
        """Bỏ mọi kết quả nhớ sẵn, để thí nghiệm đo được thời gian của lần tìm đầu."""
        self._shared = {}
        self.fuzzy.forget()

    def _bonus(
        self, options: Options, words: list[str], leaves: list[Term | Phrase], query: Node | None, body: Snapshot
    ) -> TitleBonus:
        """Điểm thưởng của các bài trong ``body`` có tên thỏa truy vấn.

        ``words`` là các từ người dùng gõ, theo thứ tự gõ; ``query`` là None với tìm xếp hạng.
        """
        docs = np.empty(0, dtype=np.int32)
        resolver = self._resolver(options, words, titles=True, ranked=query is None)
        if options.titles and leaves:
            if query is None:
                docs = intersect_all([resolver.docs(leaf) for leaf in leaves])
            else:
                docs, _ = evaluate(optimize(query, resolver.size_bound), resolver)
            docs = body.alive(docs)
        if not docs.size:
            return TitleBonus(docs, np.zeros((len(leaves), 0)))
        units = [resolver.unit(leaf) for leaf in leaves]
        parts = score_parts(resolver.snapshot, units, docs, options.model)
        same = same_name(resolver, words if query is None else [w for leaf in leaves for w in leaf.words], docs)
        return TitleBonus(docs, parts * (1 + same), frozenset(docs[same].tolist()))

    def matched(self, result: Result) -> int:
        """Số tài liệu có ít nhất một từ của truy vấn: con số WAND phải xét nếu không cắt tỉa."""
        if result.total is not None:
            return result.total
        lists = [result.resolver.docs(leaf) for leaf in result.leaves]
        return int(union_many(lists, result.resolver.snapshot.universe).size)

    # ---- giải thích --------------------------------------------------------------------

    def explain(self, result: Result) -> list[list[dict[str, float | int | str]]]:
        """Với mỗi tài liệu trong trang kết quả: đóng góp của từng đơn vị tính điểm."""
        model, snapshot = result.options.model, result.resolver.snapshot
        order = np.argsort(np.array(result.docs, dtype=np.int32))
        docs = np.array(result.docs, dtype=np.int32)[order]
        tf, lengths = tf_matrix(snapshot, result.units, docs), doc_lengths(snapshot, docs)
        in_text = score_parts(snapshot, result.units, docs, model)
        in_title = result.bonus.of(docs)
        rows: list[list[dict[str, float | int | str]]] = [[] for _ in result.docs]
        for column, position in enumerate(order.tolist()):
            rows[position] = [
                {
                    "label": unit.label,
                    "tf": float(tf[r, column]),
                    "df": unit.df,
                    "idf": idf(model, snapshot.n_docs, unit.df),
                    "length": int(lengths[column]),
                    "score": float(in_text[r, column]),
                    "title_score": float(in_title[r, column]),
                }
                for r, unit in enumerate(result.units)
            ]
        return rows

    def hits(self, result: Result, docs: Iterable[int]) -> dict[int, list[Hit]]:
        """Chỗ khớp của từng từ khóa trong các tài liệu ``docs``, đọc từ chỉ mục vị trí."""
        found: dict[int, list[Hit]] = {doc: [] for doc in sorted(docs)}
        wanted = np.array(list(found), dtype=np.int32)
        for number, leaf in enumerate(result.leaves):
            for inside, positions in result.resolver.places(leaf, wanted):
                for doc, position in zip(inside.tolist(), positions.tolist(), strict=True):
                    found[doc].append(Hit(position, len(leaf.words), number))
        return found

    def suggest(self, text: str, options: Options | None = None) -> str | None:
        """Câu "Có phải bạn muốn tìm", hoặc None nếu các từ đã ổn hay truy vấn viết bằng AND, OR, NOT, ~.

        Mỗi từ chỉ được thay bằng biến thể sai một chữ. Bằng chứng cho một từ là số tài liệu có từ đó đứng cạnh
        các âm tiết bên cạnh trong truy vấn.

        * Từ không có trong kho chưa chắc là gõ sai: kho nhỏ thiếu rất nhiều từ đúng. Âm tiết tiếng Việt hợp lệ
          chỉ bị thay khi biến thể đã đứng cạnh các từ kia trong ít nhất hai tài liệu; chữ lạ không dấu có thể là
          tên nước ngoài nên cũng phải có bằng chứng; còn chữ có dấu mà không thành âm tiết thì chắc chắn là lỗi.
        * Từ có trong kho vẫn có thể là lỗi: kho thật cũng gõ sai, và sai dấu tiếng Việt thường cho ra
          một từ có nghĩa khác ("chiên tranh"). Nó chỉ bị thay khi biến thể hơn hẳn ``MIN_RATIO`` lần.

        Câu được sửa hết lượt này tới lượt khác cho tới khi đứng yên, nên "dicj" sai hai chỗ vẫn ra "dịch". Vòng lặp
        dừng được: mỗi lần thay thì hoặc bớt một từ không có trong kho, hoặc tổng bằng chứng của cả câu tăng lên.
        """
        if has_operators(text):
            return None
        options = options or Options()
        words = original = tokenize(text)
        doubtful = list(range(len(words)))
        if _unaccented(original) and (meant := self._without_ime(original)):
            # Đã gõ phím dấu thanh ("quaanj") thì đúng là "quận"; chữ chưa có dấu thanh thì có thể đã gõ sót phím.
            words, doubtful = meant, [i for i, word in enumerate(meant) if not has_tone(word)]
        earlier: list[str] = []
        while words != earlier:
            earlier, words = words, self._corrected(words, doubtful, options)
        return " ".join(words) if words != original else None

    def _corrected(self, words: list[str], doubtful: list[int], options: Options) -> list[str]:
        """Câu sau một lượt sửa các chữ ở những chỗ ``doubtful``, từ trái sang phải."""
        resolver = self._resolver(Options(fold=options.fold), words)
        fixed = list(words)
        for i in doubtful:
            fixed[i] = self._correct(fixed, i, resolver)
        # Gõ không dấu đã tìm cả từ có dấu, nên gợi ý cũng không dấu.
        return [strip_diacritics(word) for word in fixed] if resolver.fold else fixed

    def _correct(self, words: list[str], i: int, resolver: Resolver) -> str:
        word = words[i]
        if any(char.isdigit() for char in word):
            return word
        before, after = words[max(0, i - 1) : i], words[i + 1 : i + 2]

        def evidence(text: str, df: int, enough: int = self.index.snapshot.n_docs) -> int:
            """Số tài liệu có ``text`` đứng cạnh các từ bên cạnh; đủ ``enough`` thì không đếm thêm."""
            if not before and not after:
                return df
            count = 0
            for pair in [Phrase((w, text)) for w in before] + [Phrase((text, w)) for w in after]:
                if count < enough:
                    count += resolver.count_phrase(pair, enough - count)
            return count

        own_df = sum(v.df for v in resolver.variants(Term(word)))
        own = evidence(word, own_df, ENOUGH_EVIDENCE)
        if own >= ENOUGH_EVIDENCE:
            return word
        candidates = [v for v in _one_slip_away(word, resolver) if v.df >= (MIN_SUGGESTED_DF if own_df else 1)]
        candidates.sort(key=lambda v: v.df / MIN_RATIO[v.distance], reverse=True)
        weighed = [(evidence(v.text, v.df), v) for v in candidates[:MAX_CANDIDATES]]
        if not weighed:
            return word
        # Bằng nhau thì lấy từ phổ biến hơn, vì danh sách đã xếp theo độ phổ biến.
        found, best = max(weighed, key=lambda pair: pair[0] / MIN_RATIO[pair[1].distance])
        if own_df:
            wrong = found >= (own + 1) * MIN_RATIO[best.distance]
        elif is_syllable(word):
            wrong = found >= (2 if before or after else ENOUGH_EVIDENCE)
        else:
            wrong = found > 0 or not _unaccented([word])
        return best.text if wrong else word

    def _without_ime(self, words: list[str]) -> list[str] | None:
        """Câu người dùng định viết khi quên bật bộ gõ ("truowngf ddaij hocj"), hoặc None nếu không phải.

        Một chữ khớp quy tắc gõ có thể chỉ là tình cờ ("boots" thành "bốt"), nên phải có hai chữ như vậy ứng với từ
        có trong kho, hoặc chữ đó từng đứng cạnh một từ bên cạnh, hoặc truy vấn chỉ có một từ.
        """
        df = self.index.snapshot.df
        meant, sure = [], []
        for i, word in enumerate(words):
            best = max(decode_keys(word), key=df, default=word)
            if df(best) > MIN_RATIO[0.5] * df(word):
                sure.append(i)
            elif df(word):  # kho có sẵn chữ này
                best = word
            meant.append(best)
        if len(sure) == 1 and len(words) > 1:
            resolver = self._resolver(Options(fold=False), meant)
            pairs = [Phrase((a, b)) for a, b in pairwise(meant)][max(0, sure[0] - 1) : sure[0] + 1]
            if not any(resolver.docs(pair).size for pair in pairs):
                return None
        return meant if sure else None

    def expansions(self, result: Result) -> list[dict[str, Any]]:
        """Các từ được mở rộng thành nhiều biến thể, để giao diện nói rõ đã tìm những gì."""
        rows: dict[str, dict[str, Any]] = {}
        for leaf in result.leaves:
            for word, group in zip(leaf.words, result.resolver.groups(leaf), strict=True):
                if [v.text for v in group] != [word]:
                    shown = [{"text": v.text, "distance": v.distance, "df": v.df} for v in group[:12]]
                    rows[word] = {"term": word, "count": len(group), "variants": shown}
        return list(rows.values())

    def warm_up(self) -> None:
        """Dựng trước các cấu trúc tính lười để truy vấn đầu không chờ."""
        for snapshot in (self.index.snapshot, self.titles.snapshot):
            for segment in snapshot.segments:
                segment.warm_up()
            self.fuzzy.sync(snapshot)


def compile_kernels() -> None:
    """Chạy mọi hạt nhân một lần trên một kho tí hon để Numba nạp (hoặc biên dịch) mã máy trước.

    Kho thử có tài liệu hiếm, tài liệu đã xóa và biến thể dấu để đi qua mọi nhánh chọn thuật toán;
    ``tests/test_engine.py`` kiểm tra rằng truy vấn sau đó không phải nạp thêm hạt nhân nào.
    """
    probe = SearchEngine()
    common, rare = "học toán rời rạc", "đại học hà nội, hóa học, hoc hành"
    for index in (probe.index, probe.titles):
        index.add_many((i, common if i % 20 else rare) for i in range(40))
        index.delete(1, common)
    for query in (
        "hoc hanh",
        "hocc~1",
        "nội AND học",
        "rời OR rạc",
        '"đại học" AND (học~1 OR toan)',
        "(toán OR rời OR nội) AND NOT đại",
        "NOT toán",
        "*o*",
    ):
        result = probe.search(query)
        probe.explain(result)
        probe.hits(result, result.docs)
    probe.ranked("toán học", 10, options=Options(model="tfidf"))
    probe.index.compact()
    few, many = np.arange(1, dtype=np.int32), np.arange(GALLOP_RATIO, dtype=np.int32)
    intersect(few, many)
    for dtype in (np.int32, np.int64):  # hai kiểu dãy số được lưu trong tệp chỉ mục
        decode_numbers(encode_numbers(np.arange(3, dtype=dtype)), 3)


def _unaccented(words: Iterable[str]) -> bool:
    return all(strip_diacritics(word) == word for word in words)


def _one_slip_away(word: str, resolver: Resolver) -> list[Variant]:
    """Các từ trong kho chỉ cách ``word`` một lần gõ nhầm.

    Đó là sai, thiếu hoặc thừa một chữ; đảo hai chữ kề nhau; quên dấu; bộ gõ bỏ sót phím dấu ("hocj").
    """
    found = {v.text: v for v in resolver.variants(Term(word, 1)) if v.distance > 0}
    for i in range(len(word) - 1):
        swapped = canonical(word[:i] + word[i + 1] + word[i] + word[i + 2 :])
        if swapped != word:
            found |= {v.text: v._replace(distance=1.0) for v in resolver.variants(Term(swapped, 0))}
    accented = decode_keys(word)
    if not resolver.fold and _unaccented([word]):
        accented += resolver.snapshot.fold_variants(word)
    for text in accented:
        if (df := resolver.snapshot.df(text)) and text != word:
            found[text] = Variant(text, 0.5, df)
    return list(found.values())


def _postings(units: list[Unit]) -> int:
    return sum(block.df for unit in units for block in unit.blocks if block is not None)
