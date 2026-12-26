"""Bộ sinh dữ liệu dùng chung cho các kiểm thử dựa trên thuộc tính."""

from __future__ import annotations

import re

import numpy as np
from hypothesis import strategies as st

from visearch.core.query import And, Node, Not, Or, Phrase, Term

from .oracle import without

# Ít từ và nhiều cặp chỉ khác dấu, để các danh sách giao nhau nhiều và nhánh hiếm dễ xảy ra.
WORDS = ["an", "án", "ân", "ba", "bà", "bá", "ca", "cá", "đa", "da", "hoc", "học", "hóa", "toán"]

words = st.sampled_from(WORDS)
# Mẫu có dấu *: ghép vài mảnh ngắn, mảnh rỗng ở đầu, cuối hay giữa đều được.
patterns = (
    st.lists(st.sampled_from(["", "", "a", "á", "b", "c", "đ", "h", "n", "o", "ọ", "an", "oc"]), min_size=2, max_size=4)
    .map(lambda pieces: re.sub(r"\*+", "*", "*".join(pieces)))
    .filter(lambda pattern: pattern != "*")
)
texts = st.lists(words, max_size=14).map(" ".join)


def corpora(min_size: int = 1, max_size: int = 14) -> st.SearchStrategy[dict[int, str]]:
    """docID -> văn bản, docID tăng nhưng có chỗ trống (như khi đã xóa vài tài liệu)."""
    return st.lists(st.tuples(st.integers(1, 3), texts), min_size=min_size, max_size=max_size).map(
        lambda rows: dict(zip(np.cumsum([gap for gap, _ in rows]).tolist(), [t for _, t in rows], strict=True))
    )


def increasing(max_value: int = 300, max_size: int = 60) -> st.SearchStrategy[np.ndarray]:
    """Dãy tăng ngặt kiểu int32, đúng dạng danh sách tài liệu."""
    return st.sets(st.integers(0, max_value), max_size=max_size).map(
        lambda values: np.array(sorted(values), dtype=np.int32)
    )


leaves = st.one_of(
    st.builds(Term, words, st.sampled_from([None, None, 0, 1, 2])),
    st.builds(Term, patterns, st.sampled_from([None, 0])),
    st.lists(st.one_of(words, words, patterns), min_size=2, max_size=3).map(lambda parts: Phrase(tuple(parts))),
)


@st.composite
def _compound(draw: st.DrawFn, children: st.SearchStrategy[Node]) -> Node:
    """Một phép toán trên các nút con cho sẵn.

    Không viết ``children.map(Not)``: gặp ca trượt, Hypothesis in lại từng lần ``map`` và tốn thời gian theo hàm mũ
    của chiều sâu cây.
    """
    several = st.lists(children, min_size=2, max_size=4).map(tuple)
    match draw(st.sampled_from(["NOT", "AND", "OR"])):
        case "NOT":
            return Not(draw(children))
        case "AND":
            return And(draw(several))
        case _:
            return Or(draw(several))


def _trees(pool: list[Term | Phrase]) -> st.SearchStrategy[Node]:
    trees = st.recursive(st.sampled_from(pool), _compound, max_leaves=10)
    return st.one_of(trees, _compound(trees))


# Lá của mỗi truy vấn rút từ một nhóm nhỏ, để cùng một từ hay cụm từ thường có mặt ở nhiều nhánh của cây.
queries: st.SearchStrategy[Node] = st.lists(leaves, min_size=2, max_size=4, unique=True).flatmap(_trees)


def without_accents(node: Node) -> Node:
    """Cùng truy vấn, gõ không dấu."""
    match node:
        case Term(text, delta):
            return Term(without(text, None), delta)
        case Phrase(parts):
            return Phrase(tuple(without(part, None) for part in parts))
        case Not(child):
            return Not(without_accents(child))
        case And(children):
            return And(tuple(map(without_accents, children)))
        case Or(children):
            return Or(tuple(map(without_accents, children)))
        case _:
            raise TypeError(node)
