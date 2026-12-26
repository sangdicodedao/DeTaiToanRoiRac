"""Lời giải vét cạn làm chuẩn đối chứng (R3, N2).

Viết thẳng từ định nghĩa toán học, không dùng cấu trúc dữ liệu hay hạt nhân nào của lõi: tài liệu là
danh sách âm tiết, mọi câu hỏi được trả lời bằng cách quét toàn bộ.
"""

from __future__ import annotations

import math
import re
import unicodedata
from collections.abc import Iterable, Mapping, Sequence
from functools import cache

from visearch.core.query import And, Diff, Node, Not, Or, Phrase, Term
from visearch.core.textproc import tokenize

K1, B = 1.2, 0.75
TONES = "\u0300\u0301\u0303\u0309\u0323"


def without(text: str, marks: str | None) -> str:
    """Bỏ các dấu trong ``marks`` (None: bỏ mọi dấu, kể cả gạch của chữ đ)."""
    kept = [
        c for c in unicodedata.normalize("NFD", text) if not (unicodedata.combining(c) if marks is None else c in marks)
    ]
    plain = unicodedata.normalize("NFC", "".join(kept))
    return plain.replace("đ", "d") if marks is None else plain


def unaccented(words: Iterable[str]) -> bool:
    """Truy vấn gõ hoàn toàn không dấu: chỉ khi đó mỗi từ mới khớp cả các dạng có dấu."""
    return all(without(word, None) == word for word in words)


@cache
def edit_distance(a: str, b: str) -> float:
    """Levenshtein theo đúng công thức đệ quy; thay hai chữ chỉ khác dấu thanh tốn 0,5."""
    if not a or not b:
        return float(len(a) + len(b))
    change = 0.0 if a[0] == b[0] else 0.5 if without(a[0], TONES) == without(b[0], TONES) else 1.0
    return min(
        edit_distance(a[1:], b) + 1,
        edit_distance(a, b[1:]) + 1,
        edit_distance(a[1:], b[1:]) + change,
    )


class Oracle:
    def __init__(self, texts: Mapping[int, str], fold: bool = True, delta: int = 0) -> None:
        self.docs = {doc: tokenize(text) for doc, text in texts.items()}
        self.fold = fold
        self.delta = delta
        self.vocabulary = {word for words in self.docs.values() for word in words}
        self.avgdl = sum(map(len, self.docs.values())) / len(self.docs) if self.docs else 0.0
        # Kho không đổi nên mỗi câu hỏi chỉ cần quét một lần.
        self.variants = cache(self._variants)
        self.document_frequency = cache(self._document_frequency)

    # ---- tập kết quả -------------------------------------------------------------------

    def _variants(self, word: str, delta: int) -> dict[str, float]:
        """{t' trong T : ed(word, t') <= delta}, đo trên dạng bỏ dấu nếu word gõ không dấu; mẫu thì so với cả từ."""
        bare = self.fold and without(word, None) == word
        if "*" in word:
            shape = re.compile(".*".join(map(re.escape, word.split("*"))))
            return {t: 0.0 for t in self.vocabulary if shape.fullmatch(without(t, None) if bare else t)}
        distances = {t: edit_distance(word, without(t, None) if bare else t) for t in self.vocabulary}
        return {t: d for t, d in distances.items() if d <= delta}

    def docs_of(self, node: Node) -> list[int]:
        return [doc for doc in sorted(self.docs) if self.holds(node, doc)]

    def holds(self, node: Node, doc: int) -> bool:
        match node:
            case Term() | Phrase():
                return self.frequency(node, doc) > 0
            case Not(child):
                return not self.holds(child, doc)
            case And(children):
                return all(self.holds(child, doc) for child in children)
            case Or(children):
                return any(self.holds(child, doc) for child in children)
            case Diff(left, right):
                return self.holds(left, doc) and not self.holds(right, doc)

    # ---- điểm --------------------------------------------------------------------------

    def _weights(self, leaf: Term | Phrase, doc: int) -> list[float]:
        """Trọng số 4^(-khoảng cách) của từng lần xuất hiện của lá trong tài liệu."""
        words = self.docs[doc]
        if isinstance(leaf, Term):
            near = self.variants(leaf.text, self.delta if leaf.delta is None else leaf.delta)
            return [4.0 ** -near[w] for w in words if w in near]
        allowed = [self.variants(w, 0) for w in leaf.words]
        width = len(allowed)
        return [1.0 for i in range(len(words) - width + 1) if all(words[i + j] in allowed[j] for j in range(width))]

    def places(self, leaf: Term | Phrase, doc: int) -> list[int]:
        """Số thứ tự âm tiết của các chỗ được tô sáng: với một từ, chỉ lấy những dạng gần nhất tài liệu có."""
        words = self.docs[doc]
        if isinstance(leaf, Phrase):
            allowed = [self.variants(w, 0) for w in leaf.words]
            width = len(allowed)
            return [i for i in range(len(words) - width + 1) if all(words[i + j] in allowed[j] for j in range(width))]
        near = self.variants(leaf.text, self.delta if leaf.delta is None else leaf.delta)
        nearest = min((near[w] for w in words if w in near), default=None)
        return [i for i, w in enumerate(words) if near.get(w, -1) == nearest]

    def is_exactly(self, words: Sequence[str], doc: int) -> bool:
        """Tài liệu gồm đúng các từ này, đúng thứ tự, không thừa từ nào."""
        found = self.docs[doc]
        return len(found) == len(words) and all(t in self.variants(w, 0) for w, t in zip(words, found, strict=True))

    def frequency(self, leaf: Term | Phrase, doc: int) -> float:
        return sum(self._weights(leaf, doc))

    def _document_frequency(self, leaf: Term | Phrase) -> float:
        return sum(max(self._weights(leaf, doc), default=0.0) for doc in self.docs)

    def score(self, leaves: Sequence[Term | Phrase], doc: int, model: str) -> float:
        total = 0.0
        n = len(self.docs)
        for leaf in leaves:
            df, tf = self.document_frequency(leaf), self.frequency(leaf, doc)
            if not tf:
                continue
            if model == "tfidf":
                total += tf * math.log(n / df)
            else:
                norm = K1 * (1 - B + B * len(self.docs[doc]) / self.avgdl)
                total += math.log(1 + (n - df + 0.5) / (df + 0.5)) * tf * (K1 + 1) / (tf + norm)
        return total

    def ranking(self, leaves: Sequence[Term | Phrase], model: str) -> list[tuple[int, float]]:
        """Mọi tài liệu chứa ít nhất một lá, điểm giảm dần, cùng điểm thì docID tăng dần."""
        found = [doc for doc in self.docs if any(self.frequency(leaf, doc) for leaf in leaves)]
        scored = [(doc, self.score(leaves, doc, model)) for doc in found]
        return sorted(scored, key=lambda pair: (-pair[1], pair[0]))
