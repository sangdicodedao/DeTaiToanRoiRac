"""E16: chất lượng trên câu hỏi do người viết, với nhãn có sẵn từ hai bộ dữ liệu công khai (M4, N4).

    python experiments/run_questions.py --lucene-python ...

Hai bộ câu hỏi đều do người dịch sang tiếng Việt, và đáp án có từ trước khi có ViSearch:

* XQuAD, https://github.com/google-deepmind/xquad, giấy phép CC BY-SA 4.0. 1.190 câu hỏi, mỗi câu được viết cho đúng
  một trong 240 đoạn văn. Các đoạn ấy được thả vào kho 100.000 bài, và chỉ đoạn của câu hỏi được tính là đúng. Một bài
  Wikipedia cũng trả lời được câu hỏi thì vẫn bị tính là sai, nên số đo ở đây thấp hơn chất lượng thật.
* MKQA, https://github.com/apple/ml-mkqa, giấy phép CC BY-SA 3.0. Câu hỏi người dùng gõ vào Google, kèm đáp án ngắn.
  Bài nào chứa đáp án thì tính là đúng. Đây là nhãn yếu: bài chứa đáp án chưa chắc đã trả lời câu hỏi. Chỉ lấy câu có
  đáp án là tên hay cụm từ, không nằm sẵn trong câu hỏi, và có mặt trong 1 tới 300 bài của kho.

Lucene lập chỉ mục cùng 100.240 tài liệu, cùng cách tách từ; cách dựng môi trường nằm ở đầu tệp lucene_baseline.py.
Hai bên cùng công thức BM25 mà điểm vẫn lệch chút ít, vì Lucene nén độ dài tài liệu vào một byte. Hệ thống "độ dài làm
tròn như Lucene" kiểm chứng đúng điều đó. Truy cập hai nguồn ngày 26/12/2026.
"""

from __future__ import annotations

import argparse
import gzip
import json
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any, NamedTuple

import numpy as np
from common import CORPUS, ROOT, add_lucene_options, ask_lucene, fetch, open_engine, save
from quality import LUCENE, OURS, difference

from visearch.core.engine import Options, SearchEngine
from visearch.core.metrics import ndcg_at_k, precision_at_k
from visearch.core.ranking import best_first, doc_lengths, tf_matrix, weights
from visearch.core.segment import K1, length_constants
from visearch.core.textproc import strip_diacritics, tokenize
from visearch.service.store import Store, indexed_text

RAW = ROOT / "data" / "raw"
XQUAD = (
    "https://raw.githubusercontent.com/google-deepmind/xquad/master/xquad.vi.json",
    "f619a1eb11fb42d3ab0834259e488a65f585447ef6154437bfb7199d85161a04",
    RAW / "xquad.vi.json",
)
MKQA = (
    "https://raw.githubusercontent.com/apple/ml-mkqa/main/dataset/mkqa.jsonl.gz",
    "f77ac6bf6306e98816c5c047880db71a3c67d2f1491b169896d63e9bb14ef3d3",
    RAW / "mkqa.jsonl.gz",
)
COMMON_ANSWER = 300  # đáp án có trong nhiều bài hơn thế này thì gặp tình cờ cũng nhiều
K = 10
ROUNDED = "ViSearch BM25, độ dài làm tròn như Lucene"


class Question(NamedTuple):
    words: list[str]  # các từ khác nhau của câu hỏi
    right: frozenset[int]  # docID của những tài liệu được tính là đúng


def add_passages(store: Store) -> list[Question]:
    """Thả 240 đoạn văn của XQuAD vào kho; trả về các câu hỏi kèm số hiệu của đoạn văn."""
    topics = json.loads(fetch(*XQUAD).read_text(encoding="utf-8"))["data"]
    passages = [passage for topic in topics for passage in topic["paragraphs"]]
    first = store.last_id() + 1
    added = store.add_many([("", passage["context"], "XQuAD") for passage in passages])
    assert added == len(passages), "có đoạn văn trùng với tài liệu đã có"
    return [
        Question(distinct(asked["question"]), frozenset([doc_id]))
        for doc_id, passage in enumerate(passages, first)
        for asked in passage["qas"]
    ]


def answered_questions(engine: SearchEngine) -> list[Question]:
    """Các câu hỏi của MKQA, kèm những bài có chứa đáp án."""
    questions = []
    exact = Options(fold=False)
    with gzip.open(fetch(*MKQA), "rt", encoding="utf-8") as lines:
        for row in map(json.loads, lines):
            words = tokenize(row["queries"]["vi"])
            answers = {
                " ".join(tokenize(name))
                for answer in row["answers"]["vi"]
                if answer["type"] in ("entity", "short_phrase")
                for name in [answer["text"] or "", *(answer.get("aliases") or [])]
            }
            unseen = [answer for answer in answers if answer and answer not in " ".join(words)]
            right = frozenset(doc for answer in unseen for doc in engine.match(f'"{answer}"', exact).tolist())
            if words and 0 < len(right) <= COMMON_ANSWER:
                questions.append(Question(list(dict.fromkeys(words)), right))
    return questions


def distinct(text: str) -> list[str]:
    return list(dict.fromkeys(tokenize(text)))


def as_lucene_stores(length: int) -> int:
    """Độ dài tài liệu sau khi Lucene nén vào một byte: phần vượt quá 24 chỉ giữ bốn chữ số nhị phân đầu."""
    rest = max(length - 24, 0)
    shift = max(rest.bit_length() - 4, 0)
    return min(length, 24) + (rest >> shift << shift)


