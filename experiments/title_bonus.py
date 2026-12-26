"""E10: vì sao điểm tên bài chỉ được cộng khi tên khớp trọn truy vấn, và cộng hai lần khi tên trùng khít.

    python experiments/title_bonus.py

Phép thử "tìm lại bài đã biết": lấy ngẫu nhiên một bài, tạo truy vấn từ chính bài đó, xem bài đứng thứ mấy.
Năm kiểu truy vấn mô phỏng năm cách người ta nhớ về một bài: nhớ đúng tên, nhớ thiếu một từ, nhớ tên và thêm
vài từ của nội dung, chỉ nhớ nội dung, nhớ lẫn lộn. Các bài được chia làm hai nửa rời nhau: công thức được chọn
trên nửa thứ nhất và báo cáo trên nửa thứ hai, để không chọn trúng công thức hợp riêng với một mẫu.

Mẫu ngẫu nhiên hầu như không gặp hai tên bài gồm cùng các từ mà khác thứ tự, như "Hoa Kỳ" và "Kỳ Hoa". Vì vậy
mọi bài có tên như thế trong kho được thử riêng một lượt: gõ đúng tên thì bài ấy có đứng đầu không.

Đây là so sánh giữa các công thức trên truy vấn tự sinh, không thay cho đánh giá bằng nhãn của người.
"""

from __future__ import annotations

import math
import random
from collections import Counter, defaultdict
from collections.abc import Callable
from typing import Any

import numpy as np
from common import CORPUS, SEED, open_engine, save

from visearch.core.engine import Options, SearchEngine
from visearch.core.index import Index
from visearch.core.query import Term
from visearch.core.ranking import score_all, score_parts, top_k
from visearch.core.textproc import tokenize
from visearch.core.titles import same_name
from visearch.service.store import Store

PER_KIND = 300  # số truy vấn mỗi kiểu trong mỗi nửa
DEPTH = 100  # xét 100 bài đầu theo điểm toàn văn, cùng mọi bài có tên trùng ít nhất một từ
KINDS = ("đúng tên", "tên thiếu 1 từ", "tên thêm 2 từ", "3 từ nội dung", "1 từ tên, 2 từ nội dung")

# (điểm tên bài, tên có đủ mọi từ hay không, tên có trùng khít truy vấn hay không) -> điểm cộng thêm
Formula = Callable[[np.ndarray, np.ndarray, np.ndarray], np.ndarray]
Cases = dict[str, list[tuple[int, list[str]]]]  # kiểu truy vấn -> các cặp (bài cần tìm, các từ của truy vấn)


def formulas() -> dict[str, Formula]:
    table: dict[str, Formula] = {"không cộng": lambda bonus, full, same: np.zeros_like(bonus)}
    for f in (0.25, 0.5, 1.0):
        table[f"luôn cộng, hệ số {f}"] = lambda bonus, full, same, f=f: f * bonus  # type: ignore[misc]
    for f in (0.5, 1.0, 2.0):
        table[f"đủ từ mới cộng, hệ số {f}"] = lambda bonus, full, same, f=f: f * bonus * full  # type: ignore[misc]
    for f in (1.5, 2.0, 3.0):
        table[f"đủ từ mới cộng, trùng khít thì hệ số {f}"] = lambda bonus, full, same, f=f: (  # type: ignore[misc]
            bonus * np.where(same, f, full)
        )
    return table


def permuted_names(store: Store) -> list[tuple[int, list[str]]]:
    """Mọi bài mà đảo thứ tự các từ của tên thì ra tên một bài khác."""
    names = {doc: tokenize(name) for doc, name in store.iter_titles()}
    same_words: dict[tuple[str, ...], dict[tuple[str, ...], list[int]]] = defaultdict(lambda: defaultdict(list))
    for doc, name in names.items():
        same_words[tuple(sorted(name))][tuple(name)].append(doc)
    return [
        (docs[0], list(name))
        for orders in same_words.values()
        if len(orders) > 1
        for name, docs in orders.items()
        if len(docs) == 1
    ]


