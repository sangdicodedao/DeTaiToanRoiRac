"""Tối ưu truy vấn Boole bằng luật De Morgan và thứ tự giao (T3).

``optimize(q)`` trả về một kế hoạch (p, dấu) trong đó p chỉ gồm giao, hợp, hiệu, không có phần
bù. Ý nghĩa: [[q]] = [[p]] nếu dấu dương, [[q]] = D trừ [[p]] nếu dấu âm. Phần bù, phép duy nhất
buộc duyệt cả D, vì thế được tính nhiều nhất một lần, ở gốc.

Định lý 3.1 trong báo cáo chứng minh ngữ nghĩa không đổi bằng quy nạp cấu trúc. Bản hình thức hóa cho
AND, OR hai vế nằm ở lean/ViSearch/Query.lean.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from .query import And, Diff, Node, Not, Or, Phrase, Term

Estimate = Callable[[Term | Phrase], int]


@dataclass(frozen=True)
class Plan:
    node: Node
    complemented: bool


def optimize(query: Node, leaf_size: Estimate) -> Plan:
    """``leaf_size`` cho cận trên của số tài liệu khớp một lá (dùng để xếp thứ tự giao)."""

    def size(node: Node) -> int:
        match node:
            case Term() | Phrase():
                return leaf_size(node)
            case And(children):
                return min(size(child) for child in children)
            case Or(children):
                return sum(size(child) for child in children)
            case Diff(left, _):
                return size(left)
        raise AssertionError("kế hoạch không chứa phép NOT")

    def intersection(nodes: list[Node]) -> Node:
        unique = _flatten(nodes, And)
        # Giao có tính giao hoán và kết hợp nên được đổi thứ tự: tập nhỏ đứng trước.
        unique.sort(key=size)
        return unique[0] if len(unique) == 1 else And(tuple(unique))

    def union(nodes: list[Node]) -> Node:
        unique = _flatten(nodes, Or)
        return unique[0] if len(unique) == 1 else Or(tuple(unique))

    def visit(node: Node) -> Plan:
        match node:
            case Term() | Phrase():
                return Plan(node, False)
            case Not(child):
                plan = visit(child)
                return Plan(plan.node, not plan.complemented)  # NOT NOT a = a
            case And(children):
                positive, negative = _split([visit(child) for child in children])
                if not positive:  # giao các (D trừ N_j) = D trừ (hợp các N_j)
                    return Plan(union(negative), True)
                node = intersection(positive)
                return Plan(Diff(node, union(negative)) if negative else node, False)
            case Or(children):
                positive, negative = _split([visit(child) for child in children])
                if not negative:
                    return Plan(union(positive), False)
                node = intersection(negative)  # hợp các (D trừ N_j) = D trừ (giao các N_j)
                return Plan(Diff(node, union(positive)) if positive else node, True)
            case Diff(left, right):
                return visit(And((left, Not(right))))
        raise AssertionError(node)

    return visit(query)


def _split(plans: list[Plan]) -> tuple[list[Node], list[Node]]:
    return (
        [p.node for p in plans if not p.complemented],
        [p.node for p in plans if p.complemented],
    )


def _flatten(nodes: list[Node], kind: type[And] | type[Or]) -> list[Node]:
    """Khử lồng nhau (tính kết hợp) và khử trùng (a giao a = a, a hợp a = a), giữ thứ tự."""
    unique: dict[Node, None] = {}
    for node in nodes:
        children = node.children if isinstance(node, kind) else (node,)
        unique.update(dict.fromkeys(children))
    return list(unique)
