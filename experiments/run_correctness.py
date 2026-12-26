"""N2: đối chứng với vét cạn trên cả 100 000 văn bản.

    python experiments/run_correctness.py

Bên vét cạn đọc lại toàn bộ văn bản, đếm từng âm tiết và từng cụm từ của truy vấn trong từng tài liệu,
rồi tính tập kết quả theo đúng định nghĩa [[q]] và điểm theo đúng công thức, kể cả điểm thưởng của tên bài.
Nó chỉ dùng chung với lõi hàm tách âm tiết và hàm bỏ dấu; không dùng chỉ mục, bộ phân tích truy vấn, bộ tối
ưu, WAND hay công thức điểm của lõi.

Truy vấn gõ hoàn toàn không dấu thì mỗi từ khớp mọi dạng có dấu của nó. Bên vét cạn viết các từ của truy
vấn như vậy với LOOSE ở đầu, nên một từ là đúng chữ hay bỏ dấu được phân biệt ngay trong tên của nó.
"""

from __future__ import annotations

import json
import math
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from itertools import islice
from time import perf_counter
from typing import Any

import numpy as np
from common import CORPUS, QUERIES, open_engine, save

from visearch.core.engine import Options
from visearch.core.query import Term
from visearch.core.ranking import Model, top_k
from visearch.core.textproc import strip_diacritics, tokenize
from visearch.service.store import Store

Leaf = tuple[str, ...]
LOOSE = "?"  # không có trong âm tiết nào
WORKERS = 4
K1, B = 1.2, 0.75
K = 10

_leaves: dict[str, list[Leaf]] = defaultdict(list)  # các lá cần đếm, xếp theo âm tiết đầu
_bare = lru_cache(maxsize=None)(strip_diacritics)


def _remember(leaves: set[Leaf]) -> None:
    for leaf in leaves:
        _leaves[leaf[0]].append(leaf)


Found = dict[Leaf, list[tuple[int, int]]]  # lá -> các cặp (tài liệu, số lần khớp)


def _count(tokens: list[str], doc: int, found: Found) -> None:
    """Đếm mọi lá trong một dãy âm tiết."""
    places: dict[str, set[int]] = defaultdict(set)
    for i, token in enumerate(tokens):
        places[token].add(i)
        places[LOOSE + _bare(token)].add(i)
    for word in places.keys() & _leaves.keys():
        for leaf in _leaves[word]:
            starts = places[word]
            for j, other in enumerate(leaf[1:], 1):
                if other not in places:
                    starts = set()
                    break
                there = places[other]
                starts = {i for i in starts if i + j in there}
            if starts:
                found[leaf].append((doc, len(starts)))


def scan(after: int, limit: int) -> tuple[list[tuple[int, int, int]], Found, Found]:
    """Đọc ``limit`` tài liệu có số hiệu lớn hơn ``after``.

    Trả về (tài liệu, độ dài bài, độ dài tên), số lần khớp của mỗi lá trong bài, và trong riêng tên bài.
    """
    store = Store(CORPUS / "documents.db")
    lengths: list[tuple[int, int, int]] = []
    in_text: Found = defaultdict(list)
    in_title: Found = defaultdict(list)
    names = dict(islice(store.iter_titles(after), limit))
    for doc, text in store.iter_texts(after, limit):
        words, name = tokenize(text), tokenize(names[doc])
        lengths.append((doc, len(words), len(name)))
        _count(words, doc, in_text)
        _count(name, doc, in_title)
    store.close()
    return lengths, dict(in_text), dict(in_title)


def exact_names() -> dict[Leaf, list[int]]:
    """Các từ của một tên bài, đúng thứ tự -> các bài có tên ấy; mỗi tên có thêm một khóa bỏ dấu."""
    store = Store(CORPUS / "documents.db")
    found: dict[Leaf, list[int]] = defaultdict(list)
    for doc, title in store.iter_titles():
        name = tokenize(title)
        found[tuple(name)].append(doc)
        found[tuple(LOOSE + _bare(word) for word in name)].append(doc)
    store.close()
    return found


