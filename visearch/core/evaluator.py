"""Tính giá trị kế hoạch truy vấn bằng phép toán tập hợp, kèm nhật ký từng bước để giải thích."""

from __future__ import annotations

from dataclasses import dataclass, field
from time import perf_counter

import numpy as np

from .bitset import BitSet, union_many
from .optimizer import Plan
from .query import And, Diff, Node, Not, Or, Phrase, Term, to_text
from .resolver import Resolver
from .setops import GALLOP_RATIO, difference_merge, intersect, union_merge


@dataclass
class Trace:
    """Một bước tính: phép toán, thuật toán đã chọn, kích thước kết quả và thời gian."""

    op: str
    label: str
    method: str = ""
    size: int = 0
    micros: float = 0.0
    children: list[Trace] = field(default_factory=list)


def evaluate(plan: Plan, resolver: Resolver) -> tuple[np.ndarray, Trace]:
    """[[q]] dưới dạng danh sách docID tăng ngặt."""
    started = perf_counter()
    docs, trace = _run(plan.node, resolver)
    if not plan.complemented:
        return docs, trace
    snapshot = resolver.snapshot
    result = (snapshot.live - BitSet.from_sorted(docs, snapshot.universe)).to_sorted()
    root = Trace("BÙ", "D trừ kết quả bên dưới", "xâu bit", result.size, children=[trace])
    root.micros = _since(started)
    return result, root


def _since(started: float) -> float:
    return (perf_counter() - started) * 1e6


def _run(node: Node, resolver: Resolver) -> tuple[np.ndarray, Trace]:
    started = perf_counter()
    match node:
        case Term() | Phrase():
            docs = resolver.docs(node)
            trace = _leaf_trace(node, resolver)
        case And(children):
            docs, trace = _run(children[0], resolver)
            trace = Trace("GIAO", "", "lần lượt từng vế", children=[trace])
            for child in children[1:]:
                docs, step = _intersect_with(docs, child, resolver)
                trace.children.append(step)
        case Or(children):
            parts, steps = zip(*(_run(child, resolver) for child in children), strict=True)
            if len(parts) == 2:
                docs, method = union_merge(parts[0], parts[1]), "trộn"
            else:
                docs, method = union_many(list(parts), resolver.snapshot.universe), "xâu bit"
            trace = Trace("HỢP", "", method, children=list(steps))
        case Diff(left, right):
            docs, first = _run(left, resolver)
            before = docs
            common, second = _intersect_with(docs, right, resolver)
            docs = difference_merge(before, common)
            trace = Trace("HIỆU", "", "trộn", children=[first, second])
        case Not():
            raise AssertionError("bộ tối ưu đã khử mọi phép NOT")
    trace.size = int(docs.size)
    trace.micros = _since(started)
    return docs, trace


def _intersect_with(docs: np.ndarray, node: Node, resolver: Resolver) -> tuple[np.ndarray, Trace]:
    """docs giao [[node]], bỏ qua khi docs rỗng và tìm trên dữ liệu nén khi docs nhỏ hơn nhiều."""
    started = perf_counter()
    if not docs.size:
        return docs, Trace("BỎ QUA", to_text(node), "vế trước đã rỗng")
    if isinstance(node, (Term, Phrase)):
        word = resolver.single(node)
        if word is not None and docs.size * GALLOP_RATIO <= resolver.size_bound(node):
            result = resolver.snapshot.intersect_compressed(docs, word)
            trace = _leaf_trace(node, resolver)
            trace.method = "tìm trên danh sách nén"
            trace.size = resolver.size_bound(node)
            trace.micros = _since(started)
            return result, trace
    other, trace = _run(node, resolver)
    result, method = intersect(docs, other)
    trace.method = f"{trace.method}; giao {method}" if trace.method else f"giao {method}"
    trace.micros = _since(started)
    return result, trace


def _leaf_trace(node: Term | Phrase, resolver: Resolver) -> Trace:
    if isinstance(node, Phrase):
        return Trace("CỤM TỪ", " ".join(node.words), "giao địa chỉ")
    count = len(resolver.variants(node))
    method = "giải nén" if count == 1 else f"hợp {count} biến thể"
    return Trace("TỪ", node.text, method)
