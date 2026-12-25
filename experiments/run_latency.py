"""E5 và E6: bộ tối ưu Boole đáng bao nhiêu, và mỗi truy vấn mất bao lâu trên 100 000 văn bản (N3).

    python experiments/run_latency.py

E5. Cùng một truy vấn Boole được tính hai cách: theo kế hoạch đã tối ưu, và đi thẳng theo cây người dùng viết
    (mỗi NOT là một phép bù, giao theo thứ tự đã gõ, luôn trộn). Hai cách phải cho cùng tập kết quả.
E6. Thời gian trọn một lần tìm trong thư viện lõi, từ chuỗi truy vấn tới 10 kết quả có điểm; và thời gian trọn
    một yêu cầu REST, tính cả trích đoạn, giải thích điểm, đọc kho và JSON.

Trong thư viện, bộ nhớ đệm bị xóa trước từng truy vấn, nên truy vấn nào cũng được tính lại từ đầu. Máy chủ REST
thì chạy đúng như lúc phục vụ người dùng, bộ nhớ đệm vẫn bật.
"""

from __future__ import annotations

import json
import socket
import subprocess
import sys
from collections.abc import Callable
from http.client import HTTPConnection
from time import perf_counter, sleep
from typing import Any
from urllib.parse import urlencode

import numpy as np
from common import CORPUS, QUERIES, ROOT, open_engine, per_query, save, summary

from visearch.core.bitset import BitSet
from visearch.core.engine import Options, SearchEngine, compile_kernels
from visearch.core.evaluator import evaluate
from visearch.core.optimizer import optimize
from visearch.core.query import And, Node, Not, Or, Phrase, Term, parse
from visearch.core.resolver import Resolver
from visearch.core.setops import intersect_merge, union_merge
from visearch.core.textproc import strip_diacritics, tokenize

REPEAT = 3
OPTIMIZER_QUERIES = 1000
FUZZY_QUERIES = 60  # tìm chịu lỗi chậm hơn hàng chục lần nên đo trên ít truy vấn hơn


def as_written(node: Node, resolver: Resolver) -> np.ndarray:
    """[[node]] tính đúng theo cây người dùng viết, không tối ưu gì."""
    match node:
        case Term() | Phrase():
            return resolver.docs(node)
        case Not(child):
            snapshot = resolver.snapshot
            return (snapshot.live - BitSet.from_sorted(as_written(child, resolver), snapshot.universe)).to_sorted()
        case And(children) | Or(children):
            combine = intersect_merge if isinstance(node, And) else union_merge
            result = as_written(children[0], resolver)
            for child in children[1:]:
                result = combine(result, as_written(child, resolver))
            return result
    raise AssertionError(node)


def optimizer_gain(engine: SearchEngine, queries: list[str]) -> dict[str, Any]:
    """Thời gian tính tập kết quả của hai cách, không kể phân tích cú pháp và tính điểm."""

    def timed(compute: Callable[[Node, Resolver], np.ndarray]) -> Callable[[str], float]:
        def one(text: str) -> float:
            query, resolver = parse(text), engine._resolver(Options(), tokenize(text))
            started = perf_counter()
            answers[compute, text] = compute(query, resolver)
            return (perf_counter() - started) * 1000

        return one

    def planned(query: Node, resolver: Resolver) -> np.ndarray:
        return evaluate(optimize(query, resolver.size_bound), resolver)[0]

    answers: dict[tuple[object, str], np.ndarray] = {}
    before = np.array(per_query(timed(as_written), queries, REPEAT, engine.forget))
    after = np.array(per_query(timed(planned), queries, REPEAT, engine.forget))
    assert all(np.array_equal(answers[as_written, text], answers[planned, text]) for text in queries)
    negated = np.array([" NOT " in f" {text.replace('(', ' ')}" for text in queries])
    groups = {"mọi truy vấn": np.ones_like(negated), "có NOT": negated, "không có NOT": ~negated}
    slower = after > 1.1 * before
    rows: dict[str, dict[str, Any]] = {
        name: {
            "as_written_ms": summary(before[chosen]),
            "optimized_ms": summary(after[chosen]),
            "speedup": summary(before[chosen] / after[chosen]),
            "slower_share": round(float(np.mean(slower[chosen])), 3),
            "slower_loss_ms": summary((after - before)[chosen & slower]),
        }
        for name, chosen in groups.items()
    }
    for name, row in rows.items():
        print(f"  {name}: trung vị {row['as_written_ms']['median']} ms còn {row['optimized_ms']['median']} ms; "
              f"nhanh gấp trung vị {row['speedup']['median']}, p95 {row['speedup']['p95']}")  # fmt: skip
    return rows


