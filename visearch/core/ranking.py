"""Xếp hạng TF-IDF, BM25 và tìm top-k bằng WAND trên từng cửa sổ tài liệu (F3, T5).

Điểm cộng tính: score(d, q) = tổng của w(t, d) trên các đơn vị t của truy vấn, với

* TF-IDF:  w = tf * ln(N / n_t);
* BM25:    w = idf_t * tf * (k1 + 1) / (tf + k1 * (1 - b + b * |d| / avgdl)),
           idf_t = ln(1 + (N - n_t + 0,5) / (n_t + 0,5)), luôn dương.

Quy tắc phá hòa cố định: điểm cao đứng trước, cùng điểm thì docID nhỏ đứng trước.

Mỗi đoạn chỉ mục được chia thành các cửa sổ gồm 2^shift docID liền nhau. Với đơn vị t và cửa sổ W, b(t, W)
là cận trên của w(t, d) với mọi d trong W, còn b(W) là tổng các b(t, W). Gọi theta là điểm của kết quả
kém nhất trong k kết quả đang giữ (chưa đủ k thì là âm vô cùng). Hai phép cắt tỉa:

* b(W) < theta: bỏ qua cả cửa sổ mà không đọc danh sách nào;
* trong cửa sổ còn lại, WAND (Broder và cộng sự 2003) với các cận b(t, W): bỏ qua mọi tài liệu mà tổng
  cận của các đơn vị có mặt trong nó nhỏ hơn theta.

Tài liệu bị bỏ có điểm nhỏ hơn theta, và theta không bao giờ giảm, nên kết quả đúng với mọi thứ tự xét
cửa sổ (Định lý 5.2). Vì vậy vài cửa sổ có b(W) lớn nhất được xét trước để theta lên cao sớm. Cận theo khối
là ý của Ding và Suel (2011); nếu cả đoạn chỉ là một cửa sổ thì đây chính là WAND gốc.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal

import numpy as np
from numba import njit

from .bits import U, kernel, next_one, skip_ones
from .elias_fano import ef_bits, ef_low_width, ef_next_geq, ef_value
from .index import Snapshot
from .segment import K1, B, Block, Segment, length_constants

Model = Literal["bm25", "tfidf"]
WINDOW_SHIFT = 4  # mỗi cửa sổ 16 docID
FIRST_WINDOWS = 32  # xét trước ít nhất từng này cửa sổ có cận lớn nhất; k lớn hơn thì lấy k cửa sổ

# Cận trên được nới một chút để sai số làm tròn khi cộng số thực không làm WAND bỏ sót.
_SLACK = 1.0 + 1e-9


@dataclass(frozen=True)
class Unit:
    """Một đơn vị tính điểm: một từ, một nhóm biến thể hoặc một cụm từ."""

    label: str
    df: float  # số tài liệu khớp; với nhóm chịu lỗi, mỗi tài liệu được đếm theo trọng số
    blocks: tuple[Block | None, ...]  # một khối cho mỗi đoạn, None nếu không xuất hiện
    scale: int = 1  # tần suất lưu trong khối bằng ``scale`` lần tần suất thật


@dataclass(frozen=True)
class TopK:
    docs: np.ndarray
    scores: np.ndarray
    scored: int  # số tài liệu được chấm điểm trọn vẹn


def idf(model: Model, n_docs: int, df: float) -> float:
    if df <= 0:
        return 0.0
    if model == "bm25":
        return math.log(1.0 + (n_docs - df + 0.5) / (df + 0.5))
    return math.log(n_docs / df)


def weights(snapshot: Snapshot, units: list[Unit], model: Model) -> np.ndarray:
    return np.array([idf(model, snapshot.n_docs, u.df) for u in units], dtype=np.float64)


@kernel
def _add_limits(peaks, factor, ratio, cap, limits, totals):
    """limits[w] = cận trên của w(t, d) trong cửa sổ w, âm nếu t vắng mặt; cộng dồn vào totals."""
    for w in range(peaks.size):
        if peaks[w] > 0.0:
            limits[w] = factor * min(cap, peaks[w] * ratio)
            totals[w] += limits[w]
        else:
            limits[w] = -1.0


def window_limits(
    segment: Segment, units: list[tuple[Block, float, int]], model: Model, avgdl: float, shift: int
) -> tuple[np.ndarray, np.ndarray]:
    """b(t, W) của từng đơn vị (hàng) trong từng cửa sổ (cột), và b(W).

    Đỉnh trong đoạn tính theo độ dài trung bình của riêng đoạn. Nếu độ dài trung bình của cả kho lớn hơn,
    độ bão hòa tăng không quá tỷ số giữa hai số đó; nhỏ hơn thì không tăng (Bổ đề 5.1).
    """
    bm25 = model == "bm25"
    ratio = max(1.0, avgdl / segment.avgdl) if bm25 and segment.avgdl else 1.0
    n_windows = ((segment.span - 1) >> shift) + 1
    limits, totals = np.empty((len(units), n_windows)), np.zeros(n_windows)
    for r, (block, weight, scale) in enumerate(units):
        factor = weight * (K1 + 1.0 if bm25 else 1.0) * _SLACK
        peaks = segment.peaks(block, bm25, scale, shift)
        _add_limits(peaks, factor, ratio, 1.0 if bm25 else math.inf, limits[r], totals)
    return limits, totals


# --------------------------------------------------------------------------------------
# Đống nhị phân giữ k kết quả tốt nhất; gốc là kết quả kém nhất
# --------------------------------------------------------------------------------------


@kernel
def _worse(score_a, doc_a, score_b, doc_b):
    return score_a < score_b or (score_a == score_b and doc_a > doc_b)


@kernel
def _offer(scores, docs, size, score, doc):
    """Xét một tài liệu chưa có trong đống; trả về số phần tử của đống."""
    k = scores.size
    if size < k:
        i = size
        size += 1
        while i > 0:
            parent = (i - 1) >> 1
            if not _worse(score, doc, scores[parent], docs[parent]):
                break
            scores[i] = scores[parent]
            docs[i] = docs[parent]
            i = parent
    else:
        if not _worse(scores[0], docs[0], score, doc):
            return size
        i = 0
        while True:
            c = 2 * i + 1
            if c >= k:
                break
            if c + 1 < k and _worse(scores[c + 1], docs[c + 1], scores[c], docs[c]):
                c += 1
            if not _worse(scores[c], docs[c], score, doc):
                break
            scores[i] = scores[c]
            docs[i] = docs[c]
            i = c
    scores[i] = score
    docs[i] = doc
    return size


# --------------------------------------------------------------------------------------
# Con trỏ trên danh sách nén. Hàng r của ``cur`` là trạng thái của đơn vị r.
# --------------------------------------------------------------------------------------

DOC, IDX, POS, LOW, HIGH, WIDTH, N = range(7)
TF_IDX, TF_POS, TF_LOW, TF_HIGH, TF_WIDTH, OPENED = range(7, 13)
_COLUMNS = 13


@njit(cache=True)
def _open_cursors(words, offsets, df, cf, span):
    cur = np.zeros((df.size, _COLUMNS), dtype=np.int64)
    for r in range(df.size):
        n = df[r]
        width = ef_low_width(n, span)
        tf_low = offsets[r] + ef_bits(n, span)
        tf_width = ef_low_width(n, cf[r])
        cur[r, LOW] = offsets[r]
        cur[r, HIGH] = offsets[r] + n * width
        cur[r, WIDTH] = width
        cur[r, N] = n
        cur[r, TF_LOW] = tf_low
        cur[r, TF_HIGH] = tf_low + n * tf_width
        cur[r, TF_WIDTH] = tf_width
        cur[r, POS] = next_one(words, cur[r, HIGH])
        cur[r, DOC] = ef_value(words, cur[r, LOW], cur[r, HIGH], width, 0, cur[r, POS])
        cur[r, TF_POS] = next_one(words, cur[r, TF_HIGH])
    return cur


@kernel
def _seek(words, cur, r, span, x):
    """Đưa con trỏ r tới tài liệu nhỏ nhất >= x (bằng span nếu hết)."""
    i, p, value = ef_next_geq(
        words, cur[r, LOW], cur[r, HIGH], cur[r, WIDTH], cur[r, N], span, cur[r, IDX], cur[r, POS], x
    )
    cur[r, IDX] = i
    cur[r, POS] = p
    cur[r, DOC] = value


@kernel
def _tf(words, cur, r):
    """tf tại vị trí hiện tại của con trỏ r: hiệu hai tổng cộng dồn kề nhau."""
    i = cur[r, IDX]
    j = cur[r, TF_IDX]
    p = cur[r, TF_POS]
    low, high, width = cur[r, TF_LOW], cur[r, TF_HIGH], cur[r, TF_WIDTH]
    before = -1
    if j < i - 1:
        p = skip_ones(words, p + 1, i - 1 - j)
        j = i - 1
    if j == i - 1:
        before = ef_value(words, low, high, width, j, p)
        p = next_one(words, p + 1)
    value = ef_value(words, low, high, width, i, p)
    cur[r, TF_IDX] = i
    cur[r, TF_POS] = p
    return value - before


@kernel
def _weight(weight, tf, scale, length, gain):
    """w(t, d) khi tf được lưu nhân ``scale``: chia cả tử và mẫu của BM25 cho scale."""
    if gain > 0.0:
        return weight * tf * gain / (tf + scale * length)
    return weight * tf / scale


@kernel
def _score(words, cur, d, span, c0, c1, doc_len, weight, scale, gain):
    """Điểm của tài liệu d, cộng theo thứ tự đơn vị cố định; các con trỏ đang ở d bước qua d."""
    score = 0.0
    length = c0 + c1 * doc_len[d]
    for r in range(weight.size):
        if cur[r, DOC] == d:
            score += _weight(weight[r], _tf(words, cur, r), scale[r], length, gain)
            _seek(words, cur, r, span, d + 1)
    return score


@kernel
def _wand(
    words, cur, wanted, shift, limits, totals, order,
    span, base, doc_len, live, weight, scale, c0, c1, gain, scores, docs, size,
):  # fmt: skip
    """Xét các cửa sổ ``wanted`` (tăng dần) của một đoạn; ``size`` là số phần tử đang có trong đống.

    ``gain`` = k1 + 1 với BM25, 0 với TF-IDF. Trả về (số phần tử của đống, số tài liệu đã chấm).

    Bất biến đầu mỗi vòng trong: đống là k kết quả tốt nhất trong mọi tài liệu của các cửa sổ đã xét và
    mọi tài liệu của cửa sổ này nhỏ hơn tất cả các con trỏ.
    """
    k = scores.size
    scored = 0
    for w in wanted:
        if size == k and totals[w] < scores[0]:
            continue
        start = w << shift
        stop = min(span, start + (1 << shift))
        m = 0
        for r in range(weight.size):
            if limits[r, w] >= 0.0:  # đơn vị có mặt trong cửa sổ
                if cur[r, DOC] < start:
                    _seek(words, cur, r, span, start)
                order[m] = r
                m += 1
        while True:
            # Xếp các đơn vị theo tài liệu hiện tại (chèn trực tiếp, vì thứ tự gần như có sẵn).
            for a in range(1, m):
                r = order[a]
                b = a - 1
                while b >= 0 and cur[order[b], DOC] > cur[r, DOC]:
                    order[b + 1] = order[b]
                    b -= 1
                order[b + 1] = r
            # Trục: vị trí đầu tiên mà tổng cận trên đạt ngưỡng.
            threshold = scores[0] if size == k else -1.0
            total = 0.0
            pivot = -1
            for a in range(m):
                r = order[a]
                if cur[r, DOC] >= stop:
                    break
                total += limits[r, w]
                if total >= threshold:
                    pivot = a
                    break
            if pivot < 0:
                break
            d = cur[order[pivot], DOC]
            if cur[order[0], DOC] < d:
                # Tài liệu nhỏ hơn d chỉ chứa các đơn vị đứng trước trục: tổng cận dưới ngưỡng.
                for a in range(pivot):
                    if cur[order[a], DOC] < d:
                        _seek(words, cur, order[a], span, d)
                continue
            score = _score(words, cur, d, span, c0, c1, doc_len, weight, scale, gain)
            g = base + d
            if (live[g >> 6] >> U(g & 63)) & U(1):
                scored += 1
                size = _offer(scores, docs, size, score, g)
    return size, scored


@kernel
def _exhaustive(words, cur, span, base, doc_len, live, weight, scale, c0, c1, gain, scores, docs, size):
    """Chấm mọi tài liệu chứa ít nhất một đơn vị, để đối chứng với ``_wand``."""
    scored = 0
    while True:
        d = span
        for r in range(weight.size):
            d = min(d, cur[r, DOC])
        if d >= span:
            return size, scored
        score = _score(words, cur, d, span, c0, c1, doc_len, weight, scale, gain)
        g = base + d
        if (live[g >> 6] >> U(g & 63)) & U(1):
            scored += 1
            size = _offer(scores, docs, size, score, g)


@njit(cache=True)
def _collect_tf(words, offsets, df, cf, span, docs):
    """Ma trận tf[đơn vị, tài liệu] cho một danh sách tài liệu tăng ngặt (tính từ base)."""
    out = np.zeros((df.size, docs.size), dtype=np.int32)
    cur = _open_cursors(words, offsets, df, cf, span)
    for r in range(df.size):
        for j in range(docs.size):
            d = np.int64(docs[j])
            _seek(words, cur, r, span, d)
            if cur[r, DOC] >= span:
                break
            if cur[r, DOC] == d:
                out[r, j] = _tf(words, cur, r)
    return out


def _pack(blocks: list[Block]) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Nối các khối nén vào một mảng từ máy để hạt nhân chỉ nhận một mảng."""
    starts = np.cumsum([0] + [block.words.size for block in blocks])
    words = np.concatenate([block.words for block in blocks])
    offsets = 64 * starts[:-1] + np.array([block.offset for block in blocks], dtype=np.int64)
    df = np.array([block.df for block in blocks], dtype=np.int64)
    cf = np.array([block.cf for block in blocks], dtype=np.int64)
    return words, offsets, df, cf


