"""E17: trộn BM25 với vectơ ngữ nghĩa có làm kết quả tốt hơn không.

    python experiments/run_semantic.py

Vectơ được học từ chính kho, không tải mô hình nào, bằng phân tích ngữ nghĩa ẩn (LSA). Mỗi tài liệu là một hàng của ma
trận, trọng số của từ là (1 + log tf) · log(N / df), mỗi hàng được chia cho độ dài của nó; SVD ngẫu nhiên giữ lại 128
chiều. Câu hỏi và 240 đoạn văn của XQuAD chỉ được chiếu vào không gian ấy, không tham gia dựng nó.

Điểm trộn của một tài liệu là BM25 chia cho BM25 cao nhất, cộng α · cos, tính trên 100 tài liệu đầu của BM25. Câu hỏi
lấy từ E16: α được chọn trên nửa đầu của mỗi bộ, kết quả chấm trên nửa sau.
"""

from __future__ import annotations

from time import perf_counter
from typing import NamedTuple

import numpy as np
from common import SEED, open_engine, save, summary
from numba import njit, prange
from quality import difference
from run_questions import K, Question, add_passages, answered_questions, grade, passages

from visearch.core.engine import SearchEngine
from visearch.core.segment import Segment, decode_docs, decode_tfs

DIMENSIONS = 128
SPARE = 16  # số chiều tính dư để SVD ngẫu nhiên chính xác hơn
ROUNDS = 3
POOL = 100
ALPHAS = (0.0, 0.05, 0.1, 0.2, 0.3, 0.4, 0.6, 0.8)


class Space(NamedTuple):
    column: np.ndarray  # số hiệu từ -> cột của ma trận, -1 nếu từ quá hiếm hoặc quá phổ biến
    idf: np.ndarray
    axes: np.ndarray  # cột -> vectơ của từ
    docs: np.ndarray  # tài liệu -> vectơ dài 1


@njit(cache=True)
def _spread(words, offsets, df, cf, span, kept, start, docs, tfs):
    """Giải nén danh sách của các từ trong ``kept`` ra hai mảng nối liền nhau."""
    for i in range(kept.size):
        t = kept[i]
        docs[start[i] : start[i + 1]] = decode_docs(words, offsets[t], np.int64(df[t]), span, 0)
        tfs[start[i] : start[i + 1]] = decode_tfs(words, offsets[t], np.int64(df[t]), cf[t], span)


@njit(cache=True)
def _transpose(start, column, value, n):
    """Ma trận thưa lưu theo hàng -> ma trận chuyển vị, cũng lưu theo hàng."""
    begin = np.zeros(n + 1, dtype=np.int64)
    for c in column:
        begin[c + 1] += 1
    begin = np.cumsum(begin)
    at, columns, values = begin[:-1].copy(), np.empty(column.size, np.int32), np.empty(value.size, np.float32)
    for row in range(start.size - 1):
        for i in range(start[row], start[row + 1]):
            c = column[i]
            columns[at[c]], values[at[c]] = row, value[i]
            at[c] += 1
    return begin, columns, values


@njit(parallel=True, fastmath=True, cache=True)
def _times(start, column, value, dense):
    """Tích của ma trận thưa lưu theo hàng với một ma trận dày."""
    out = np.zeros((start.size - 1, dense.shape[1]), dtype=np.float32)
    for row in prange(start.size - 1):
        for i in range(start[row], start[row + 1]):
            for j in range(dense.shape[1]):
                out[row, j] += value[i] * dense[column[i], j]
    return out


