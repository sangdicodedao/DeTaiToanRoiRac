"""E13: mỗi tính năng của ô tìm kiếm giúp được bao nhiêu, đo bằng phép thử tìm lại bài đã biết.

    python experiments/run_features.py

Dùng đúng 1500 truy vấn của E11 (nửa "kiểm" của title_bonus.py), gõ theo bốn cách: đủ dấu, không dấu, sai một chữ,
quên bật bộ gõ. Mỗi dòng của bảng bật và tắt một tính năng, rồi đếm xem bài cần tìm có nằm trong mười kết quả đầu
hay không và đứng thứ mấy. "Theo câu gợi ý" nghĩa là người dùng bấm vào "Có phải bạn muốn tìm" mỗi khi nó hiện ra.
"""

from __future__ import annotations

import random

import numpy as np
from common import CORPUS, SEED, open_engine, save
from run_suggest import TYPOS, Words
from title_bonus import make_cases

from visearch.core.engine import Options
from visearch.core.textproc import strip_diacritics
from visearch.service.store import Store

TELEX = "quên bật bộ gõ"
SLIPS = [name for name in TYPOS if name != TELEX]


def slip(words: Words, rng: random.Random) -> Words:
    """Gieo một lỗi ngẫu nhiên thuộc năm loại của E12 vào một từ."""
    while True:
        if changed := TYPOS[rng.choice(SLIPS)](words, rng):
            return changed


def main() -> None:
    store = Store(CORPUS / "documents.db")
    engine = open_engine()
    rng = random.Random(SEED)
    cases = [case for rows in make_cases(store, engine.index, rng)["kiểm"].values() for case in rows]
    store.close()
    right = [" ".join(words) for _, words in cases]
    bare = [strip_diacritics(query) for query in right]
    slipped = [" ".join(slip(words, rng)) for _, words in cases]
    telex = [" ".join(TYPOS[TELEX](words, rng) or words) for _, words in cases]

    def find(queries: list[str], options: Options) -> dict[str, float]:
        ranks = []
        for query, (doc, _) in zip(queries, cases, strict=True):
            docs = engine.ranked(query, 10, options=options).docs
            ranks.append(docs.index(doc) + 1 if doc in docs else 0)
        reciprocal = [1 / rank if rank else 0.0 for rank in ranks]
        return {
            "found10": round(float(np.mean([rank > 0 for rank in ranks])), 4),
            "mrr10": round(float(np.mean(reciprocal)), 4),
        }

    def suggested(queries: list[str]) -> list[str]:
        return [engine.suggest(query) or query for query in queries]

    usual = Options()
    table = [
        ("đủ dấu", "BM25 thay cho TF-IDF", find(right, Options(model="tfidf")), find(right, usual)),
        ("đủ dấu", "cộng điểm khi tên bài khớp", find(right, Options(titles=False)), find(right, usual)),
        ("đủ dấu", "chịu lỗi gõ, sai 1 chữ", find(right, usual), find(right, Options(delta=1))),
        ("không dấu", "tìm cả từ có dấu", find(bare, Options(fold=False)), find(bare, usual)),
        ("sai một chữ", "chịu lỗi gõ, sai 1 chữ", find(slipped, usual), find(slipped, Options(delta=1))),
        ("sai một chữ", "theo câu gợi ý", find(slipped, usual), find(suggested(slipped), usual)),
        ("quên bật bộ gõ", "theo câu gợi ý", find(telex, usual), find(suggested(telex), usual)),
    ]
    for typed, feature, off, on in table:
        print(f"  {typed:15} {feature:28} có trong 10 bài đầu {off['found10']:.1%} thành {on['found10']:.1%}, "
              f"MRR@10 {off['mrr10']:.3f} thành {on['mrr10']:.3f}")  # fmt: skip
    rows = [{"typed": typed, "feature": feature, "off": off, "on": on} for typed, feature, off, on in table]
    save("features", {"queries": len(cases), "rows": rows})


if __name__ == "__main__":
    main()
