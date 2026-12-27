"""So mô hình Lean với mã Python trên dữ liệu ngẫu nhiên (M6).

    python lean/compare.py        (cần lake trong PATH và các gói trong requirements.txt)

Lean chứng minh tính đúng của những hàm viết bằng Lean, không phải của các tệp .py. Tập lệnh này đưa cùng dữ liệu vào
hai bên rồi so từng câu trả lời, để biết mô hình có còn mô tả đúng chương trình hay không.
"""

from __future__ import annotations

import random
import subprocess
import sys
from collections.abc import Iterable, Iterator
from pathlib import Path
from unittest.mock import patch

import numpy as np

FOLDER = Path(__file__).resolve().parent
sys.path.insert(0, str(FOLDER.parent))

from visearch.core import ranking, setops  # noqa: E402
from visearch.core.bitset import BitSet, union_many  # noqa: E402
from visearch.core.elias_fano import EliasFanoLists, ef_bits, ef_rank  # noqa: E402
from visearch.core.evaluator import evaluate  # noqa: E402
from visearch.core.fm_index import ANY, FMIndex, matches  # noqa: E402
from visearch.core.fuzzy import UNIT, BKTree, distance  # noqa: E402
from visearch.core.index import Index  # noqa: E402
from visearch.core.optimizer import optimize  # noqa: E402
from visearch.core.query import And, Node, Not, Or, Phrase, Term  # noqa: E402
from visearch.core.resolver import FuzzyIndex, Resolver  # noqa: E402
from visearch.core.setops import difference_merge, intersect_gallop, intersect_merge, union_merge  # noqa: E402
from visearch.core.textproc import strip_diacritics, symbol_codes  # noqa: E402
from visearch.core.vbyte import VByteList  # noqa: E402

PAIRS, SUBSETS, INDEXES, PHRASES_EACH, QUERIES_EACH, SEQUENCES, RANKINGS = 5000, 2000, 200, 10, 30, 2000, 1000
DISTANCES, TREES, SEARCHES_EACH, DICTIONARIES, PATTERNS_EACH = 2000, 120, 10, 100, 10
LEAVES = ["ta", "tb", "tc", "td"]
SYLLABLES = ["la", "là", "lá", "na", "nà", "ha"]
WORDS = (
    "trường trương trưởng trướng truong hòa hoa hóa hỏa họa hỗ học hoc hộc đại dai dài đài đãi nội noi nói nôi "
    "mưa mua múa mùa mừa thủ thu thú thư thứ a á à ab ba bá e ê ế ệ người nguoi ngươi nghiêng nghieng quốc quoc"
).split()
TOP = 0x110000  # lớn hơn mọi mã chữ

Case = tuple[str, str]  # câu hỏi đưa cho Lean, câu trả lời của Python


def text(numbers: Iterable[int]) -> str:
    return ",".join(map(str, numbers))


def code_points(word: str) -> str:
    return text(map(ord, word))


def symbols(word: str) -> str:
    return text(symbol_codes(word))


class Counted:
    """Dãy B đếm số lần bị đọc. Giao nhảy chỉ đọc B để so sánh, nên mỗi lần đọc là một phép so sánh."""

    def __init__(self, values: np.ndarray) -> None:
        self.values, self.size, self.reads = values, values.size, 0

    def __getitem__(self, i: int) -> int:
        self.reads += 1
        return int(self.values[i])


def comparisons(a: np.ndarray, b: np.ndarray) -> int:
    """Số phép so sánh của giao nhảy, đếm khi chạy chính mã Python ấy mà không biên dịch."""
    counted = Counted(b)
    with patch.object(setops, "gallop_geq", setops.gallop_geq.py_func):
        intersect_gallop.py_func(a, counted)
    return counted.reads


def merges(rng: random.Random) -> Iterator[Case]:
    """Định lý 1.1 đến 1.4, cùng số phép so sánh của giao nhảy. Có cả số âm, như địa chỉ dời chỗ khi tìm cụm từ."""
    for _ in range(PAIRS):
        spread = rng.choice([6, 30, 200])
        a, b = (sorted({rng.randint(-spread, spread) for _ in range(rng.randint(0, 40))}) for _ in range(2))
        x, y = np.array(a, dtype=np.int32), np.array(b, dtype=np.int32)
        answers = [f(x, y).tolist() for f in (intersect_merge, union_merge, difference_merge, intersect_gallop)]
        yield f"M {text(a)};{text(b)}", ";".join(map(text, [*answers, [comparisons(x, y)]]))


def subsets(rng: random.Random) -> Iterator[Case]:
    """Mệnh đề 2.1: so từng từ máy, từng danh sách đọc ra và từng câu hỏi có thuộc tập không."""
    for _ in range(SUBSETS):
        n = rng.choice([1, 63, 64, 65, 200, 1000])
        a, b, c = (sorted(rng.sample(range(n), min(n, rng.choice([0, 1, 5, 60, n])))) for _ in range(3))
        asked = [rng.randrange(n) for _ in range(5)]
        x, y, z = (np.array(values, dtype=np.int32) for values in (a, b, c))
        u, v = BitSet.from_sorted(x, n), BitSet.from_sorted(y, n)
        lists = [u.words, u.to_sorted(), *((w.to_sorted()) for w in (u & v, u | v, u - v)), union_many([x, y, z], n)]
        inside = ",".join("true" if number in u else "false" for number in asked)
        yield f"S {n};{text(a)};{text(b)};{text(c)};{text(asked)}", ";".join([*map(text, lists), inside])