def learn(segment: Segment, learned: int) -> Space:
    """Dựng không gian ngữ nghĩa từ ``learned`` tài liệu đầu của đoạn, rồi chiếu mọi tài liệu vào đó."""
    kept = np.flatnonzero((segment.df >= 5) & (segment.df <= segment.span / 2))
    column = np.full(segment.df.size, -1, dtype=np.int64)
    column[kept] = np.arange(kept.size)
    start = np.concatenate([[0], np.cumsum(segment.df[kept], dtype=np.int64)])
    docs, tfs = np.empty(start[-1], dtype=np.int32), np.empty(start[-1], dtype=np.int32)
    _spread(segment.words, segment.offsets, segment.df, segment.cf, segment.span, kept, start, docs, tfs)
    idf = np.log(segment.span / segment.df[kept])
    value = (1 + np.log(tfs)) * np.repeat(idf, np.diff(start))
    length = np.sqrt(np.bincount(docs, weights=value**2, minlength=segment.span))
    value = (value / length[docs]).astype(np.float32)
    first, terms, weight = _transpose(start, docs, value, segment.span)
    training = np.where(docs < learned, value, np.float32(0))

    basis = np.random.default_rng(SEED).standard_normal((kept.size, DIMENSIONS + SPARE)).astype(np.float32)
    for _ in range(ROUNDS):
        seen = _times(first, terms, weight, np.linalg.qr(basis)[0])
        seen[learned:] = 0
        basis = _times(start, docs, training, np.linalg.qr(seen)[0])
    basis = np.linalg.qr(basis)[0]
    placed = _times(first, terms, weight, basis)
    turn = np.linalg.svd(placed[:learned], full_matrices=False)[2][:DIMENSIONS].T
    placed = placed @ turn
    placed /= np.maximum(np.linalg.norm(placed, axis=1, keepdims=True), 1e-9)
    return Space(column, idf, basis @ turn, placed)


def project(space: Space, segment: Segment, words: list[str]) -> np.ndarray:
    """Vectơ dài 1 của câu hỏi (vectơ 0 nếu không từ nào của nó có trong không gian)."""
    columns = space.column[[segment.vocab[word] for word in words if word in segment.vocab]]
    columns = columns[columns >= 0]
    vector = space.idf[columns].astype(np.float32) @ space.axes[columns]
    return np.asarray(vector / max(float(np.linalg.norm(vector)), 1e-9), dtype=np.float32)


def mixed(engine: SearchEngine, space: Space, questions: list[Question]) -> dict[float, list[list[int]]]:
    """Mười kết quả đầu của từng câu hỏi, với từng giá trị α."""
    segment = engine.index.snapshot.segments[0]
    answers: dict[float, list[list[int]]] = {alpha: [] for alpha in ALPHAS}
    for words, _ in questions:
        found = engine.ranked(" ".join(words), POOL)
        docs, scores = np.array(found.docs, dtype=np.int32), np.array(found.scores)
        near = space.docs[docs - segment.base] @ project(space, segment, words)
        for alpha in ALPHAS:
            order = np.lexsort((docs, -(scores / scores[0] + alpha * near)))
            answers[alpha].append(docs[order[:K]].tolist())
    return answers


def main() -> None:
    engine = open_engine()
    sets = {"MKQA": answered_questions(engine), "XQuAD": add_passages(engine)}
    engine.index.compact()
    segment = engine.index.snapshot.segments[0]
    started = perf_counter()
    space = learn(segment, learned=segment.span - len(passages()))
    seconds = round(perf_counter() - started, 1)
    print(f"{space.docs.shape[0]} tài liệu, {space.axes.shape[0]} từ, {DIMENSIONS} chiều, dựng {seconds} giây")

    answers = {name: mixed(engine, space, questions) for name, questions in sets.items()}
    grades = {
        name: {alpha: grade(sets[name], docs)["ndcg10"] for alpha, docs in row.items()} for name, row in answers.items()
    }
    half = {name: len(questions) // 2 for name, questions in sets.items()}
    chosen = max(ALPHAS[1:], key=lambda a: np.mean([row[a][: half[name]].mean() for name, row in grades.items()]))
    result = {}
    for name, row in grades.items():
        print(f"{name}, nửa đầu: " + ", ".join(f"α={a}: {v[: half[name]].mean():.4f}" for a, v in row.items()))
        off, on = (row[alpha][half[name] :] for alpha in (0.0, chosen))
        result[name] = {
            "questions": len(off),
            "bm25": round(float(off.mean()), 4),
            "mixed": round(float(on.mean()), 4),
            "gain": difference(on, off),
        }
        print(f"  nửa sau, α = {chosen}: {result[name]}")

    vectors = [project(space, segment, words) for words, _ in sets["XQuAD"][:300]]
    scans = []
    for vector in vectors:
        started = perf_counter()
        np.argpartition(space.docs @ vector, -POOL)[-POOL:]
        scans.append((perf_counter() - started) * 1000)
    print(f"quét hết {space.docs.shape[0]} vectơ: {summary(scans)}")
    size = {"documents": space.docs.shape[0], "dimensions": DIMENSIONS, "bytes": space.docs.nbytes, "seconds": seconds}
    save("semantic", {**size, "alpha": chosen, "alphas": ALPHAS, "scan_ms": summary(scans), "sets": result})


if __name__ == "__main__":
    main()
