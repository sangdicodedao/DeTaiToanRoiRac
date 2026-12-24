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

import numpy as np

FOLDER = Path(__file__).resolve().parent
sys.path.insert(0, str(FOLDER.parent))

from visearch.core.evaluator import evaluate  # noqa: E402
from visearch.core.fuzzy import UNIT, BKTree, distance  # noqa: E402
from visearch.core.index import Index  # noqa: E402
from visearch.core.optimizer import optimize  # noqa: E402
from visearch.core.query import And, Node, Not, Or, Term  # noqa: E402
from visearch.core.resolver import FuzzyIndex, Resolver  # noqa: E402
from visearch.core.setops import difference_merge, intersect_merge, union_merge  # noqa: E402

PAIRS, INDEXES, QUERIES_EACH, TREES, SEARCHES_EACH = 5000, 200, 30, 120, 10
LEAVES = ["ta", "tb", "tc", "td"]
WORDS = (
    "trường trương trưởng trướng truong hòa hoa hóa hỏa họa hỗ học hoc hộc đại dai dài đài đãi nội noi nói nôi "
    "mưa mua múa mùa mừa thủ thu thú thư thứ a á à ab ba bá e ê ế ệ người nguoi ngươi nghiêng nghieng quốc quoc"
).split()

Case = tuple[str, str]  # câu hỏi đưa cho Lean, câu trả lời của Python


def text(numbers: Iterable[int]) -> str:
    return ",".join(map(str, numbers))


def merges(rng: random.Random) -> Iterator[Case]:
    """Định lý 1.1 đến 1.3. Có cả số âm, như địa chỉ tịnh tiến khi tìm cụm từ."""
    for _ in range(PAIRS):
        spread = rng.choice([6, 30, 200])
        a, b = (sorted({rng.randint(-spread, spread) for _ in range(rng.randint(0, 40))}) for _ in range(2))
        x, y = np.array(a, dtype=np.int32), np.array(b, dtype=np.int32)
        answers = [merge(x, y).tolist() for merge in (intersect_merge, union_merge, difference_merge)]
        yield f"M {text(a)};{text(b)}", ";".join(map(text, answers))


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


def searches(rng: random.Random) -> Iterator[Case]:
    """Định lý 6.2. Khoảng cách tính theo nửa đơn vị, như trong mã."""
    for _ in range(TREES):
        chosen = [rng.randrange(len(WORDS)) for _ in range(rng.choice([1, 5, 20, 60]))]
        tree = BKTree(WORDS[i] for i in chosen)
        for _ in range(SEARCHES_EACH):
            word, radius = rng.randrange(len(WORDS)), rng.randint(0, 6)
            found, _ = tree.search(WORDS[word], radius / UNIT)
            yield f"B {text(chosen)};{word};{radius}", text(sorted(WORDS.index(w) for w, _ in found))


def main() -> None:
    rng = random.Random(2026)
    cases = [*merges(rng), *queries(rng), *searches(rng)]
    table = text(round(UNIT * distance(a, b)) for a in WORDS for b in WORDS)
    asked = "\n".join([f"{len(WORDS)};{table}", *(question for question, _ in cases)]) + "\n"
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
    print(
        f"Lean và Python trả lời giống nhau ở cả {len(cases)} ca: {PAIRS} cặp dãy, {INDEXES * QUERIES_EACH} truy vấn, "
        f"{TREES * SEARCHES_EACH} lượt tìm trên {TREES} cây BK."
    )


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    main()
