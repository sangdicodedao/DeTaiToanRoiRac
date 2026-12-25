"""Một ca kiểm chứng làm trọn: cùng một câu hỏi Boole, trả lời bằng hai cách rồi so từng bài.

    python experiments/run_case.py                          ca dùng trong bài trình bày
    python experiments/run_case.py "sách AND NOT báo"       câu khác, chỉ in ra, không ghi kết quả

Cách thứ nhất là ViSearch. Cách thứ hai mở từng bài trong kho và xét bằng ``holds``, viết thẳng từ định nghĩa của từng
phép. Nó không đụng tới chỉ mục, chỉ dùng chung với lõi hàm tách âm tiết và bộ phân tích câu truy vấn.
"""

from __future__ import annotations

import sys
from functools import lru_cache
from time import perf_counter

from common import CORPUS, open_engine, per_query, save

from visearch.core.engine import compile_kernels
from visearch.core.query import And, Node, Not, Or, Phrase, Term, parse, to_text
from visearch.core.textproc import strip_diacritics, tokenize
from visearch.service.store import Store

QUERY = '("toán học" OR "vật lý") AND nobel AND NOT "hóa học"'
SHOWN = 7  # số bài đầu danh sách ghi lại để đưa lên slide
# Vài bài để lập bảng chân trị: mỗi bài được nhận hoặc bị loại vì một lý do khác nhau.
EXAMPLES = ("John Forbes Nash Jr.", "Huy chương Fields", "Marie Curie", "Leonhard Euler", "Đại học Harvard")


def together(phrase: tuple[str, ...], words: list[str]) -> bool:
    """Các âm tiết của cụm từ có đứng liền nhau, đúng thứ tự, ở đâu đó trong bài không."""
    return any(words[i : i + len(phrase)] == [*phrase] for i in range(len(words)))


def holds(query: Node, words: list[str]) -> bool:
    """Bài gồm các âm tiết ``words`` có thỏa truy vấn không, xét đúng theo định nghĩa."""
    match query:
        case Term(word, None | 0):
            return word in words
        case Phrase(phrase):
            return together(phrase, words)
        case Not(part):
            return not holds(part, words)
        case And(parts):
            return all(holds(part, words) for part in parts)
        case Or(parts):
            return any(holds(part, words) for part in parts)
    raise SystemExit("Chỉ kiểm được AND, OR, NOT, từ và cụm từ.")


def leaves(query: Node) -> list[Node]:
    """Các từ và cụm từ của câu hỏi, theo thứ tự đã viết."""
    match query:
        case Not(part):
            return leaves(part)
        case And(parts) | Or(parts):
            return [leaf for part in parts for leaf in leaves(part)]
    return [query]


def main() -> int:
    text = sys.argv[1] if len(sys.argv) > 1 else QUERY
    query, store, engine = parse(text), Store(CORPUS / "documents.db"), open_engine()
    compile_kernels()
    print("Câu hỏi:", to_text(query))

    def ask(question: str) -> float:
        started = perf_counter()
        engine.match(question)
        return (perf_counter() - started) * 1000

    millis = per_query(ask, [text], 21, engine.forget)[0]
    fast = engine.match(text).tolist()
    print(f"ViSearch: {len(fast)} bài, {millis:.2f} ms", flush=True)

    # Câu hỏi gõ hoàn toàn không dấu thì mỗi từ khớp mọi dạng có dấu, nên bỏ dấu của bài trước khi xét.
    bare = lru_cache(maxsize=None)(strip_diacritics)
    unaccented = all(bare(word) == word for word in tokenize(text))
    started, slow, read = perf_counter(), [], 0
    for doc, content in store.iter_texts():
        words = tokenize(content)
        read += 1
        if holds(query, [*map(bare, words)] if unaccented else words):
            slow.append(doc)
    seconds = perf_counter() - started
    print(f"Đọc {read} bài: {len(slow)} bài, {seconds:.1f} giây")

    extra, missing = sorted({*fast} - {*slow}), sorted({*slow} - {*fast})
    print(f"Thừa {len(extra)} bài, thiếu {len(missing)} bài")
    if len(sys.argv) == 1:
        titles = dict(store.iter_titles())
        table = []
        for doc in (next(d for d, title in titles.items() if title == name) for name in EXAMPLES):
            [(_, content)] = store.iter_texts(doc - 1, 1)
            words = tokenize(content)
            parts = [holds(leaf, words) for leaf in leaves(query)]
            table.append({"title": titles[doc], "leaves": parts, "holds": holds(query, words)})
        save("case", {
            "query": to_text(query),
            "documents": read,
            "visearch": {"found": len(fast), "ms": round(millis, 3), "first": [titles[d] for d in fast[:SHOWN]]},
            "reading_every_document": {
                "found": len(slow), "seconds": round(seconds, 1), "first": [titles[d] for d in slow[:SHOWN]],
            },
            "extra": extra,
            "missing": missing,
            "leaves": [to_text(leaf) for leaf in leaves(query)],
            "truth_table": table,
        })  # fmt: skip
    store.close()
    return int(fast != slow)


if __name__ == "__main__":
    sys.exit(main())