def read_as_typed(words: list[str]) -> list[str]:
    """Các từ của một truy vấn, đánh dấu LOOSE nếu cả truy vấn không có dấu nào."""
    return [LOOSE + word for word in words] if all(_bare(word) == word for word in words) else words


def mark(node: list[Any]) -> list[Any]:
    words = [word for leaf in leaves_of(node) for word in leaf]
    if read_as_typed(words) == words:
        return node

    def loosen(part: list[Any]) -> list[Any]:
        operator, *children = part
        return [operator, *(LOOSE + child if operator == "leaf" else loosen(child) for child in children)]

    return loosen(node)


def leaves_of(node: list[Any]) -> set[Leaf]:
    if node[0] == "leaf":
        return {tuple(node[1:])}
    return set().union(*map(leaves_of, node[1:]))


def meaning(node: list[Any], sets: dict[Leaf, np.ndarray]) -> np.ndarray:
    """[[q]] dưới dạng véc-tơ đúng/sai theo tài liệu."""
    operator, *children = node
    if operator == "leaf":
        return sets[tuple(children)]
    parts = [meaning(child, sets) for child in children]
    if operator == "not":
        return ~parts[0]
    return np.logical_and.reduce(parts) if operator == "and" else np.logical_or.reduce(parts)


def formula(
    terms: list[str], counts: Found, lengths: np.ndarray, n_docs: int, model: str
) -> tuple[np.ndarray, np.ndarray]:
    """Điểm của mọi tài liệu, viết thẳng từ công thức, và số từ của truy vấn có mặt trong mỗi tài liệu."""
    scores, present = np.zeros(lengths.size), np.zeros(lengths.size, dtype=np.int64)
    avgdl = lengths.sum() / n_docs
    for word in terms:
        if not (rows := counts.get((word,))):
            continue
        docs, tf = np.array(rows).T
        df = docs.size
        if model == "bm25":
            idf = math.log(1 + (n_docs - df + 0.5) / (df + 0.5))
            scores[docs] += idf * tf * (K1 + 1) / (tf + K1 * (1 - B + B * lengths[docs] / avgdl))
        else:
            scores[docs] += tf * math.log(n_docs / df)
        present[docs] += 1
    return scores, present


def same_ranking(docs: Any, points: Any, scores: np.ndarray, matched: np.ndarray) -> bool:
    """(docs, points) có phải k tài liệu đầu theo ``scores`` trong các tài liệu ``matched`` không.

    Hai tài liệu chỉ được đổi chỗ khi điểm bằng nhau tới sai số làm tròn.
    """
    docs, points = np.asarray(docs), np.asarray(points)
    candidates = np.flatnonzero(matched)
    best = candidates[np.lexsort((candidates, -scores[candidates]))[:K]]
    if docs.size != best.size or not np.allclose(points, scores[best], rtol=1e-12, atol=0):
        return False
    return bool(np.all(matched[docs]) and np.allclose(scores[docs], points, rtol=1e-12, atol=0))