def make_cases(store: Store, index: Index, rng: random.Random) -> dict[str, Cases]:
    """Hai nửa "chọn" và "kiểm", mỗi nửa PER_KIND truy vấn mỗi kiểu; chỉ lấy bài có tên không trùng bài khác.

    Bài được chia xen kẽ vào hai nửa trước khi dựng truy vấn, nên không bài nào nằm ở cả hai.
    """
    names = dict(store.iter_titles())
    same = Counter(" ".join(tokenize(name)) for name in names.values())
    n_docs = index.snapshot.n_docs
    halves: dict[str, Cases] = {half: {kind: [] for kind in KINDS} for half in ("chọn", "kiểm")}
    for number, doc in enumerate(rng.sample(sorted(names), len(names))):
        cases = halves["kiểm" if number % 2 else "chọn"]
        name = tokenize(names[doc])
        words = list(dict.fromkeys(name))
        if not 2 <= len(words) <= 10 or same[" ".join(name)] > 1:
            continue
        counts = Counter(tokenize(store.get_many([doc])[doc]["text"]))
        typical = [w for w in counts if w not in words and len(w) > 1 and w.isalpha()]
        typical.sort(key=lambda w: -counts[w] * math.log(n_docs / max(1, index.snapshot.df(w))))
        if len(typical) < 6:
            continue
        content = rng.sample(typical[:15], min(15, len(typical)))
        drop = rng.randrange(len(words))
        made = {
            "đúng tên": words,
            "tên thiếu 1 từ": words[:drop] + words[drop + 1 :] if len(words) >= 3 else [],
            "tên thêm 2 từ": words + content[:2],
            "3 từ nội dung": content[:3],
            "1 từ tên, 2 từ nội dung": [rng.choice(words), *content[3:5]],
        }
        for kind, terms in made.items():
            if terms and len(cases[kind]) < PER_KIND:
                cases[kind].append((doc, terms))
        if all(len(rows) == PER_KIND for cases in halves.values() for rows in cases.values()):
            break
    return halves


def ranks(engine: SearchEngine, doc: int, terms: list[str], table: dict[str, Formula]) -> dict[str, int]:
    """Thứ hạng của ``doc`` theo từng công thức."""
    leaves = [Term(word) for word in dict.fromkeys(terms)]
    body, titles = (engine._resolver(Options(), terms, titles=flag) for flag in (False, True))
    units, named = [body.unit(leaf) for leaf in leaves], [titles.unit(leaf) for leaf in leaves]
    docs = top_k(body.snapshot, units, DEPTH, "bm25").docs
    docs = np.unique(np.concatenate([docs, *(titles.docs(leaf) for leaf in leaves), [doc]])).astype(np.int32)
    scores = score_all(body.snapshot, units, docs, "bm25")
    parts = score_parts(titles.snapshot, named, docs, "bm25")
    bonus, full, same = parts.sum(axis=0), np.all(parts > 0, axis=0), same_name(titles, terms, docs)
    here = int(np.searchsorted(docs, doc))
    result = {}
    for label, formula in table.items():
        total = scores + formula(bonus, full, same)
        ahead = (total > total[here]) | ((total == total[here]) & (docs < doc))
        result[label] = 1 + int(ahead.sum())
    return result


def main() -> None:
    store = Store(CORPUS / "documents.db")
    engine = open_engine()
    halves = make_cases(store, engine.index, random.Random(SEED))
    permuted = permuted_names(store)
    store.close()
    table = formulas()
    report: dict[str, dict[str, Any]] = {}
    for half, cases in halves.items():
        found = {kind: [ranks(engine, doc, terms, table) for doc, terms in rows] for kind, rows in cases.items()}
        report[half] = {}
        for label in table:
            by_kind = {
                kind: {
                    "mrr10": round(float(np.mean([1 / r[label] if r[label] <= 10 else 0 for r in rows])), 3),
                    "first": round(float(np.mean([r[label] == 1 for r in rows])), 3),
                }
                for kind, rows in found.items()
            }
            mean = round(float(np.mean([cell["mrr10"] for cell in by_kind.values()])), 3)
            report[half][label] = {"mean_mrr10": mean, "kinds": by_kind}
        print(f"\nNửa để {half}: MRR@10 của từng kiểu truy vấn ({', '.join(KINDS)}), rồi trung bình")
        for label, row in report[half].items():
            cells = "  ".join(f"{cell['mrr10']:.3f}" for cell in row["kinds"].values())
            print(f"  {label:44} {cells}   {row['mean_mrr10']:.3f}")
    places = [ranks(engine, doc, terms, table) for doc, terms in permuted]
    first = {label: round(float(np.mean([place[label] == 1 for place in places])), 4) for label in table}
    print(f"\n{len(places)} bài có tên gồm cùng các từ với tên bài khác: tỷ lệ gõ đúng tên thì đứng đầu")
    for label, rate in first.items():
        print(f"  {label:44} {rate:.1%}")
    save("title_bonus", {
        "queries_per_kind": PER_KIND,
        "halves": report,
        "permuted_names": {"queries": len(places), "first": first},
    })  # fmt: skip


if __name__ == "__main__":
    main()