def with_rounded_lengths(engine: SearchEngine, words: list[str]) -> list[int]:
    """Top 10 theo BM25 khi độ dài bị làm tròn, bằng cách chấm lại 1.000 bài đầu của độ dài thật.

    Làm tròn không giảm độ dài quá 1/9, nên không tăng điểm quá 9/8 lần. Bài đứng ngoài 1.000 bài đầu vì thế không thể
    lọt vào top 10 mới, miễn là bài thứ 1.000 nhân 9/8 vẫn thua bài thứ mười; dòng assert kiểm đúng điều đó.
    """
    found = engine.ranked(" ".join(words), 1000, options=Options(fold=False, titles=False))
    snapshot, docs = found.resolver.snapshot, np.sort(np.array(found.docs, dtype=np.int32))
    c0, c1 = length_constants(snapshot.avgdl)
    length = np.array([as_lucene_stores(int(n)) for n in doc_lengths(snapshot, docs)], dtype=np.float64)
    tf = tf_matrix(snapshot, found.units, docs)
    scores = (weights(snapshot, found.units, "bm25")[:, None] * tf * (K1 + 1.0) / (tf + c0 + c1 * length)).sum(axis=0)
    order = best_first(docs, scores, K)
    assert len(docs) < 1000 or found.scores[-1] * 9 / 8 < scores[order[-1]]
    return [int(doc) for doc in docs[order]]


def lucene_index(args: argparse.Namespace, folder: Path) -> argparse.Namespace:
    """Lập chỉ mục Lucene cho kho trong ``folder``; trả về tham số để gọi ``ask_lucene``."""
    index = folder / "lucene"
    script = str(ROOT / "experiments" / "lucene_baseline.py")
    command = [str(args.lucene_python), "-X", "utf8", script, "build", "--data", str(folder), "--index", str(index)]
    done = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if done.returncode:
        sys.exit(f"Lucene báo lỗi:\n{done.stderr[-2000:]}")
    return argparse.Namespace(lucene_python=args.lucene_python, lucene_index=index)


def grade(questions: list[Question], answers: list[list[int]]) -> dict[str, np.ndarray]:
    """Điểm từng câu hỏi: đúng ngay kết quả đầu, có trong mười kết quả đầu, nghịch đảo thứ hạng, nDCG@10."""
    rows = []
    for (_, right), docs in zip(questions, answers, strict=True):
        grades = dict.fromkeys(right, 1.0)
        place = next((i for i, doc in enumerate(docs[:K], 1) if doc in right), 0)
        rows.append((precision_at_k(docs, grades, 1), place > 0, 1 / place if place else 0, ndcg_at_k(docs, grades, K)))
    return dict(zip(("first", "found10", "mrr10", "ndcg10"), np.array(rows, dtype=np.float64).T, strict=True))


def compare(name: str, questions: list[Question], engine: SearchEngine, lucene: argparse.Namespace) -> dict[str, Any]:
    def ours(options: Options, change: Callable[[str], str] = str) -> list[list[int]]:
        return [engine.ranked(change(" ".join(words)), K, options=options).docs for words, _ in questions]

    systems = {
        OURS: ours(Options()),
        LUCENE: [row["docs"] for row in ask_lucene(lucene, [words for words, _ in questions], K, repeat=1)["queries"]],
        ROUNDED: [with_rounded_lengths(engine, words) for words, _ in questions],
        "ViSearch TF-IDF": ours(Options(model="tfidf")),
        "ViSearch BM25, câu hỏi gõ không dấu": ours(Options(), strip_diacritics),
    }
    grades = {system: grade(questions, answers) for system, answers in systems.items()}
    table = {system: {key: round(float(v.mean()), 4) for key, v in row.items()} for system, row in grades.items()}
    gaps = {system: difference(grades[system]["ndcg10"], grades[LUCENE]["ndcg10"]) for system in (OURS, ROUNDED)}
    same = sum(ours == theirs for ours, theirs in zip(systems[ROUNDED], systems[LUCENE], strict=True))
    print(f"{name}: {len(questions)} câu hỏi")
    for system, row in table.items():
        print(f"  {system:42} {row}")
    print(f"  nDCG@10 trừ Lucene: {gaps}")
    print(f"  làm tròn độ dài thì {same}/{len(questions)} câu cho đúng dãy kết quả của Lucene")
    return {"questions": len(questions), "systems": table, "ndcg_minus_lucene": gaps, "rounded_equals_lucene": same}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    add_lucene_options(parser)
    args = parser.parse_args()
    engine = open_engine()
    articles = engine.index.snapshot.n_docs
    answered = answered_questions(engine)
    with tempfile.TemporaryDirectory() as name:
        folder = Path(name)
        shutil.copyfile(CORPUS / "documents.db", folder / "documents.db")
        store = Store(folder / "documents.db")
        last = store.last_id()
        written = add_passages(store)
        passages = store.get_many(list(range(last + 1, store.last_id() + 1)))
        store.close()
        engine.index.add_many((doc, indexed_text(row["title"], row["text"])) for doc, row in sorted(passages.items()))
        print(f"Kho {articles} bài, thêm {len(passages)} đoạn văn; đang lập chỉ mục Lucene…", flush=True)
        lucene = lucene_index(args, folder)
        sets = {"XQuAD": written, "MKQA": answered}
        result = {name: compare(name, questions, engine, lucene) for name, questions in sets.items()}
    save("questions", {"documents": articles + len(passages), "passages": len(passages), "sets": result})


if __name__ == "__main__":
    main()
