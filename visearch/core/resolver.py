"""Từ lá của truy vấn tới tập tài liệu và đơn vị tính điểm.

Một lá không nhất thiết ứng với đúng một từ của từ điển T. Nó ứng với một tập biến thể:

* tìm không dấu: "truong" gồm mọi t' trong T mà bỏ dấu t' được "truong";
* tìm chịu lỗi:  {t' trong T : ed(t, t') <= delta}; khi t không có dấu, khoảng cách được đo
  tới dạng bỏ dấu của t';
* mẫu có dấu *:  "th*ng" gồm mọi t' trong T bắt đầu bằng "th" và kết thúc bằng "ng".

Kết quả của lá là hợp các I(t') trên tập biến thể.
"""

from __future__ import annotations

import threading
from collections.abc import Callable, Hashable, Iterator
from itertools import groupby
from operator import attrgetter
from typing import Any, NamedTuple

import numpy as np

from .bitset import keep_members
from .fm_index import ANY, TooBroad
from .fuzzy import BKTree
from .index import Snapshot
from .query import Phrase, QueryError, Term
from .ranking import Unit
from .segment import Block, Segment
from .setops import intersect
from .textproc import strip_diacritics

# Một lần xuất hiện của biến thể ở khoảng cách d được tính bằng 4^(-d) lần của từ gõ đúng. Tần suất
# nhân sẵn 16 để vẫn là số nguyên: d = 0; 0,5; 1; 1,5; 2 có hệ số 16; 8; 4; 2; 1.
VARIANT_SCALE = 16
MAX_RANKED_VARIANTS = 64  # số biến thể gần nhất được dùng khi tính điểm
MAX_FUZZY_LENGTH = 64  # từ dài hơn (dữ liệu nhị phân, chuỗi mã hóa) không được đưa vào cây BK
VARIANT_BYTES = 128  # ước lượng bộ nhớ của một biến thể
MAX_MEMO_BYTES = 64 << 20  # trần của mỗi bộ nhớ đệm


class Variant(NamedTuple):
    text: str
    distance: float
    df: int


class Memo:
    """Kết quả trung gian dùng lại giữa các truy vấn. Vượt trần bộ nhớ thì quên hết rồi nhớ lại từ đầu."""

    def __init__(self, capacity: int = MAX_MEMO_BYTES) -> None:
        self.used = 0
        self._capacity = capacity
        self._values: dict[Hashable, Any] = {}

    def get[T](self, key: Hashable, make: Callable[[], T], size: Callable[[T], int]) -> T:
        """Giá trị của ``key``, tính bằng ``make`` nếu chưa nhớ; ``size`` cho biết nó chiếm bao nhiêu byte."""
        found: T | None = self._values.get(key)
        if found is None:
            found = make()
            cost = VARIANT_BYTES + size(found)
            if self.used + cost > self._capacity:
                self._values, self.used = {}, 0
            self._values[key] = found
            self.used += cost
        return found


def _variant_bytes(found: dict[str, float] | list[Variant]) -> int:
    return VARIANT_BYTES * len(found)


def _unit_bytes(unit: Unit) -> int:
    """Danh sách tạm chiếm bộ nhớ riêng; danh sách của một từ (tid >= 0) chỉ là lát cắt của đoạn."""
    return sum(block.words.nbytes for block in unit.blocks if block is not None and block.tid < 0)


class FuzzyIndex:
    """Hai cây BK, một cho T và một cho các dạng bỏ dấu, nối dài dần theo từ điển."""

    def __init__(self) -> None:
        self.exact = BKTree()
        self.folded = BKTree()
        self._seen: set[int] = set()
        self._lock = threading.Lock()
        self._near = Memo()

    def sync(self, snapshot: Snapshot) -> None:
        """Nạp từ của các đoạn mới. Từ không còn tài liệu nào bị loại khi tra (df = 0).

        Tính khoảng cách tốn O(|a||b|), nên một chuỗi liền vài vạn ký tự đủ làm cả cây đứng lại. Chuỗi như thế
        không phải từ ai gõ nhầm: nó không vào cây, và chỉ tìm được bằng cách gõ đúng nguyên văn.
        """
        if all(segment.uid in self._seen for segment in snapshot.segments):
            return
        with self._lock:
            fresh = [segment for segment in snapshot.segments if segment.uid not in self._seen]
            for segment in fresh:
                terms = [term for term in segment.terms if len(term) <= MAX_FUZZY_LENGTH]
                self.exact.extend(terms)
                self.folded.extend(map(strip_diacritics, terms))
            self.forget()  # trước khi đánh dấu đã nạp, để không luồng nào đọc phải kết quả cũ
            self._seen.update(segment.uid for segment in fresh)

    def forget(self) -> None:
        self._near = Memo()

    def near(self, word: str, delta: int, unaccented: bool) -> dict[str, float]:
        """{từ: khoảng cách} trong bán kính delta; nhớ lại vì toàn văn và tên bài cùng hỏi một từ."""
        tree = self.folded if unaccented else self.exact
        return self._near.get((word, delta, unaccented), lambda: dict(tree.search(word, delta)[0]), _variant_bytes)


