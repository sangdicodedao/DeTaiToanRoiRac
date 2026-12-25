"""E7: các vòng tối ưu của tìm top-k, có số trước và sau (R8).

    python experiments/run_speedup.py

Mỗi bản chạy trong một tiến trình riêng, với bộ đệm mã máy riêng, trên cùng 1 000 truy vấn xếp hạng:

1. Python thuần: tắt biên dịch (chỉ vài truy vấn, vì chậm hàng nghìn lần);
2. có biên dịch: Numba với cách viết ban đầu, ``read_bits`` rẽ nhánh và bộ đếm tham chiếu còn bật;
3. bỏ đếm tham chiếu: ``read_bits`` không rẽ nhánh, hạt nhân tắt bộ đếm; vẫn là WAND gốc, một cận cho cả kho;
4. cận theo cửa sổ: bản đang dùng.

Bản 1, 3, 4 là chính mã đang nộp với tham số khác; bản 2 thay lại đúng một hàm và một cờ biên dịch. Kèm theo là
lượt quét cỡ cửa sổ và bảng thời gian theo hàm do cProfile đo trên bản 3 và bản 4.
"""

from __future__ import annotations

import argparse
import cProfile
import json
import os
import pstats
import subprocess
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path
from time import perf_counter
from typing import Any

import numba
import numpy as np
from common import CORPUS, QUERIES, per_query, save, summary

REPEAT = 5
WHOLE_CORPUS = 30  # 2^30 tài liệu một cửa sổ, tức một cận cho cả kho
SHIFTS = (3, 4, 5, 6, 7, 8, WHOLE_CORPUS)
STAGES = {  # tên -> (giai đoạn mã, cỡ cửa sổ, số truy vấn)
    "Python thuần": ("python", WHOLE_CORPUS, 5),
    "có biên dịch": ("first", WHOLE_CORPUS, 1000),
    "bỏ đếm tham chiếu": ("final", WHOLE_CORPUS, 1000),
    "cận theo cửa sổ": ("final", 4, 1000),
}


def use_first_version() -> None:
    """Đặt lại hai thứ của bản đầu trước khi lõi được nạp: cờ đếm tham chiếu và hàm đọc bit có rẽ nhánh."""
    assert "NUMBA_CACHE_DIR" in os.environ, "bản này phải có bộ đệm riêng, nếu không sẽ lẫn với mã máy của bản thật"
    assert not any(name.startswith("visearch") for name in sys.modules), "lõi đã nạp rồi thì không đổi được cờ nữa"
    original = numba.njit
    numba.njit = lambda *args, **flags: original(
        *args, **{name: value for name, value in flags.items() if name != "_nrt"}
    )
    from visearch.core import bits

    U = np.uint64

    @original
    def read_bits(words, pos, width):
        if width == 0:
            return 0
        index = pos >> 6
        shift = pos & 63
        value = words[index] >> U(shift)
        if shift + width > 64:
            value |= words[index + 1] << U(64 - shift)
        return np.int64(value & ((U(1) << U(width)) - U(1)))

    bits.read_bits = read_bits


def child(stage: str, shift: int, count: int, profile: bool) -> None:
    """Chạy trong tiến trình riêng, in một dòng JSON."""
    if stage == "first":
        use_first_version()
    if stage == "python":
        np.seterr(over="ignore")  # popcount64 cố ý nhân tràn số
    from visearch.core import ranking
    from visearch.core.engine import Options, SearchEngine
    from visearch.core.index import Index

    if profile:
        for name in ("_wand", "_open_cursors", "_add_limits"):
            setattr(ranking, name, _named(getattr(ranking, name), name))
    engine = SearchEngine(Index.load(CORPUS / "index"))
    texts = [" ".join(row["terms"]) for row in json.loads((QUERIES / "ranked.json").read_text(encoding="utf-8"))]
    options = Options(fold=False, titles=False)
    shifts = SHIFTS if shift < 0 else (shift,)
    answer: dict[str, Any] = {}
    scored: dict[str, int] = {}

    def run(text: str) -> float:
        started = perf_counter()
        found = engine.ranked(text, 10, options=options)
        elapsed = (perf_counter() - started) * 1000
        scored[text] = found.scored
        return elapsed

    for size in shifts:
        ranking.top_k.__defaults__ = ("bm25", "wand", size)
        run(texts[0])  # biên dịch
        times = per_query(run, texts[:count], REPEAT if count > 10 else 1, engine.forget)
        touched = summary(scored[text] for text in texts[:count])
        answer[str(size)] = {**summary(times), "scored": touched, "times": [round(t, 4) for t in times]}
    if profile:
        profiler = cProfile.Profile()
        profiler.enable()
        for text in texts[:count]:
            engine.forget()
            engine.ranked(text, 10, options=options)
        profiler.disable()
        table = pstats.Stats(profiler).stats  # type: ignore[attr-defined]
        total = sum(row[2] for row in table.values())
        ours = sorted(((row[2] / total, name[2]) for name, row in table.items()), reverse=True)[:8]
        answer["profile"] = [{"function": name, "share": round(share, 3)} for share, name in ours]
    print(json.dumps(answer))


def _named(kernel: Callable[..., Any], name: str) -> Callable[..., Any]:
    """Bọc hạt nhân trong một hàm Python để cProfile gọi được tên nó."""

    def call(*args: Any) -> Any:
        return kernel(*args)

    call.__code__ = call.__code__.replace(co_name=f"{name} (hạt nhân)")
    return call


def measure(stage: str, shift: int, count: int, profile: bool = False) -> dict[str, Any]:
    with tempfile.TemporaryDirectory() as cache:
        settings = {"NUMBA_CACHE_DIR": cache} | ({"NUMBA_DISABLE_JIT": "1"} if stage == "python" else {})
        command = [sys.executable, "-X", "utf8", __file__, "--child", stage, str(shift), str(count)]
        done = subprocess.run(
            [*command, *(["--profile"] if profile else [])],
            env=os.environ | settings, cwd=Path(__file__).parent, stdout=subprocess.PIPE, check=True, encoding="utf-8",
        )  # fmt: skip
    return dict(json.loads(done.stdout.splitlines()[-1]))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--child", nargs=3, metavar=("BẢN", "CỬA_SỔ", "SỐ_TRUY_VẤN"))
    parser.add_argument("--profile", action="store_true")
    args = parser.parse_args()
    if args.child:
        child(args.child[0], int(args.child[1]), int(args.child[2]), args.profile)
        return

    stages = {}
    for name, (stage, shift, count) in STAGES.items():
        answer = measure(stage, shift, count, profile=stage == "final")
        stages[name] = row = answer[str(shift)] | {"queries": count, "profile": answer.get("profile")}
        print(f"  {name}: trung vị {row['median']} ms, trung bình {row['mean']} ms, p95 {row['p95']} ms, "
              f"chấm {row['scored']['median']:.0f} tài liệu", flush=True)  # fmt: skip
    sweep = measure("final", -1, 1000)
    for size, row in sweep.items():
        print(f"  cửa sổ 2^{size}: trung vị {row['median']} ms, trung bình {row['mean']} ms, p95 {row['p95']} ms")
        del row["times"]
    save("speedup", {"stages": stages, "window_sweep": sweep})


if __name__ == "__main__":
    main()