def phrases(rng: random.Random) -> Iterator[Case]:
    """Mệnh đề 2.2, trên chỉ mục thật có nhiều đoạn và có tài liệu đã xóa. Âm tiết gõ không dấu khớp mọi cách bỏ dấu."""
    for _ in range(INDEXES):
        index, texts = Index(), [[]]
        for doc in range(1, rng.randint(2, 20)):
            texts.append(rng.choices(SYLLABLES, k=rng.randint(1, 9)))
            index.add_many([(doc, " ".join(texts[doc]))])
        for doc in rng.sample(range(1, len(texts)), len(texts) // 4):
            index.delete(doc, " ".join(texts[doc]))
            texts[doc] = []
        snapshot = index.snapshot
        resolver = Resolver(snapshot, FuzzyIndex(), fold=True)
        lines = ";".join(text(map(SYLLABLES.index, words)) for words in texts)
        for _ in range(PHRASES_EACH):
            words = rng.choices(SYLLABLES, k=rng.randint(1, 4))
            accepted = [[k for k, s in enumerate(SYLLABLES) if word in (s, strip_diacritics(s))] for word in words]
            found = resolver.phrase_matches(Phrase(tuple(words)))
            places = [
                number
                for segment, matches in zip(snapshot.segments, found, strict=True)
                for place in zip(*segment.locate(matches.starts), strict=True)
                for number in place
            ]
            yield f"C {'|'.join(map(text, accepted))};{lines}", text(places)


def random_query(rng: random.Random, depth: int) -> Node:
    if depth == 0 or rng.random() < 0.2:
        return Term(rng.choice(LEAVES))
    if rng.random() < 0.3:
        return Not(random_query(rng, depth - 1))
    return rng.choice([And, Or])(tuple(random_query(rng, depth - 1) for _ in range(rng.randint(2, 4))))


def prefix(node: Node) -> str:
    """AND và OR nhiều vế được viết thành nhiều phép hai vế, như mô hình Lean."""
    match node:
        case Term(word):
            return str(LEAVES.index(word))
        case Not(child):
            return "n" + prefix(child)
        case And(children) | Or(children):
            sign = "a" if isinstance(node, And) else "o"
            return sign * (len(children) - 1) + "".join(map(prefix, children))
    raise AssertionError(node)


def queries(rng: random.Random) -> Iterator[Case]:
    """Định lý 3.1, trên chỉ mục thật có nhiều đoạn và có tài liệu đã xóa."""
    for _ in range(INDEXES):
        index, texts = Index(), {}
        for doc in range(1, rng.randint(2, 40)):
            texts[doc] = " ".join([word for word in LEAVES if rng.random() < 0.5] or ["khác"])
            index.add_many([(doc, texts[doc])])
        for doc in rng.sample(sorted(texts), len(texts) // 4):
            index.delete(doc, texts.pop(doc))
        lists = [[doc for doc, words in texts.items() if leaf in words.split()] for leaf in LEAVES]
        resolver = Resolver(index.snapshot, FuzzyIndex(), fold=False)
        for _ in range(QUERIES_EACH):
            query = random_query(rng, rng.randint(1, 5))
            docs, _ = evaluate(optimize(query, resolver.size_bound), resolver)
            yield f"Q {prefix(query)};{text(texts)};{';'.join(map(text, lists))}", text(docs.tolist())


def bits(words: np.ndarray, count: int) -> str:
    return "".join(map(str, np.unpackbits(words.view(np.uint8), bitorder="little")[:count]))


def sequences(rng: random.Random) -> Iterator[Case]:
    """Định lý 4.1, Mệnh đề 4.2 và 4.3: so từng bit của mã Elias–Fano, từng chỗ tìm được và từng byte VByte."""
    for _ in range(SEQUENCES):
        universe = rng.choice([1, 40, 1000, 10**6])
        values = sorted({rng.randrange(universe) for _ in range(rng.randint(1, 40))})
        targets = [rng.randrange(universe) for _ in range(5)]
        packed = EliasFanoLists.packed(np.array(values), np.array([0, len(values)]), universe)
        low, high, directory, _, (width,), (zeros,), (shift,) = packed.arrays
        found = [ef_rank(low, high, directory, width, zeros, shift, x) for x in targets]
        low_bits = len(values) * int(width)
        code = bits(low, low_bits) + bits(high, int(ef_bits(len(values), universe)) - low_bits)
        answer = f"{code};{text(found)};{text(VByteList(np.array(values)).data)}"
        yield f"E {universe};{text(values)};{text(targets)}", answer


def rankings(rng: random.Random) -> Iterator[Case]:
    """Định lý 5.2, trên chỉ mục thật. Trọng số được thay bằng số nguyên để hai bên cộng ra đúng cùng một điểm."""
    for _ in range(RANKINGS):
        index, texts = Index(), {}
        batch = rng.choice([1, 10, 100])
        for doc in range(1, rng.randint(2, 120)):
            texts[doc] = " ".join(rng.choices([*LEAVES, "khác"], k=rng.randint(1, 8)))
        documents = list(texts.items())
        for start in range(0, len(documents), batch):
            index.add_many(documents[start : start + batch])
        for doc in rng.sample(sorted(texts), len(texts) // 4):
            index.delete(doc, texts.pop(doc))
        chosen, k = rng.sample(LEAVES, rng.randint(1, len(LEAVES))), rng.randint(1, 12)
        weights = [rng.randint(1, 9) for _ in chosen]
        resolver = Resolver(index.snapshot, FuzzyIndex(), fold=False)
        with patch.object(ranking, "weights", return_value=np.array(weights, dtype=np.float64)):
            top = ranking.top_k(index.snapshot, [resolver.unit(Term(leaf)) for leaf in chosen], k, "tfidf")
        lists = [
            [number for doc, words in documents if (tf := words.split().count(leaf)) for number in (doc, weight * tf)]
            for leaf, weight in zip(chosen, weights, strict=True)
        ]
        answer = [int(number) for hit in zip(top.docs, top.scores, strict=True) for number in hit]
        yield f"W {k};{text(texts)};{';'.join(map(text, lists))}", text(answer)


def distances(rng: random.Random) -> Iterator[Case]:
    """Định lý 6.1. Khoảng cách tính theo nửa đơn vị, như trong mã."""
    letters = "aáàbcdđeêế"
    for _ in range(DISTANCES):
        a, b = ("".join(rng.choices(letters, k=rng.randint(0, 9))) for _ in range(2))
        yield f"L {symbols(a)};{symbols(b)}", str(round(UNIT * distance(a, b)))


def searches(rng: random.Random) -> Iterator[Case]:
    """Định lý 6.2, trên những từ chỉ khác nhau một vài chữ hoặc dấu."""
    for _ in range(TREES):
        chosen = rng.sample(WORDS, rng.choice([1, 5, 20, len(WORDS)]))
        tree = BKTree(chosen)
        for _ in range(SEARCHES_EACH):
            word, radius = rng.choice(WORDS), rng.randint(0, 6)
            found, _ = tree.search(word, radius / UNIT)
            question = f"B {radius};{symbols(word)};{';'.join(map(symbols, chosen))}"
            yield question, text(sorted(chosen.index(w) for w, _ in found))


def patterns(rng: random.Random) -> Iterator[Case]:
    """Định lý 8.1 và Bổ đề 8.3, trên từ điển có cả những từ trùng nhau."""

    def some(least: int, most: int) -> str:
        return "".join(rng.choices("abc", k=rng.randint(least, most)))

    for _ in range(DICTIONARIES):
        words = sorted(some(1, 5) for _ in range(rng.randint(1, 12)))
        index = FMIndex.of(words)
        for _ in range(PATTERNS_EACH):
            pieces = [some(0, 2) for _ in range(rng.randint(2, 4))]
            pattern = ANY.join(pieces)
            found = [k for k in index.candidates(pattern).tolist() if matches(pattern, words[k])]
            question = f"F {TOP};{'|'.join(map(code_points, pieces))};{';'.join(map(code_points, words))}"
            yield question, text(found)


def main() -> None:
    rng = random.Random(2026)
    kinds = {
        "cặp dãy": merges,
        "bộ tập con": subsets,
        "cụm từ": phrases,
        "truy vấn Boole": queries,
        "dãy nén": sequences,
        "truy vấn xếp hạng": rankings,
        "cặp từ": distances,
        "lượt tìm trên cây BK": searches,
        "mẫu có dấu *": patterns,
    }
    cases, counts = [], []
    for name, make in kinds.items():
        made = list(make(rng))
        cases += made
        counts.append(f"{len(made)} {name}")
    asked = "\n".join(question for question, _ in cases) + "\n"
    subprocess.run(["lake", "build", "--quiet"], cwd=FOLDER, check=True)
    done = subprocess.run(
        ["lake", "env", "lean", "--run", "Compare.lean"], cwd=FOLDER, input=asked, capture_output=True, encoding="utf-8"
    )
    if done.returncode:
        sys.exit(f"Lean báo lỗi:\n{done.stderr or done.stdout}")
    replies = done.stdout.split("\n")[:-1]
    if len(replies) != len(cases):
        sys.exit(f"Có {len(cases)} ca nhưng Lean trả lời {len(replies)} ca.")
    for (question, expected), reply in zip(cases, replies, strict=True):
        if reply != expected:
            sys.exit(f"Hai bên khác nhau ở ca {question}\n  Python: {expected}\n  Lean:   {reply}")
    print(f"Lean và Python trả lời giống nhau ở cả {len(cases)} ca: {', '.join(counts)}.")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    main()
