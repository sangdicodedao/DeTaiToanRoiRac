"""E4: cây BK trên từ điển của 100 000 văn bản (T6, F4).

    python experiments/run_fuzzy.py

* Dựng hai cây (từ có dấu, từ bỏ dấu) mất bao lâu, tốn bao nhiêu bộ nhớ.
* Tra một từ gõ sai phải tính khoảng cách với bao nhiêu phần trăm từ điển, nhanh hơn quét hết mấy lần; và có
  trả về đúng tập từ mà quét hết tìm được hay không (Định lý 6.2).
* Xếp các nút theo thứ tự duyệt thay cho thứ tự chèn thì nhanh hơn bao nhiêu (R8): số nút phải xét không đổi,
  chỉ số lần chờ bộ nhớ giảm đi.
"""

from __future__ import annotations

import json
import random
from time import perf_counter
from typing import Any

import numpy as np
from common import QUERIES, SEED, open_engine, save, summary
from numba import njit

from visearch.core import fuzzy
from visearch.core.engine import SearchEngine, compile_kernels
from visearch.core.fuzzy import UNIT, BKTree
from visearch.core.resolver import MAX_FUZZY_LENGTH
from visearch.core.textproc import symbol_codes

LOOKUPS = 300  # số từ gõ sai đem tra


@njit
def _scan(codes, starts, word, radius, row, found):
    """Tính khoảng cách tới mọi từ của từ điển."""
    count = 0
    for i in range(starts.size - 1):
        if fuzzy._distance(word, 0, word.size, codes, starts[i], starts[i + 1], row) <= radius:
            found[count] = i
            count += 1
    return count


def lookups(tree: BKTree, words: list[str], delta: int) -> dict[str, Any]:
    codes, starts, longest = tree._tree.codes, tree._tree.starts, tree._tree.longest
    row, found = np.empty(longest + 1, dtype=np.int64), np.empty(len(tree), dtype=np.int64)
    visited, on_tree, on_scan, sizes = [], [], [], []
    for word in words:
        started = perf_counter()
        matches, seen = tree.search(word, delta)
        on_tree.append((perf_counter() - started) * 1000)
        code = np.array(symbol_codes(word), dtype=np.int32)
        started = perf_counter()
        count = _scan(codes, starts, code, delta * UNIT, row, found)
        on_scan.append((perf_counter() - started) * 1000)
        assert {text for text, _ in matches} == {tree.words[i] for i in found[:count]}, "cây BK bỏ sót từ"
        visited.append(seen / len(tree))
        sizes.append(len(matches))
    result = {
        "visited_share": summary(visited),
        "tree_ms": summary(on_tree),
        "scan_ms": summary(on_scan),
        "matches": summary(sizes),
    }
    print(f"  bán kính {delta}: xét {100 * result['visited_share']['median']:.1f}% từ điển, "
          f"{result['tree_ms']['median']:.1f} ms so với {result['scan_ms']['median']:.1f} ms khi quét hết; "
          f"trùng tập từ trên cả {len(words)} lượt", flush=True)  # fmt: skip
    return result


def main() -> None:
    rng = random.Random(SEED)
    compile_kernels()
    engine = open_engine()
    started = perf_counter()
    engine.warm_up()
    seconds = perf_counter() - started
    trees = {"có dấu": engine.fuzzy.exact, "bỏ dấu": engine.fuzzy.folded}
    build = {
        "seconds": round(seconds, 2),
        "words": {name: len(tree) for name, tree in trees.items()},
        "bytes": {name: sum(part.nbytes for part in tree._tree[:5]) for name, tree in trees.items()},
    }
    print(f"Dựng hai cây: {build}", flush=True)
    typed = [row["typed"] for row in json.loads((QUERIES / "typos.json").read_text(encoding="utf-8"))]
    words = rng.sample([word for word in typed if word], LOOKUPS)
    orders = {"theo lúc chèn": in_insertion_order(engine), "theo lúc duyệt": engine.fuzzy.exact}
    found = {name: {f"delta {delta}": lookups(tree, words, delta) for delta in (1, 2)} for name, tree in orders.items()}
    for delta in (1, 2):
        shares = {name: rows[f"delta {delta}"]["visited_share"] for name, rows in found.items()}
        assert len({share["mean"] for share in shares.values()}) == 1, "xếp lại nút không được đổi số nút phải xét"
    save("fuzzy", {"build": build, "lookup": found["theo lúc duyệt"], "before_reordering": found["theo lúc chèn"]})


def in_insertion_order(engine: SearchEngine) -> BKTree:
    """Cùng cây ấy nhưng nút nằm trong bộ nhớ theo thứ tự chèn, như trước vòng tối ưu."""
    reorder = fuzzy._in_visit_order
    fuzzy._in_visit_order = lambda tree: tree
    try:
        tree = BKTree()
        for segment in engine.index.snapshot.segments:
            tree.extend(term for term in segment.terms if len(term) <= MAX_FUZZY_LENGTH)
        return tree
    finally:
        fuzzy._in_visit_order = reorder


if __name__ == "__main__":
    main()