def top_k(
    snapshot: Snapshot,
    units: list[Unit],
    k: int,
    model: Model = "bm25",
    method: Literal["wand", "exhaustive"] = "wand",
    shift: int = WINDOW_SHIFT,
) -> TopK:
    """k tài liệu điểm cao nhất trong số các tài liệu chứa ít nhất một đơn vị."""
    scores = np.empty(max(k, 0), dtype=np.float64)
    docs = np.empty(max(k, 0), dtype=np.int64)
    size = scored = 0
    all_weights = weights(snapshot, units, model).tolist()
    avgdl = snapshot.avgdl
    c0, c1 = length_constants(avgdl) if model == "bm25" else (0.0, 0.0)
    gain = K1 + 1.0 if model == "bm25" else 0.0
    for s, segment in enumerate(snapshot.segments if k > 0 else ()):
        present = [
            (block, w, unit.scale)
            for unit, w in zip(units, all_weights, strict=True)
            if (block := unit.blocks[s]) is not None
        ]
        if not present:
            continue
        packed = _pack([block for block, _, _ in present])
        fixed = (
            segment.span, segment.base, segment.doc_len, snapshot.live.words,
            np.array([w for _, w, _ in present]), np.array([float(x) for _, _, x in present]),
            c0, c1, gain, scores, docs,
        )  # fmt: skip
        if method == "exhaustive":
            size, count = _exhaustive(packed[0], _open_cursors(*packed, segment.span), *fixed, size)
            scored += count
            continue
        limits, totals = window_limits(segment, present, model, avgdl, shift)
        order = np.empty(len(present), dtype=np.int64)
        # Lượt đầu: các cửa sổ có cận lớn nhất. Lượt sau: mọi cửa sổ còn đủ sức vượt ngưỡng.
        first = min(max(FIRST_WINDOWS, k), totals.size)
        wanted = np.sort(np.argpartition(-totals, first - 1)[:first])
        for _ in range(2):
            cursors = _open_cursors(*packed, segment.span)
            size, count = _wand(packed[0], cursors, wanted, shift, limits, totals, order, *fixed, size)
            scored += count
            totals[wanted] = -math.inf
            wanted = np.flatnonzero(totals >= (scores[0] if size == k else 0.0))
    ranked = np.lexsort((docs[:size], -scores[:size]))
    return TopK(docs[:size][ranked], scores[:size][ranked], int(scored))