def in_library(engine: SearchEngine, boolean: list[str], ranked: list[str], bare: list[str]) -> dict[str, Any]:
    def timed(run: Callable[[str], object]) -> Callable[[str], float]:
        def one(text: str) -> float:
            started = perf_counter()
            run(text)
            return (perf_counter() - started) * 1000

        return one

    cases: dict[str, tuple[list[str], Callable[[str], object]]] = {
        "Boole, 10 kết quả đầu": (boolean, lambda q: engine.boolean(q, 10)),
        "xếp hạng BM25": (ranked, lambda q: engine.ranked(q, 10)),
        "xếp hạng BM25, gõ không dấu": (bare, lambda q: engine.ranked(q, 10)),
        "xếp hạng TF-IDF": (ranked, lambda q: engine.ranked(q, 10, options=Options(model="tfidf"))),
        "xếp hạng BM25, chịu lỗi 1": (ranked[:FUZZY_QUERIES], lambda q: engine.ranked(q, 10, options=Options(delta=1))),
        "xếp hạng BM25, chịu lỗi 2": (ranked[:FUZZY_QUERIES], lambda q: engine.ranked(q, 10, options=Options(delta=2))),
    }
    rows = {}
    for name, (queries, run) in cases.items():
        times = per_query(timed(run), queries, REPEAT if len(queries) > FUZZY_QUERIES else 1, engine.forget)
        rows[name] = {**summary(times), "times": [round(t, 4) for t in times]}
        report(name, times)
    return rows


def report(name: str, times: list[float]) -> None:
    row = summary(times)
    print(f"  {name}: trung vị {row['median']} ms, p95 {row['p95']} ms, lớn nhất {row['max']} ms", flush=True)


def over_rest(cases: dict[str, list[str]]) -> dict[str, Any]:
    """Mở máy chủ thật trong tiến trình khác rồi đo từ phía người gọi, giữ một kết nối như trình duyệt."""
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    command = [
        sys.executable,
        "-X",
        "utf8",
        "-m",
        "visearch",
        "--data",
        str(CORPUS),
        "--port",
        str(port),
        "--no-browser",
    ]
    server = subprocess.Popen(command, cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    connection = HTTPConnection("127.0.0.1", port, timeout=30)

    def get(path: str) -> bytes:
        connection.request("GET", f"/api/{path}")
        answer = connection.getresponse()
        assert answer.status == 200, path
        return answer.read()

    try:
        while True:
            try:
                if json.loads(get("stats"))["ready"]:
                    break
            except ConnectionRefusedError:  # còn đang nạp kho, chưa mở cổng
                connection.close()
                assert server.poll() is None, "máy chủ dừng khi khởi động"
            sleep(0.3)
        rows = {}
        for name, queries in cases.items():
            times = []
            for query in queries:
                started = perf_counter()
                get(f"search?{urlencode({'q': query})}")
                times.append((perf_counter() - started) * 1000)
            rows[name] = summary(times)
            report(name, times)
        return rows
    finally:
        connection.close()
        server.terminate()
        server.wait()


def main() -> None:
    boolean = [row["text"] for row in json.loads((QUERIES / "boolean.json").read_text(encoding="utf-8"))]
    ranked = [" ".join(row["terms"]) for row in json.loads((QUERIES / "ranked.json").read_text(encoding="utf-8"))]
    bare = [strip_diacritics(text) for text in ranked]
    compile_kernels()
    engine = open_engine()
    engine.warm_up()
    print("E5. Bộ tối ưu Boole")
    e5 = optimizer_gain(engine, boolean[:OPTIMIZER_QUERIES])
    print("E6. Thời gian một lần tìm trong thư viện")
    library = in_library(engine, boolean, ranked, bare)
    print("E6. Thời gian một yêu cầu REST")
    rest = over_rest({"Boole": boolean, "xếp hạng BM25": ranked, "xếp hạng BM25, gõ không dấu": bare})
    save("latency", {"optimizer": e5, "library": library, "rest": rest})


if __name__ == "__main__":
    main()
