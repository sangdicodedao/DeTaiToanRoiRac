"""E8: so với Lucene, cùng bộ tách âm tiết, cùng tham số BM25, cùng một luồng (N3).

    python experiments/run_lucene.py --lucene-python D:\\lucene-env\\Scripts\\python.exe --lucene-index D:\\lucene-index

Cách dựng môi trường và chỉ mục Lucene nằm ở đầu tệp lucene_baseline.py. Hai bên được đo xen kẽ nhiều lượt để
cùng chịu một tình trạng máy; lượt nào máy bận quá một nửa thì bị loại. Có hai mốc thời gian của Lucene: gọi qua
Pyserini, tức từ Python tới Python như ViSearch, và chỉ riêng phần tìm trong máy ảo Java.
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from time import perf_counter
from typing import Any

import numpy as np
from common import CORPUS, QUERIES, add_lucene_options, ask_lucene, per_query, save, summary

from visearch.core.engine import Options, SearchEngine, compile_kernels
from visearch.core.index import Index

ROUNDS = 5
REPEAT = 5
K = 10
MAX_LOAD = 0.5


def main() -> None:
    parser = argparse.ArgumentParser(description="So ViSearch với Lucene.")
    add_lucene_options(parser)
    args = parser.parse_args()

    compile_kernels()
    engine = SearchEngine(Index.load(CORPUS / "index"))
    assert len(engine.index.snapshot.segments) == 1, "hãy gộp chỉ mục trước khi so"
    options = Options(fold=False, titles=False)
    rows = json.loads((QUERIES / "ranked.json").read_text(encoding="utf-8"))
    texts = [" ".join(row["terms"]) for row in rows]
    answers: dict[str, list[int]] = {}

    def clear() -> None:
        engine.forget()

    def run(text: str) -> float:
        started = perf_counter()
        found = engine.ranked(text, K, options=options)
        elapsed = (perf_counter() - started) * 1000
        answers[text] = found.docs
        return elapsed

    rounds: list[dict[str, Any]] = []
    times: dict[str, list[list[float]]] = defaultdict(list)
    for number in range(ROUNDS):
        lucene = ask_lucene(args, [row["terms"] for row in rows], K, REPEAT)
        ours = per_query(run, texts, REPEAT, clear)
        mine = {
            "ViSearch": ours,
            "Lucene qua Pyserini": [row["pyserini_ms"] for row in lucene["queries"]],
            "Lucene trong JVM": [row["jvm_ms"] for row in lucene["queries"]],
        }
        load = lucene["summary"]["cpu_load"]
        rounds.append(
            {"cpu_load": load, "median_ms": {name: round(float(np.median(t)), 4) for name, t in mine.items()}}
        )
        print(f"  lượt {number + 1}: máy bận {load:.0%}, trung vị (ms) {rounds[-1]['median_ms']}", flush=True)
        if load <= MAX_LOAD:
            for name, values in mine.items():
                times[name].append(values)
    assert times, "máy bận suốt các lượt đo; hãy đo lại khi máy rảnh"

    per_system = {name: np.median(np.array(values), axis=0) for name, values in times.items()}
    words = np.array([len(row["terms"]) for row in rows])
    systems: dict[str, dict[str, Any]] = {}
    for name, each in per_system.items():
        by_words = {str(n): round(float(np.median(each[words == n])), 4) for n in range(1, 7)}
        systems[name] = {**summary(each), "by_words": by_words, "times": [round(float(t), 4) for t in each]}
    medians = {name: float(row["median"]) for name, row in systems.items()}
    index_bytes = sum(path.stat().st_size for path in (CORPUS / "index").glob("segment-*.npz"))
    size = {"ViSearch": index_bytes, "Lucene": lucene["bytes"]}
    shared = [
        len(set(answers[text]) & set(row["docs"])) / max(1, len(row["docs"]))
        for text, row in zip(texts, lucene["queries"], strict=True)
    ]
    report = {
        "rounds": rounds,
        "systems": systems,
        "slower_than_pyserini": round(medians["ViSearch"] / medians["Lucene qua Pyserini"], 3),
        "slower_than_jvm": round(medians["ViSearch"] / medians["Lucene trong JVM"], 3),
        "bytes": size,
        "size_ratio": round(index_bytes / lucene["bytes"]["comparable"], 3),
        "top10_overlap": summary(shared),
        "versions": lucene["versions"],
        "settings": lucene["settings"] | {"rounds": ROUNDS},
    }
    print(f"  chậm hơn Pyserini {report['slower_than_pyserini']} lần, hơn JVM {report['slower_than_jvm']} lần; "
          f"dung lượng bằng {report['size_ratio']} lần")  # fmt: skip
    save("lucene", report)


if __name__ == "__main__":
    main()