def tf_matrix(snapshot: Snapshot, units: list[Unit], docs: np.ndarray) -> np.ndarray:
    """tf của từng đơn vị (hàng) trong từng tài liệu (cột); docs tăng ngặt."""
    out = np.zeros((len(units), docs.size), dtype=np.float64)
    for s, segment in enumerate(snapshot.segments):
        low, high = np.searchsorted(docs, (segment.base, segment.base + segment.span))
        rows = [r for r, unit in enumerate(units) if unit.blocks[s] is not None]
        if low == high or not rows:
            continue
        packed = _pack([block for r in rows if (block := units[r].blocks[s]) is not None])
        out[rows, low:high] = _collect_tf(*packed, segment.span, docs[low:high] - segment.base)
    return out / np.array([[unit.scale] for unit in units]) if units else out


def doc_lengths(snapshot: Snapshot, docs: np.ndarray) -> np.ndarray:
    out = np.zeros(docs.size, dtype=np.int64)
    for segment in snapshot.segments:
        low, high = np.searchsorted(docs, (segment.base, segment.base + segment.span))
        out[low:high] = segment.doc_len[docs[low:high] - segment.base]
    return out


def score_parts(snapshot: Snapshot, units: list[Unit], docs: np.ndarray, model: Model) -> np.ndarray:
    """w(t, d) của từng đơn vị (hàng) trong từng tài liệu (cột); docs tăng ngặt."""
    tf = tf_matrix(snapshot, units, docs)
    weight = weights(snapshot, units, model)[:, None]
    if model == "tfidf":
        return np.asarray(weight * tf)
    length = K1 * (1.0 - B) + K1 * B / (snapshot.avgdl or 1.0) * doc_lengths(snapshot, docs)
    return np.asarray(weight * tf * (K1 + 1.0) / (tf + length))


def score_all(snapshot: Snapshot, units: list[Unit], docs: np.ndarray, model: Model) -> np.ndarray:
    """Điểm của mọi tài liệu trong ``docs`` (tăng ngặt); dùng để xếp hạng kết quả Boole."""
    return np.asarray(score_parts(snapshot, units, docs, model).sum(axis=0))


def best_first(docs: np.ndarray, scores: np.ndarray, k: int) -> np.ndarray:
    """Chỉ số của k tài liệu đầu theo (điểm giảm, docID tăng)."""
    if 0 < k < docs.size:
        # Lọc theo điểm thứ k trước (O(n)), giữ mọi tài liệu cùng điểm, rồi mới sắp xếp.
        threshold = np.partition(scores, docs.size - k)[docs.size - k]
        candidates = np.flatnonzero(scores >= threshold)
    else:
        candidates = np.arange(docs.size)
    return candidates[np.lexsort((docs[candidates], -scores[candidates]))][:k]
