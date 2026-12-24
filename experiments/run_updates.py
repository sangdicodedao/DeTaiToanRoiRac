"""E9: lập chỉ mục theo cỡ kho, và thêm, xóa từng tài liệu khi kho đã có 100 000 văn bản (F5).

    python experiments/run_updates.py

Thêm và xóa được đo trên bản nằm trong bộ nhớ và trên cả bước ghi xuống đĩa (vào thư mục tạm). Sau đó hỏi lại
cùng các truy vấn để thấy chỉ mục gồm nhiều đoạn và có tài liệu đã xóa chậm đi bao nhiêu, và gộp lại thì về mức nào.
"""

from __future__ import annotations

import json
import sqlite3
import tempfile
from itertools import islice
from pathlib import Path
from time import perf_counter
from typing import Any

import numpy as np
from common import CORPUS, QUERIES, SEED, per_query, save, summary

from visearch.core.engine import Options, SearchEngine, compile_kernels
from visearch.core.index import Index
from visearch.service.store import Store

STEPS, STEP = 10, 10_000  # nạp 100 000 văn bản làm 10 chặng
CHANGES = 300  # số tài liệu thêm, và số tài liệu xóa


def building(store: Store) -> dict[str, Any]:
    """Nạp dần cả kho, ghi thời gian cộng dồn (gồm đọc văn bản, tách từ, nén và mọi lần gộp dọc đường)."""
    index, texts = Index(), store.iter_texts()
    steps, seconds = [], 0.0
    for _ in range(STEPS):
        started = perf_counter()
        index.add_many(islice(texts, STEP))
        seconds += perf_counter() - started
        snapshot = index.snapshot
        steps.append({
            "documents": snapshot.n_docs, "tokens": snapshot.total_len, "seconds": round(seconds, 2),
            "segments": len(snapshot.segments),
        })  # fmt: skip
        print(f"  {steps[-1]}", flush=True)
    started = perf_counter()
    index.compact()
    merged = perf_counter()
    with tempfile.TemporaryDirectory() as folder:
        index.save(Path(folder))
        saved = perf_counter()
        Index.load(Path(folder))
        loaded = perf_counter()
        stored = sum(path.stat().st_size for path in Path(folder).iterdir())
    result = {
        "merge_s": round(merged - started, 2), "save_s": round(saved - merged, 2),
        "load_s": round(loaded - saved, 2), "bytes": stored,
    }  # fmt: skip
    print(f"  {result}")
    return result | {"steps": steps}


def changing(store: Store) -> dict[str, Any]:
    index = Index.load(CORPUS / "index")
    engine = SearchEngine(index)
    texts = [" ".join(row["terms"]) for row in json.loads((QUERIES / "ranked.json").read_text(encoding="utf-8"))]
    options = Options(fold=False, titles=False)

    def clear() -> None:
        engine.forget()

    def ask(text: str) -> float:
        started = perf_counter()
        engine.ranked(text, 10, options=options)
        return (perf_counter() - started) * 1000

    def state(name: str) -> None:
        snapshot = index.snapshot
        states[name] = {
            "segments": len(snapshot.segments),
            "deleted": sum(s.n_docs for s in snapshot.segments) - snapshot.n_docs,
            "query_ms": summary(per_query(ask, texts, 3, clear)),
        }
        print(f"  {name}: {states[name]['segments']} đoạn, truy vấn trung vị {states[name]['query_ms']['median']} ms, "
              f"p95 {states[name]['query_ms']['p95']} ms", flush=True)  # fmt: skip

    states: dict[str, Any] = {}
    rng = np.random.default_rng(SEED)
    chosen = np.sort(rng.choice(np.array(store.ids()), size=2 * CHANGES, replace=False))
    rows = store.get_many(chosen.tolist())
    copies = [f"{rows[i]['title']}\n\n{rows[i]['text']}" for i in chosen[:CHANGES].tolist()]
    victims = [(i, f"{rows[i]['title']}\n\n{rows[i]['text']}") for i in chosen[CHANGES:].tolist()]
    state("trước khi đổi")
    first = index.snapshot.universe
    adding, writing, removing = [], [], []
    with tempfile.TemporaryDirectory() as folder:
        index.save(Path(folder))
        for number, text in enumerate(copies):
            started = perf_counter()
            index.add(first + number, text)
            added = perf_counter()
            index.save(Path(folder))
            adding.append((added - started) * 1000)
            writing.append((perf_counter() - added) * 1000)
        state(f"sau khi thêm {CHANGES} tài liệu")
        for doc, text in victims:
            started = perf_counter()
            index.delete(doc, text)
            removing.append((perf_counter() - started) * 1000)
        state(f"sau khi xóa thêm {CHANGES} tài liệu")
        started = perf_counter()
        index.compact()
        seconds = perf_counter() - started
        state("sau khi gộp lại")
    result = {
        "add_ms": summary(adding),
        "write_ms": summary(writing),
        "delete_ms": summary(removing),
        "compact_s": round(seconds, 2),
    }
    print(f"  thêm {result['add_ms']}\n  ghi {result['write_ms']}\n  xóa {result['delete_ms']}\n  gộp {seconds:.1f} s")
    return result | {"changes": CHANGES, "states": states}


def main() -> None:
    compile_kernels()
    with sqlite3.connect(CORPUS / "documents.db") as probe:
        assert probe.execute("SELECT COUNT(*) FROM documents").fetchone()[0] >= STEPS * STEP, (
            "hãy chạy prepare_corpus.py trước"
        )
    store = Store(CORPUS / "documents.db")
    print("Thêm và xóa")
    changes = changing(store)
    print("Lập chỉ mục")
    build = building(store)
    store.close()
    save("updates", {"changes": changes, "build": build})


if __name__ == "__main__":
    main()
