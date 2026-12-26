"""E14: thứ tự giao do quy tắc tham lam chọn tốn hơn thứ tự tốt nhất bao nhiêu (M4).

    python experiments/run_order.py

Mỗi truy vấn là phép AND của mọi từ trong một truy vấn xếp hạng có từ ba từ trở lên, tức các từ thật sự đi cùng nhau.
Danh sách của từng nhóm từ được giao thật để biết cỡ của mọi kết quả trung gian, rồi quy hoạch động trên các nhóm cho
chi phí nhỏ nhất trong mọi thứ tự. Đếm số bước chứ không đo thời gian, nên máy nào chạy cũng ra cùng con số.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from math import log2

from common import QUERIES, open_engine, save, summary

from visearch.core.index import Snapshot
from visearch.core.setops import GALLOP_RATIO, intersect

Cost = Callable[[int, int], float]


def merged(n: int, m: int) -> float:
    """Giao trộn đọc hết cả hai danh sách (Định lý 1.1)."""
    return n + m


def chosen(n: int, m: int) -> float:
    """Thuật toán mà ``intersect`` chọn: trộn, hoặc nhảy khi hai danh sách lệch cỡ nhiều (Định lý 1.4)."""
    small, large = sorted((n, m))
    return small * log2(1 + large / small) if 0 < small * GALLOP_RATIO <= large else small + large


def sizes_of_groups(snapshot: Snapshot, words: list[str]) -> list[int]:
    """Cỡ của phép giao trên từng nhóm từ; bit thứ i của số hiệu nhóm cho biết nhóm có từ thứ i hay không."""
    lists = [snapshot.docs(word) for word in words]
    met = [lists[0]] * (1 << len(words))
    for group in range(1, len(met)):
        last = group.bit_length() - 1
        rest = group & ~(1 << last)
        met[group] = intersect(met[rest], lists[last])[0] if rest else lists[last]
    return [docs.size for docs in met]


def price(order: list[int], size: list[int], cost: Cost) -> float:
    """Tổng chi phí khi giao lần lượt theo ``order``."""
    group, total = 1 << order[0], 0.0
    for i in order[1:]:
        total += cost(size[group], size[1 << i])
        group |= 1 << i
    return total


def cheapest(count: int, size: list[int], cost: Cost) -> float:
    """Chi phí nhỏ nhất trong mọi thứ tự: từ giao sau cùng của mỗi nhóm có thể là bất kỳ từ nào trong nhóm."""
    best = [0.0] * (1 << count)
    for group in range(1, len(best)):
        if group & (group - 1):
            members = [i for i in range(count) if group >> i & 1]
            best[group] = min(best[group ^ 1 << i] + cost(size[group ^ 1 << i], size[1 << i]) for i in members)
    return best[-1]


def main() -> None:
    snapshot = open_engine().index.snapshot
    queries = [row["terms"] for row in json.loads((QUERIES / "ranked.json").read_text(encoding="utf-8"))]
    queries = [words for words in queries if len(words) >= 3 and all(snapshot.df(word) for word in words)]
    ratios: dict[str, dict[str, list[float]]] = {}
    for words in queries:
        count, size = len(words), sizes_of_groups(snapshot, words)
        typed = list(range(count))
        greedy = sorted(typed, key=lambda i: size[1 << i])
        for name, cost in (("trộn", merged), ("trộn hoặc nhảy", chosen)):
            best = cheapest(count, size, cost)
            for way, order in (("tham lam", greedy), ("như đã gõ", typed)):
                ratios.setdefault(name, {}).setdefault(way, []).append(price(order, size, cost) / best)
        assert ratios["trộn"]["tham lam"][-1] <= 2 - 2 / count  # Mệnh đề 3.5
    report = {
        name: {
            way: summary(values) | {"optimal_share": sum(r <= 1 + 1e-12 for r in values) / len(values)}
            for way, values in ways.items()
        }
        for name, ways in ratios.items()
    }
    for name, ways in report.items():
        for way, row in ways.items():
            print(f"{name:15} {way:10} {row}")
    save("order", {"queries": len(queries), "longest": max(map(len, queries)), "ratio_to_best": report})


if __name__ == "__main__":
    main()
