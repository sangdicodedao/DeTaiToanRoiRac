"""E1, E2, E3: ba câu hỏi về danh sách tài liệu.

    python experiments/run_lists.py

E1. Giao bằng tìm kiếm nhảy thắng giao trộn từ tỷ lệ |B| / |A| nào? Đo trên dãy ngẫu nhiên và trên các cặp
    từ có thật của chỉ mục, để chọn ngưỡng GALLOP_RATIO (T1).
E2. Xâu bit thắng danh sách sắp xếp từ mật độ nào (T2)?
E3. VByte, Elias-Fano và Roaring tốn bao nhiêu bit cho mỗi phần tử, trên toàn bộ danh sách của 100 000 văn
    bản, và tìm phần tử nhỏ nhất không dưới x tốn bao lâu (T4, N3)? Cận dưới lý thuyết thông tin
    log2 C(u, n) / n được tính kèm: không mã nào phân biệt được mọi tập con n phần tử mà tốn ít hơn.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from itertools import pairwise
from typing import Any

import numpy as np
from common import CORPUS, SEED, millis, save, summary
from numba import njit
from pyroaring import BitMap

from visearch.core import elias_fano, vbyte
from visearch.core.bitset import BitSet
from visearch.core.elias_fano import EliasFano, ef_bits
from visearch.core.index import Index
from visearch.core.segment import Segment
from visearch.core.setops import difference_merge, intersect_gallop, intersect_merge, union_merge
from visearch.core.vbyte import VByteList, vbyte_length

GROUPS = (1, 2, 10, 100, 1_000, 10_000, 1_000_000)  # các nhóm danh sách theo độ dài


def random_set(rng: np.random.Generator, size: int, universe: int) -> np.ndarray:
    return np.sort(rng.choice(universe, size=size, replace=False)).astype(np.int32)


# ---- E1 --------------------------------------------------------------------------------


def merge_or_gallop(segment: Segment, rng: np.random.Generator) -> dict[str, Any]:
    ratios = [2**i for i in range(13)]
    size, universe = 100_000, 1_000_000
    longer = random_set(rng, size, universe)
    synthetic = []
    for ratio in ratios:
        shorter = random_set(rng, size // ratio, universe)
        row = {
            "ratio": ratio,
            "merge_ms": millis(lambda s=shorter: intersect_merge(s, longer)),  # type: ignore[misc]
            "gallop_ms": millis(lambda s=shorter: intersect_gallop(s, longer)),  # type: ignore[misc]
        }
        synthetic.append(row)
        print(f"  tỷ lệ {ratio:5}: trộn {row['merge_ms']['median']:.4f} ms, nhảy {row['gallop_ms']['median']:.4f} ms")

    # Cặp từ có thật: danh sách của ngôn ngữ tự nhiên dồn cụm chứ không rải đều.
    by_size = np.argsort(segment.df)
    sizes = segment.df[by_size]
    long_terms = by_size[np.searchsorted(sizes, 20_000) :]
    real = []
    for ratio in ratios:
        speedups = []
        for tid in rng.choice(long_terms, size=30, replace=False):
            wanted = segment.df[tid] / ratio
            low, high = np.searchsorted(sizes, (wanted * 0.8, wanted * 1.25))
            if low == high:
                continue
            a, b = segment.docs(int(by_size[rng.integers(low, high)])), segment.docs(int(tid))
            merge = millis(lambda: intersect_merge(a, b), 3, 0.2)["median"]  # noqa: B023
            speedups.append(merge / millis(lambda: intersect_gallop(a, b), 3, 0.2)["median"])  # noqa: B023
        real.append({"ratio": ratio, "speedup": summary(speedups)})
        print(f"  tỷ lệ {ratio:5}: trên {len(speedups)} cặp từ thật, nhảy nhanh gấp {np.median(speedups):.2f} lần trộn")
    return {"longer_size": size, "universe": universe, "synthetic": synthetic, "real": real}


# ---- E2 --------------------------------------------------------------------------------


def lists_or_bits(rng: np.random.Generator) -> dict[str, Any]:
    universe = 100_000
    rows = []
    for i in range(12, 0, -1):
        density = 2.0**-i
        a, b = (random_set(rng, round(universe * density), universe) for _ in range(2))
        x, y = BitSet.from_sorted(a, universe), BitSet.from_sorted(b, universe)
        operations: dict[str, tuple[Callable[[], object], Callable[[], object], Callable[[], object]]] = {
            "giao": (lambda: intersect_merge(a, b), lambda: x & y, lambda: (x & y).to_sorted()),  # noqa: B023
            "hợp": (lambda: union_merge(a, b), lambda: x | y, lambda: (x | y).to_sorted()),  # noqa: B023
            "hiệu": (lambda: difference_merge(a, b), lambda: x - y, lambda: (x - y).to_sorted()),  # noqa: B023
        }
        row: dict[str, Any] = {"density": density, "list_bits": 32 * a.size, "bitset_bits": x.size_in_bits()}
        for name, (on_lists, on_bits, on_bits_then_list) in operations.items():
            row[name] = {
                "list_ms": millis(on_lists),
                "bitset_ms": millis(on_bits),
                "bitset_to_list_ms": millis(on_bits_then_list),
            }
        rows.append(row)
        medians = "  ".join(f"{cell['median'] * 1000:8.1f}" for cell in row["giao"].values())
        print(f"  mật độ 2^-{i:<2}: giao (µs) danh sách, xâu bit, xâu bit rồi đổi về danh sách: {medians}")
    return {"universe": universe, "rows": rows}


# ---- E3 --------------------------------------------------------------------------------


def entropy_bits(n: int, u: int) -> float:
    """log2 của số tập con n phần tử trong [0, u)."""
    return (math.lgamma(u + 1) - math.lgamma(n + 1) - math.lgamma(u - n + 1)) / math.log(2)


@njit
def _ef_many(low, high, directory, width, n, targets):
    total = 0
    for x in targets:
        total += elias_fano._next_geq(low, high, directory, width, n, x)
    return total


@njit
def _vbyte_many(data, skip_value, skip_offset, n, targets):
    total = 0
    for x in targets:
        total += vbyte._next_geq(data, skip_value, skip_offset, n, x)
    return total


@njit
def _binary_many(values, targets):
    total = 0
    for x in targets:
        i = np.searchsorted(values, x)
        total += values[i] if i < values.size else -1
    return total


def compression(segment: Segment, rng: np.random.Generator) -> dict[str, Any]:
    u = segment.span
    size = segment.df.size
    vbyte_bits, roaring_bits = np.empty(size, dtype=np.int64), np.empty(size, dtype=np.int64)
    skip_bits, rank_bits = np.zeros(size, dtype=np.int64), np.zeros(size, dtype=np.int64)
    for tid in range(size):
        docs = segment.docs(tid) - segment.base
        vbyte_bits[tid] = 8 * vbyte_length(np.diff(docs, prepend=-1) - 1)
        skip_bits[tid] = 64 * ((docs.size + vbyte.SKIP_BLOCK - 1) // vbyte.SKIP_BLOCK)
        bitmap = BitMap(docs)
        bitmap.run_optimize()
        roaring_bits[tid] = 8 * len(bitmap.serialize())
    ef = np.zeros(size, dtype=np.int64)
    entropy = np.zeros(size)
    for df in np.unique(segment.df):
        here = segment.df == df
        n = int(df)
        ef[here] = ef_bits(n, u)
        width = int(elias_fano.ef_low_width(n, u))
        rank_bits[here] = 32 * ((int(ef_bits(n, u)) - n * width) // elias_fano.DIRECTORY_BLOCK + 1)
        entropy[here] = entropy_bits(n, u)

    def row(chosen: np.ndarray) -> dict[str, Any]:
        postings = int(segment.df[chosen].sum())
        columns = {
            "elias_fano": ef, "vbyte": vbyte_bits, "roaring": roaring_bits, "entropy": entropy,
            "elias_fano_directory": rank_bits, "vbyte_directory": skip_bits,
        }  # fmt: skip
        bits = {name: round(float(values[chosen].sum()) / postings, 3) for name, values in columns.items()}
        return {"lists": int(chosen.sum()), "postings": postings, "bits_per_posting": bits}

    groups = []
    for low, high in pairwise(GROUPS):
        chosen = (segment.df >= low) & (segment.df < high)
        groups.append({"from": low, "to": high - 1, **row(chosen)})
        print(f"  df {low:6} đến {min(high - 1, u):6}: {groups[-1]['bits_per_posting']}")
    everything = row(np.ones(size, dtype=bool))
    print(f"  mọi danh sách:         {everything['bits_per_posting']}")

    seeks = []
    for low, high in ((100, 1_000), (1_000, 10_000), (10_000, 100_000)):
        terms = rng.choice(np.flatnonzero((segment.df >= low) & (segment.df < high)), size=20, replace=False)
        times: dict[str, list[float]] = {"elias_fano": [], "vbyte": [], "plain": []}
        decode: dict[str, list[float]] = {"elias_fano": [], "vbyte": []}
        for tid in terms:
            docs = segment.docs(int(tid)) - segment.base
            targets = rng.integers(0, int(docs[-1]) + 1, size=1000)
            e, v = EliasFano(docs, u), VByteList(docs)
            plain = docs.astype(np.int64)
            runs: dict[str, Callable[[], object]] = {
                "elias_fano": lambda: _ef_many(e._low, e._high, e._directory, e.width, e.n, targets),  # noqa: B023
                "vbyte": lambda: _vbyte_many(v.data, v._skip_value, v._skip_offset, v.n, targets),  # noqa: B023
                "plain": lambda: _binary_many(plain, targets),  # noqa: B023
            }
            assert len({run() for run in runs.values()}) == 1, "ba cách phải cho cùng đáp án"
            for name, run in runs.items():
                times[name].append(millis(run, 5, 0.3)["median"] * 1e6 / targets.size)
            for name, coded in (("elias_fano", e), ("vbyte", v)):
                decode[name].append(millis(coded.to_array, 5, 0.3)["median"] * 1e6 / docs.size)
        seeks.append({
            "from": low, "to": high - 1,
            "next_geq_ns": {name: round(float(np.median(values)), 1) for name, values in times.items()},
            "decode_ns_per_posting": {name: round(float(np.median(values)), 2) for name, values in decode.items()},
        })  # fmt: skip
        print(f"  df {low} đến {high - 1}: tìm (ns) {seeks[-1]['next_geq_ns']}, giải nén (ns mỗi phần tử) "
              f"{seeks[-1]['decode_ns_per_posting']}")  # fmt: skip
    return {"universe": u, "groups": groups, "all": everything, "speed": seeks}


def main() -> None:
    rng = np.random.default_rng(SEED)
    index = Index.load(CORPUS / "index")
    assert len(index.snapshot.segments) == 1, "hãy gộp chỉ mục thành một đoạn trước khi đo"
    segment = index.snapshot.segments[0]
    print("E1. Giao trộn hay giao nhảy")
    e1 = merge_or_gallop(segment, rng)
    print("E2. Danh sách hay xâu bit")
    e2 = lists_or_bits(rng)
    print("E3. Số bit mỗi phần tử")
    e3 = compression(segment, rng)
    save("lists", {"intersection": e1, "bitset": e2, "compression": e3})


if __name__ == "__main__":
    main()