class Matches(NamedTuple):
    """Các chỗ khớp một cụm từ trong một đoạn."""

    docs: np.ndarray  # tài liệu có cụm từ, tăng ngặt
    counts: np.ndarray  # số lần xuất hiện trong từng tài liệu
    starts: np.ndarray  # địa chỉ âm tiết đầu của từng lần, tăng ngặt


class Resolver:
    """Tra lá trên một ảnh chụp cố định của chỉ mục."""

    def __init__(
        self,
        snapshot: Snapshot,
        fuzzy: FuzzyIndex,
        fold: bool = True,
        delta: int = 0,
        shared: Memo | None = None,
        ranked: bool = False,
    ) -> None:
        self.snapshot = snapshot
        self.fuzzy = fuzzy
        self.fold = fold
        self.delta = delta
        self.ranked = ranked  # tìm xếp hạng chỉ dùng các biến thể gần nhất, tìm Boole dùng tất cả
        self._shared = shared if shared is not None else Memo()  # dùng chung giữa các truy vấn
        self._found: dict[tuple[str, int], list[Variant]] = {}
        self._docs: dict[Term | Phrase, np.ndarray] = {}
        self._phrases: dict[Phrase, list[Matches]] = {}

    # ---- biến thể ----------------------------------------------------------------------

    def variants(self, term: Term) -> list[Variant]:
        """Các biến thể có trong T, gần nhất trước, cùng khoảng cách thì từ phổ biến trước."""
        return self._nearest(term) if self.ranked else self._variants(term.text, self._radius(term))

    def _radius(self, term: Term) -> int:
        if ANY in term.text:
            return 0
        return self.delta if term.delta is None else term.delta

    def _nearest(self, term: Term) -> list[Variant]:
        """``MAX_RANKED_VARIANTS`` biến thể gần nhất, hoặc mọi từ khớp mẫu, vì với mẫu thì không từ nào gần hơn từ nào.

        Bán kính 1 đã đủ chừng ấy thì khỏi tra bán kính 2: biến thể được xếp theo khoảng cách trước tiên, nên các
        biến thể trong bán kính 1 luôn đứng đầu danh sách.
        """
        if ANY in term.text:
            return self._variants(term.text, 0)
        radius = self._radius(term)
        for smaller in range(1, radius):
            found = self._variants(term.text, smaller)
            if len(found) >= MAX_RANKED_VARIANTS:
                return found[:MAX_RANKED_VARIANTS]
        return self._variants(term.text, radius)[:MAX_RANKED_VARIANTS]

    def groups(self, leaf: Term | Phrase) -> list[list[Variant]]:
        """Tập biến thể tại từng vị trí của lá.

        Cụm từ trong ngoặc kép là khớp chính xác: chỉ bỏ qua dấu nếu được phép, không chịu lỗi.
        """
        if isinstance(leaf, Phrase):
            return [self._variants(word, 0) for word in leaf.words]
        return [self.variants(leaf)]

    def _variants(self, word: str, delta: int) -> list[Variant]:
        """Tra qua hai lớp nhớ: của riêng truy vấn này, không bị quên giữa chừng, rồi tới lớp dùng chung."""
        if (word, delta) not in self._found:
            key = ("biến thể", word, delta, self.fold)
            self._found[word, delta] = self._shared.get(key, lambda: self._find_variants(word, delta), _variant_bytes)
        return self._found[word, delta]

    def _find_variants(self, word: str, delta: int) -> list[Variant]:
        unaccented = self.fold and strip_diacritics(word) == word
        distances = {word: 0.0}
        if ANY in word:
            try:
                distances = dict.fromkeys(self.snapshot.matching(word, unaccented), 0.0)
            except TooBroad:
                raise QueryError(f"“{word}” khớp quá nhiều từ. Hãy gõ thêm vài chữ.") from None
        elif delta:
            self.fuzzy.sync(self.snapshot)
            distances |= self.fuzzy.near(word, delta, unaccented)
        if unaccented and ANY not in word:
            for bare, distance in list(distances.items()):
                for accented in self.snapshot.fold_variants(bare):
                    distances[accented] = distance
        found = [
            Variant(text, distance, df) for text, distance in distances.items() if (df := self.snapshot.df(text)) > 0
        ]
        found.sort(key=lambda v: (v.distance, -v.df, v.text))
        return found

    def single(self, leaf: Term | Phrase) -> str | None:
        """Từ duy nhất ứng với lá, nếu có: khi đó được giao trực tiếp trên danh sách nén."""
        if isinstance(leaf, Phrase):
            return None
        variants = self.variants(leaf)
        return variants[0].text if len(variants) == 1 else None

    # ---- tập tài liệu ------------------------------------------------------------------

    def size_bound(self, leaf: Term | Phrase) -> int:
        """Cận trên của |[[lá]]| tính từ df, không cần đọc danh sách nào."""
        return min(self.snapshot.n_docs, *(sum(v.df for v in group) for group in self.groups(leaf)))

    def docs(self, leaf: Term | Phrase) -> np.ndarray:
        """[[lá]] dưới dạng danh sách tăng ngặt."""
        cached = self._docs.get(leaf)
        if cached is None:
            if isinstance(leaf, Phrase):
                parts = [found.docs for found in self.phrase_matches(leaf)]
                cached = np.concatenate(parts) if parts else np.empty(0, dtype=np.int32)
            else:
                cached = self.snapshot.docs_of_any([v.text for v in self.variants(leaf)])
            self._docs[leaf] = cached
        return cached

    def phrase_matches(self, phrase: Phrase) -> list[Matches]:
        """Chỗ khớp cụm từ trong từng đoạn."""
        cached = self._phrases.get(phrase)
        if cached is None:
            cached = [self._phrase_in(segment, phrase) for segment in self.snapshot.segments]
            self._phrases[phrase] = cached
        return cached

    def _phrase_in(self, segment: Segment, phrase: Phrase, docs: np.ndarray | None = None) -> Matches:
        """Cụm từ t_0 t_1 ... t_m là giao các danh sách địa chỉ đã tịnh tiến: A_i - i (Mệnh đề 2.2).

        Có ``docs`` thì chỉ tìm trong các tài liệu ấy.
        """
        nothing = np.empty(0, dtype=np.int32)
        tids = self._phrase_tids(segment, phrase)
        if docs is None:
            docs = self._holding_all(segment, tids)
        # Đọc vị trí của âm tiết hiếm trước; sau mỗi bước chỉ giữ tài liệu còn khả năng khớp.
        rarest_first = sorted(range(len(tids)), key=lambda i: sum(segment.cf[tid] for tid in tids[i]))
        starts: np.ndarray | None = None
        counts = nothing
        for i in rarest_first:
            if not docs.size:
                return Matches(nothing, nothing, nothing)
            addresses = segment.addresses(tids[i], docs)
            shifted = addresses[np.searchsorted(addresses, i) :] - np.int32(i)  # cụm từ không bắt đầu trước địa chỉ 0
            starts = shifted if starts is None else intersect(starts, shifted)[0]
            docs, counts = segment.docs_at(starts)
        return Matches(docs, counts, nothing if starts is None else starts)

    def _phrase_tids(self, segment: Segment, phrase: Phrase) -> list[list[int]]:
        """Số hiệu trong đoạn của các biến thể tại từng vị trí của cụm từ."""
        held = segment.vocab.get
        return [[tid for v in group if (tid := held(v.text)) is not None] for group in self.groups(phrase)]

    def _holding_all(self, segment: Segment, tids: list[list[int]]) -> np.ndarray:
        """Tài liệu còn sống có đủ mọi âm tiết của cụm từ, chưa xét chúng có đứng liền nhau hay không."""
        if not all(tids):
            return np.empty(0, dtype=np.int32)
        docs = intersect_all([segment.docs_of_any(group) for group in tids])
        return keep_members(docs, self.snapshot.live.words) if self.snapshot.has_deleted else docs

    def count_phrase(self, phrase: Phrase, enough: int) -> int:
        """Số tài liệu chứa cụm từ; đếm được ít nhất ``enough`` thì dừng luôn.

        Cụm từ thông dụng chỉ phải đọc vị trí trong vài trăm tài liệu đầu thay vì trong hàng chục nghìn.
        """
        count, step = 0, 8 * enough
        for segment in self.snapshot.segments:
            docs = self._holding_all(segment, self._phrase_tids(segment, phrase))
            while docs.size and count < enough:
                count += self._phrase_in(segment, phrase, docs[:step]).docs.size
                docs, step = docs[step:], 4 * step
        return count

    def places(self, leaf: Term | Phrase, docs: np.ndarray) -> Iterator[tuple[np.ndarray, np.ndarray]]:
        """Các cặp mảng (docID, số thứ tự âm tiết) của những chỗ lá khớp trong ``docs`` (docID tăng ngặt).

        Với một từ, mỗi tài liệu chỉ lấy các biến thể gần nhất mà nó chứa: đã có "hà" thì không lấy thêm "và",
        dù "và" cũng nằm trong bán kính lỗi của "hà".
        """
        for segment in self.snapshot.segments:
            low, high = np.searchsorted(docs, (segment.base, segment.base + segment.span))
            wanted = docs[low:high]
            if not wanted.size:
                continue
            if isinstance(leaf, Phrase):
                yield segment.locate(self._phrase_in(segment, leaf, wanted).starts)
                continue
            for _, group in groupby(self.variants(leaf), key=attrgetter("distance")):
                tids = [segment.vocab[v.text] for v in group if v.text in segment.vocab]
                if tids and wanted.size:
                    found, positions = segment.locate(segment.addresses(tids, wanted))
                    wanted = np.setdiff1d(wanted, found)
                    yield found, positions

    # ---- tính điểm ---------------------------------------------------------------------

    def unit(self, leaf: Term | Phrase) -> Unit:
        """Đơn vị tính điểm của lá, dạng nén, dùng chung một công thức cho từ, nhóm và cụm từ."""
        key = ("đơn vị", leaf, self.delta, self.fold)
        return self._shared.get(key, lambda: self._make_unit(leaf), _unit_bytes)

    def _make_unit(self, leaf: Term | Phrase) -> Unit:
        segments = self.snapshot.segments
        if isinstance(leaf, Phrase):
            matches = self.phrase_matches(leaf)
            blocks = tuple(
                segment.make_block(found.docs, found.counts) if found.docs.size else None
                for segment, found in zip(segments, matches, strict=True)
            )
            return Unit(f"“{' '.join(leaf.words)}”", sum(found.docs.size for found in matches), blocks)
        variants = self._nearest(leaf)
        if len(variants) == 1 and variants[0].distance == 0:
            text = variants[0].text
            blocks = tuple(s.block(s.vocab[text]) if text in s.vocab else None for s in segments)
            return Unit(text, variants[0].df, blocks)
        return self._group(leaf.text, variants)

    def _group(self, label: str, variants: list[Variant]) -> Unit:
        """Coi cả nhóm biến thể là một từ: tf là tổng có trọng số, mỗi tài liệu góp vào df theo
        trọng số của biến thể gần nhất mà nó chứa. Khi mọi khoảng cách bằng 0, df = |hợp I(t')|.
        """
        blocks: list[Block | None] = []
        mass = 0
        for segment in self.snapshot.segments:
            members = [
                (segment.vocab[v.text], VARIANT_SCALE >> round(2 * v.distance))
                for v in variants
                if v.text in segment.vocab
            ]
            counts, best = segment.group(members)
            docs = (np.flatnonzero(counts) + segment.base).astype(np.int32)
            if self.snapshot.has_deleted:
                docs = keep_members(docs, self.snapshot.live.words)
            mass += int(best[docs - segment.base].sum())
            tfs = counts[docs - segment.base]
            blocks.append(segment.make_block(docs, tfs) if docs.size else None)
        return Unit(label, mass / VARIANT_SCALE, tuple(blocks), VARIANT_SCALE)


def intersect_all(lists: list[np.ndarray]) -> np.ndarray:
    """Giao nhiều danh sách, từ ngắn đến dài."""
    ordered = sorted(lists, key=len)
    result = ordered[0]
    for other in ordered[1:]:
        if not result.size:
            break
        result, _ = intersect(result, other)
    return result