def main() -> None:
    boolean = json.loads((QUERIES / "boolean.json").read_text(encoding="utf-8"))
    ranked = json.loads((QUERIES / "ranked.json").read_text(encoding="utf-8"))
    trees = [mark(q["tree"]) for q in boolean]
    leaves = set().union(*map(leaves_of, trees))
    typed = [read_as_typed(q["terms"]) for q in ranked]
    words = {word for terms in typed for word in terms}

    started = perf_counter()
    store = Store(CORPUS / "documents.db")
    ids = store.ids()
    store.close()
    step = 2000
    jobs = [(ids[i] - 1, min(step, len(ids) - i)) for i in range(0, len(ids), step)]
    everything = leaves | {(word,) for word in words}
    with ProcessPoolExecutor(WORKERS, initializer=_remember, initargs=(everything,)) as pool:
        parts = list(pool.map(scan, *zip(*jobs, strict=True)))
    lengths, name_lengths = np.zeros(ids[-1] + 1, dtype=np.int64), np.zeros(ids[-1] + 1, dtype=np.int64)
    alive = np.zeros(ids[-1] + 1, dtype=bool)
    in_text: Found = defaultdict(list)
    in_title: Found = defaultdict(list)
    for rows, text_part, title_part in parts:
        for doc, length, name_length in rows:
            lengths[doc], name_lengths[doc], alive[doc] = length, name_length, True
        for whole, part in ((in_text, text_part), (in_title, title_part)):
            for leaf, found in part.items():
                whole[leaf] += found
    del parts
    print(f"Vét cạn {len(ids)} văn bản trong {perf_counter() - started:.0f} giây, {len(everything)} lá", flush=True)

    engine = open_engine()
    sets = {leaf: np.zeros(alive.size, dtype=bool) for leaf in leaves}
    for leaf in leaves:
        sets[leaf][[doc for doc, _ in in_text[leaf]]] = True

    wrong, sizes = [], []
    for query, tree in zip(boolean, trees, strict=True):
        expected = np.flatnonzero(meaning(tree, sets) & alive)
        sizes.append(int(expected.size))
        if engine.match(query["text"]).tolist() != expected.tolist():
            wrong.append(query["id"])
    print(f"Boole: {len(boolean) - len(wrong)}/{len(boolean)} truy vấn trùng vét cạn", flush=True)

    n_docs = int(alive.sum())
    exact = exact_names()
    report: dict[str, Any] = {}
    models: tuple[Model, ...] = ("bm25", "tfidf")
    for model in models:
        failures: dict[str, list[int]] = {"wand": [], "text": [], "title": []}
        scored = postings = rewarded = doubled = 0
        for query, terms in zip(ranked, typed, strict=True):
            resolver = engine._resolver(Options(), query["terms"])
            units = [resolver.unit(Term(word)) for word in query["terms"]]
            fast = top_k(resolver.snapshot, units, K, model)
            slow = top_k(resolver.snapshot, units, K, model, method="exhaustive")
            scored += fast.scored
            postings += slow.scored
            if fast.docs.tolist() != slow.docs.tolist() or fast.scores.tolist() != slow.scores.tolist():
                failures["wand"].append(query["id"])
            scores, present = formula(terms, in_text, lengths, n_docs, model)
            if not same_ranking(fast.docs, fast.scores, scores, present > 0):
                failures["text"].append(query["id"])
            # Điểm hiển thị cho người dùng: thêm điểm của tên bài khi riêng tên đã có đủ mọi từ, hai lần khi tên
            # trùng khít truy vấn.
            bonus, in_name = formula(terms, in_title, name_lengths, n_docs, model)
            times = (in_name == len(terms)).astype(np.int64)
            same = exact.get(tuple(terms), [])
            times[same] = 2
            rewarded += bool(times.any())
            doubled += bool(same)
            shown = engine.ranked(" ".join(query["terms"]), K, options=Options(model=model))
            if not same_ranking(shown.docs, shown.scores, scores + times * bonus, present > 0):
                failures["title"].append(query["id"])
        report[model] = {
            "queries": len(ranked),
            "wand_equals_exhaustive": len(ranked) - len(failures["wand"]),
            "equals_formula_on_raw_text": len(ranked) - len(failures["text"]),
            "with_title_bonus_equals_formula": len(ranked) - len(failures["title"]),
            "queries_with_a_title_match": rewarded,
            "queries_with_an_exact_title": doubled,
            "mean_documents_matching": round(postings / len(ranked), 1),
            "mean_documents_scored": round(scored / len(ranked), 1),
            "failures": failures,
        }
        print(f"{model}: {report[model]}", flush=True)

    save("correctness", {
        "documents": n_docs,
        "boolean": {
            "queries": len(boolean),
            "equal": len(boolean) - len(wrong),
            "empty_results": sizes.count(0),
            "median_result_size": int(np.median(sizes)),
            "failures": wrong,
        },
        "ranked": report,
    })  # fmt: skip


if __name__ == "__main__":
    main()
