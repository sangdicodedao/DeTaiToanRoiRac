"""Đoạn chỉ mục bất biến: danh sách tài liệu, tần suất và vị trí, tất cả nén Elias-Fano.

Với mỗi từ t xuất hiện trong các tài liệu d_0 < d_1 < ... < d_{df-1}, đoạn lưu nối tiếp ba dãy
tăng ngặt (theo Vigna 2013, "Quasi-succinct indices"):

1. tài liệu:  d_i - base, trong [0, span);
2. tần suất:  S_i - 1 với S_i = tf_0 + ... + tf_i, trong [0, cf);
3. vị trí:    vị trí cộng dồn qua các tài liệu; tài liệu sau bắt đầu ngay sau vị trí cuối
              của tài liệu trước.

Nhờ tổng cộng dồn, tf_i là hiệu của hai phần tử kề nhau, và vị trí của t trong d_i là đoạn
[S_{i-1}, S_i) của dãy thứ ba. Kích thước ba dãy suy ra từ (df, cf, pos_total) nên không cần
lưu con trỏ tới đầu danh sách.
"""

from __future__ import annotations

import itertools
import zlib
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path
from typing import Any, BinaryIO

import numpy as np
from numba import njit

from .bits import U, kernel, next_one, skip_ones
from .bitset import BitSet
from .elias_fano import ef_bits, ef_decode, ef_intersect, ef_low_width, ef_next_geq, ef_put, ef_value
from .files import write_whole
from .fm_index import FMIndex, matches
from .setops import gallop_geq, union_merge
from .textproc import TOKEN_RE, canonical, normalize_text, strip_diacritics
from .vbyte import decode_numbers, encode_numbers

K1 = 1.2
B = 0.75


# --------------------------------------------------------------------------------------
# Ghi: từ các lần xuất hiện (tài liệu, vị trí) đã xếp theo (từ, tài liệu, vị trí) sang bit
# --------------------------------------------------------------------------------------


@njit(cache=True)
def _scatter(ids, doc_start, rel_docs, start):
    """Sắp xếp đếm theo từ; vì quét theo thứ tự (tài liệu, vị trí) nên mỗi nhóm tự có thứ tự."""
    cursor = start[:-1].copy()
    docs = np.empty(ids.size, dtype=np.int32)
    poss = np.empty(ids.size, dtype=np.int32)
    for d in range(rel_docs.size):
        for k in range(doc_start[d], doc_start[d + 1]):
            slot = cursor[ids[k]]
            docs[slot] = rel_docs[d]
            poss[slot] = k - doc_start[d]
            cursor[ids[k]] = slot + 1
    return docs, poss


@kernel
def _term_shape(docs, poss, s, e):
    """(df, tập nền của dãy vị trí cộng dồn) của các lần xuất hiện [s, e)."""
    df = 0
    total = np.int64(0)
    for k in range(s, e):
        if k + 1 == e or docs[k + 1] != docs[k]:
            df += 1
            total += np.int64(poss[k]) + 1
    return df, total


@kernel
def _encode_term(words, bit, docs, poss, s, e, df, span, total):
    """Ghi ba dãy của một từ tại vị trí ``bit``."""
    cf = e - s
    doc_width = ef_low_width(df, span)
    doc_high = bit + df * doc_width
    tf_low = bit + ef_bits(df, span)
    tf_width = ef_low_width(df, cf)
    tf_high = tf_low + df * tf_width
    pos_low = tf_low + ef_bits(df, cf)
    pos_width = ef_low_width(cf, total)
    pos_high = pos_low + cf * pos_width
    i = 0
    base = np.int64(0)
    for k in range(s, e):
        ef_put(words, pos_low, pos_high, pos_width, k - s, base + poss[k])
        if k + 1 == e or docs[k + 1] != docs[k]:
            ef_put(words, bit, doc_high, doc_width, i, np.int64(docs[k]))
            ef_put(words, tf_low, tf_high, tf_width, i, k - s)
            base += np.int64(poss[k]) + 1
            i += 1


@kernel
def _shapes(start, docs, poss, df, pos_total):
    for t in range(df.size):
        df[t], pos_total[t] = _term_shape(docs, poss, start[t], start[t + 1])


@kernel
def _encode_all(words, offsets, start, docs, poss, df, span, pos_total):
    for t in range(df.size):
        _encode_term(words, offsets[t], docs, poss, start[t], start[t + 1], df[t], span, pos_total[t])


@njit(cache=True)
def term_offsets(df, cf, pos_total, span):
    """Vị trí bit bắt đầu của từng từ, suy ra từ kích thước Elias-Fano."""
    out = np.empty(df.size + 1, dtype=np.int64)
    bit = 0
    for t in range(df.size):
        out[t] = bit
        n = np.int64(df[t])
        bit += ef_bits(n, span) + ef_bits(n, cf[t]) + ef_bits(cf[t], pos_total[t])
    out[df.size] = bit
    return out


# --------------------------------------------------------------------------------------
# Đọc
# --------------------------------------------------------------------------------------


@njit(cache=True)
def decode_docs(words, offset, df, span, base):
    out = np.empty(df, dtype=np.int32)
    ef_decode(words, offset, df, span, out)
    for i in range(df):
        out[i] += base
    return out


@njit(cache=True)
def decode_tfs(words, offset, df, cf, span):
    out = np.empty(df, dtype=np.int32)
    ef_decode(words, offset + ef_bits(df, span), df, cf, out)
    previous = np.int64(-1)
    for i in range(df):
        current = np.int64(out[i])
        out[i] = current - previous
        previous = current
    return out


@njit(cache=True)
def _union_docs(words, offsets, df, span, tids):
    """Xâu bit tập các tài liệu (tính từ base) chứa ít nhất một từ trong ``tids``."""
    marks = np.zeros((span + 63) >> 6, dtype=np.uint64)
    for t in tids:
        docs = decode_docs(words, offsets[t], np.int64(df[t]), span, 0)
        for i in range(docs.size):
            marks[docs[i] >> 6] |= U(1) << U(docs[i] & 63)
    return marks


@njit(cache=True)
def _add_frequencies(words, offsets, df, cf, span, tids, factors, counts, best):
    """Với mỗi từ: counts[d] += hệ số * tf và best[d] = max(best[d], hệ số) trên mọi tài liệu d chứa nó."""
    for k in range(tids.size):
        t = tids[k]
        docs = decode_docs(words, offsets[t], np.int64(df[t]), span, 0)
        tfs = decode_tfs(words, offsets[t], np.int64(df[t]), cf[t], span)
        for i in range(docs.size):
            d = docs[i]
            counts[d] += factors[k] * tfs[i]
            best[d] = max(best[d], factors[k])


@kernel
def _occurrences(words, offset, df, cf, pos_total, span, wanted, place, out):
    """Ghi place[w] + vị trí của mọi lần từ xuất hiện trong tài liệu wanted[w]; trả về số lần.

    ``wanted`` tăng ngặt, tính từ base. Hai danh sách tài liệu đuổi nhau bằng bước nhảy nên chi phí theo danh sách
    ngắn hơn; ba con trỏ trên dữ liệu nén chỉ tiến.
    """
    doc_width = ef_low_width(df, span)
    doc_high = offset + df * doc_width
    tf_low = offset + ef_bits(df, span)
    tf_width = ef_low_width(df, cf)
    tf_high = tf_low + df * tf_width
    pos_low = tf_low + ef_bits(df, cf)
    pos_width = ef_low_width(cf, pos_total)
    pos_high = pos_low + cf * pos_width

    size = 0
    i = 0
    p = next_one(words, doc_high)
    ti = 0
    tp = next_one(words, tf_high)
    qi = 0
    qp = next_one(words, pos_high)
    w = 0
    while w < wanted.size:
        d = np.int64(wanted[w])
        i, p, value = ef_next_geq(words, offset, doc_high, doc_width, df, span, i, p, d)
        if i >= df:
            break
        if value != d:
            w = gallop_geq(wanted, w, value)
            continue
        first = 0
        if i > 0:
            if i - 1 > ti:
                tp = skip_ones(words, tp + 1, i - 1 - ti)
                ti = i - 1
            if ti == i - 1:
                first = ef_value(words, tf_low, tf_high, tf_width, ti, tp) + 1
        if i > ti:
            tp = next_one(words, tp + 1)
            ti = i
        last = ef_value(words, tf_low, tf_high, tf_width, ti, tp) + 1
        shift = 0
        if first > 0:
            if first - 1 > qi:
                qp = skip_ones(words, qp + 1, first - 1 - qi)
                qi = first - 1
            shift = ef_value(words, pos_low, pos_high, pos_width, qi, qp) + 1
        for k in range(first, last):
            if k > qi:
                qp = next_one(words, qp + 1)
                qi = k
            out[size] = place[w] + ef_value(words, pos_low, pos_high, pos_width, k, qp) - shift
            size += 1
        w += 1
    return size


@njit(cache=True)
def _addresses(words, offsets, df, cf, pos_total, span, token_start, doc_len, tids, wanted):
    """Địa chỉ (tăng ngặt) của các từ ``tids``, đôi một khác nhau, ở các tài liệu ``wanted`` (tính từ base).

    Mỗi âm tiết của các tài liệu ấy ứng với một bit; đánh dấu theo từng từ rồi đọc các bit theo thứ tự, nên hợp của
    bao nhiêu từ cũng chỉ tốn O(số chỗ khớp + số âm tiết / 64). Chỉ có một từ thì khỏi cần xâu bit.
    """
    place = np.empty(wanted.size + 1, dtype=np.int64)
    place[0] = 0
    for w in range(wanted.size):
        place[w + 1] = place[w] + doc_len[wanted[w]]
    total = place[wanted.size]
    room = np.int64(0)
    for t in tids:
        room = max(room, min(cf[t], total))
    found = np.empty(room, dtype=np.int64)
    size = np.int64(0)
    marks = np.zeros((total + 63) >> 6 if tids.size > 1 else 0, dtype=np.uint64)
    for t in tids:
        count = _occurrences(
            words, offsets[t], np.int64(df[t]), cf[t], pos_total[t], span, wanted, place, found
        )  # fmt: skip
        size += count
        if tids.size > 1:
            for k in range(count):
                marks[found[k] >> 6] |= U(1) << U(found[k] & 63)
    out = np.empty(size, dtype=np.int32)
    w = 0
    at = np.int64(-1)
    for k in range(size):
        at = next_one(marks, at + 1) if tids.size > 1 else found[k]
        while at >= place[w + 1]:
            w += 1
        out[k] = token_start[wanted[w]] + at - place[w]
    return out


@njit(cache=True)
def _docs_at(addresses, token_start):
    docs = np.empty(addresses.size, dtype=np.int32)
    counts = np.zeros(addresses.size, dtype=np.int32)
    size = 0
    after = 0  # số tài liệu bắt đầu trước hoặc tại địa chỉ đang xét
    for i in range(addresses.size):
        after = gallop_geq(token_start, after, addresses[i] + 1)
        if size == 0 or docs[size - 1] != after - 1:
            docs[size] = after - 1
            size += 1
        counts[size - 1] += 1
    return docs[:size].copy(), counts[:size].copy()


@dataclass(frozen=True)
class Block:
    """Danh sách (tài liệu, tần suất) nén của một đơn vị tính điểm trong một đoạn."""

    words: np.ndarray
    offset: int
    df: int
    cf: int
    tid: int = -1  # số hiệu từ trong đoạn, âm nếu là danh sách tạm


@kernel
def _encode_block(words, docs, tfs, span, cf):
    df = docs.size
    doc_width = ef_low_width(df, span)
    tf_low = ef_bits(df, span)
    tf_width = ef_low_width(df, cf)
    total = np.int64(0)
    for i in range(df):
        total += np.int64(tfs[i])
        ef_put(words, 0, df * doc_width, doc_width, i, np.int64(docs[i]))
        ef_put(words, tf_low, tf_low + df * tf_width, tf_width, i, total - 1)


@kernel
def _fill_peaks(words, offset, df, cf, span, doc_len, saturating, scale, c0, c1, shift, out):
    """out[w] = giá trị lớn nhất trong cửa sổ w của tf / (tf + scale * K_d), hoặc của tf / scale."""
    doc_width = ef_low_width(df, span)
    doc_high = offset + df * doc_width
    tf_low = offset + ef_bits(df, span)
    tf_width = ef_low_width(df, cf)
    tf_high = tf_low + df * tf_width
    p = doc_high - 1
    q = tf_high - 1
    before = -1
    for i in range(df):
        p = next_one(words, p + 1)
        q = next_one(words, q + 1)
        d = ef_value(words, offset, doc_high, doc_width, i, p)
        after = ef_value(words, tf_low, tf_high, tf_width, i, q)
        tf = after - before
        before = after
        value = tf / (tf + scale * (c0 + c1 * doc_len[d])) if saturating else tf / scale
        out[d >> shift] = max(out[d >> shift], value)


next_uid = itertools.count(1).__next__


class Segment:
    """Một đoạn chỉ mục phủ các docID trong [base, base + span)."""

    def __init__(
        self,
        base: int,
        doc_len: np.ndarray,
        n_docs: int,
        terms: list[str],
        df: np.ndarray,
        cf: np.ndarray,
        pos_total: np.ndarray,
        words: np.ndarray,
    ) -> None:
        self.uid = next_uid()  # phân biệt các đoạn trong một tiến trình
        self.base = base
        self.span = int(doc_len.size)
        self.doc_len = doc_len
        self.n_docs = n_docs
        self.terms = terms
        self.vocab = {term: i for i, term in enumerate(terms)}
        self.df = df
        self.cf = cf
        self.pos_total = pos_total
        self.words = words
        self.offsets = term_offsets(df, cf, pos_total, self.span)
        self.file_name: str | None = None  # tên tệp nếu đoạn đã được lưu
        self._peaks: dict[tuple[int, bool, int, int], np.ndarray] = {}

    @cached_property
    def n_tokens(self) -> int:
        return int(self.cf.sum())

    @cached_property
    def n_terms(self) -> int:
        return len(self.terms)

    @property
    def avgdl(self) -> float:
        return self.n_tokens / self.n_docs if self.n_docs else 0.0

    @cached_property
    def fold_map(self) -> dict[str, list[str]]:
        """Từ không dấu -> các từ có dấu tương ứng (không gồm chính nó)."""
        result: dict[str, list[str]] = {}
        for term in self.terms:
            if not term.isascii():
                bare = strip_diacritics(term)
                if bare != term:
                    result.setdefault(bare, []).append(term)
        return result

    @cached_property
    def patterns(self) -> tuple[FMIndex, np.ndarray]:
        """Chỉ mục FM trên dạng bỏ dấu của các từ, kèm số hiệu của từ đứng ở từng chỗ trong chỉ mục ấy."""
        bare = [strip_diacritics(term) for term in self.terms]
        order = sorted(range(len(bare)), key=bare.__getitem__)
        return FMIndex.of([bare[tid] for tid in order]), np.array(order, dtype=np.int32)

    def candidates(self, pattern: str) -> list[str]:
        """Một nhóm từ có đủ mọi từ mà dạng bỏ dấu khớp ``pattern``."""
        index, tids = self.patterns
        return [self.terms[tid] for tid in tids[index.candidates(pattern)].tolist()]

    def matching(self, pattern: str, unaccented: bool) -> list[str]:
        """Các từ khớp một mẫu có dấu *; ``unaccented`` thì chỉ so dạng bỏ dấu.

        Từ khớp mẫu thì dạng bỏ dấu của nó khớp mẫu bỏ dấu (Mệnh đề 8.4), nên một chỉ mục dùng cho cả hai cách so.
        """
        found = self.candidates(strip_diacritics(pattern))
        return [term for term in found if matches(pattern, strip_diacritics(term) if unaccented else term)]

    def warm_up(self) -> None:
        """Dựng trước bảng bỏ dấu, chỉ mục FM và địa chỉ."""
        _ = self.fold_map, self.patterns, self.token_start

    @cached_property
    def token_start(self) -> np.ndarray:
        """Địa chỉ của âm tiết đầu mỗi tài liệu; giữa hai tài liệu chừa một ô trống.

        Ô trống bảo đảm không có dãy địa chỉ liên tiếp nào vắt qua hai tài liệu.
        """
        start = np.zeros(self.span, dtype=np.int64)
        np.cumsum(self.doc_len[:-1].astype(np.int64) + 1, out=start[1:])
        if self.span and start[-1] + int(self.doc_len[-1]) >= 2**31 - 1:
            raise OverflowError("đoạn chỉ mục quá lớn cho địa chỉ 32 bit")
        return start.astype(np.int32)

    def words_for(self, tids: Iterable[int]) -> np.ndarray:
        """Mảng từ máy, trong đó dãy tài liệu và dãy tần suất của các từ ``tids`` đã có đủ.

        Mọi hàm đọc đều lấy mảng qua đây, nên bản trực tuyến chỉ cần thay hàm này để tải dần phần còn thiếu.
        """
        return self.words

    def docs(self, tid: int) -> np.ndarray:
        """docID toàn cục của mọi tài liệu chứa từ (kể cả tài liệu đã đánh dấu xóa)."""
        return decode_docs(self.words_for([tid]), self.offsets[tid], int(self.df[tid]), self.span, self.base)

    def docs_of_any(self, tids: list[int]) -> np.ndarray:
        """Hợp danh sách tài liệu của nhiều từ, tính trong phạm vi đoạn."""
        if len(tids) <= 2:
            lists = [self.docs(tid) for tid in tids]
            return lists[0] if len(lists) == 1 else union_merge(*lists)
        marks = _union_docs(self.words_for(tids), self.offsets, self.df, self.span, np.array(tids, dtype=np.int64))
        return BitSet(self.span, marks).to_sorted() + np.int32(self.base)

    def intersect(self, tid: int, docs: np.ndarray) -> np.ndarray:
        """Các tài liệu của ``docs`` (docID toàn cục, thuộc đoạn này) có chứa từ, tìm ngay trên danh sách nén."""
        return ef_intersect(self.words_for([tid]), self.offsets[tid], int(self.df[tid]), self.span, self.base, docs)

    def frequencies(self, tid: int) -> np.ndarray:
        return decode_tfs(self.words_for([tid]), self.offsets[tid], int(self.df[tid]), int(self.cf[tid]), self.span)

    def addresses(self, tids: list[int], wanted: np.ndarray) -> np.ndarray:
        """Địa chỉ của các từ ``tids`` trong những tài liệu ``wanted`` (docID toàn cục), đều tăng ngặt."""
        return _addresses(
            self.words, self.offsets, self.df, self.cf, self.pos_total, self.span, self.token_start,
            self.doc_len, np.array(tids, dtype=np.int64), wanted - np.int32(self.base),
        )  # fmt: skip

    def locate(self, addresses: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Đổi từng địa chỉ sang (docID, số thứ tự âm tiết trong tài liệu)."""
        docs = np.searchsorted(self.token_start, addresses, side="right") - 1
        return docs + self.base, addresses - self.token_start[docs]

    def block(self, tid: int) -> Block:
        """Lát cắt chứa dãy tài liệu và dãy tần suất của một từ, kèm một từ máy đệm (không sao chép)."""
        start = int(self.offsets[tid])
        df, cf = int(self.df[tid]), int(self.cf[tid])
        stop = start + int(ef_bits(df, self.span)) + int(ef_bits(df, cf))
        return Block(self.words_for([tid])[start >> 6 : ((stop + 63) >> 6) + 1], start & 63, df, cf, tid)

    def group(self, members: list[tuple[int, int]]) -> tuple[np.ndarray, np.ndarray]:
        """Gộp nhiều từ (tid, hệ số): theo từng tài liệu, tổng hệ số * tf và hệ số lớn nhất."""
        counts = np.zeros(self.span, dtype=np.int32)
        best = np.zeros(self.span, dtype=np.int32)
        tids, factors = np.array(members, dtype=np.int64).reshape(-1, 2).T.copy()
        words = self.words_for(tids.tolist())
        _add_frequencies(words, self.offsets, self.df, self.cf, self.span, tids, factors, counts, best)
        return counts, best

    def make_block(self, docs: np.ndarray, tfs: np.ndarray) -> Block:
        """Nén một danh sách tạm (nhóm biến thể, cụm từ) để tính điểm như một từ thường."""
        rel = docs - np.int32(self.base)
        cf = int(tfs.sum())
        bits = int(ef_bits(docs.size, self.span)) + int(ef_bits(docs.size, cf))
        words = np.zeros((bits + 63) // 64 + 1, dtype=np.uint64)
        _encode_block(words, rel, tfs, self.span, cf)
        return Block(words, 0, int(docs.size), cf)

    def peaks(self, block: Block, saturating: bool, scale: int, shift: int) -> np.ndarray:
        """Đỉnh của danh sách trong từng cửa sổ 2^shift tài liệu, 0 nếu cửa sổ không có tài liệu nào.

        Đỉnh là độ bão hòa lớn nhất tf / (tf + K_d), với độ dài trung bình là của riêng đoạn này; khi
        ``saturating`` sai thì là tần suất lớn nhất. ``scale`` là số lần tần suất đã được nhân lên.

        Bảng của từ có ít nhất một mục cho mỗi cửa sổ được giữ lại, nên với mỗi mô hình tính điểm, bộ nhớ thêm
        không quá một số thực cho mỗi mục của chỉ mục. Bảng của từ hiếm hơn được tính lại mỗi lần, tốn O(df).
        """
        key = (block.tid, saturating, scale, shift)
        found = self._peaks.get(key)
        if found is None:
            found = np.zeros(((self.span - 1) >> shift) + 1)
            c0, c1 = length_constants(self.avgdl)
            _fill_peaks(
                block.words, block.offset, block.df, block.cf, self.span, self.doc_len, saturating, scale,
                c0, c1, shift, found,
            )  # fmt: skip
            if block.tid >= 0 and block.df >= found.size:
                self._peaks[key] = found
        return found

    def docs_at(self, addresses: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Đổi địa chỉ (tăng ngặt) sang (docID, số địa chỉ rơi vào tài liệu đó)."""
        docs, counts = _docs_at(addresses, self.token_start)
        return docs + np.int32(self.base), counts

    # ---- kích thước và lưu trữ -------------------------------------------------------

    @cached_property
    def sizes(self) -> dict[str, int]:
        """Số bit của ba dãy nén, số mục của các danh sách và số byte của từ điển (mỗi từ thêm một byte ngăn cách)."""
        docs = tfs = 0
        for df, count in zip(*np.unique(self.df, return_counts=True), strict=True):
            docs += int(ef_bits(int(df), self.span)) * int(count)
        pairs, count_pairs = np.unique(np.stack([self.df, self.cf]), axis=1, return_counts=True)
        for (df, cf), count in zip(pairs.T, count_pairs, strict=True):
            tfs += int(ef_bits(int(df), int(cf))) * int(count)
        return {
            "docs": docs,
            "tfs": tfs,
            "positions": int(self.offsets[-1]) - docs - tfs,
            "postings": int(self.df.sum()),
            "dictionary": sum(len(term.encode()) + 1 for term in self.terms),
        }

    def save(self, path: Path) -> None:
        """Ghi một tệp .npz; siêu dữ liệu nén VByte, từ điển nén zlib."""
        meta = np.concatenate([self.df, self.cf, self.pos_total]).astype(np.int64)

        def write(handle: BinaryIO) -> None:
            np.savez(
                handle,
                words=self.words,
                meta=encode_numbers(meta),
                doc_len=encode_numbers(self.doc_len),
                terms=np.frombuffer(zlib.compress("\n".join(self.terms).encode(), 6), dtype=np.uint8),
                header=np.array([self.base, self.span, self.n_docs, len(self.terms)], dtype=np.int64),
            )

        write_whole(path, write)

    @classmethod
    def load(cls, path: Path) -> Segment:
        """Đọc tệp do ``save`` ghi; ném ``ValueError`` nếu tệp hỏng.

        Mỗi mảng trong tệp .npz có mã CRC-32, được thư viện zip kiểm khi đọc hết mảng.
        """
        try:
            # Tự mở tệp: khi nội dung hỏng, np.load(path) để hở tệp và Windows sẽ không cho xóa.
            with open(path, "rb") as handle, np.load(handle, allow_pickle=False) as data:
                base, span, n_docs, n_terms = (int(v) for v in data["header"])
                joined = zlib.decompress(data["terms"].tobytes()).decode()
                terms = joined.split("\n") if n_terms else []
                meta = decode_numbers(data["meta"], 3 * n_terms).reshape(3, n_terms)
                doc_len = decode_numbers(data["doc_len"], span).astype(np.int32)
                segment = cls(
                    base,
                    doc_len,
                    n_docs,
                    terms,
                    meta[0].astype(np.int32),
                    meta[1].copy(),
                    meta[2].copy(),
                    data["words"],
                )
        except Exception as error:  # tệp hỏng làm zipfile, zlib và numpy ném đủ loại ngoại lệ
            raise ValueError(f"tệp chỉ mục hỏng: {path.name}") from error
        if len(segment.terms) != n_terms or segment.words.size * 64 < segment.offsets[-1]:
            raise ValueError(f"tệp chỉ mục hỏng: {path.name}")
        return segment


def length_constants(avgdl: float) -> tuple[float, float]:
    """(c0, c1) sao cho K_d = c0 + c1 * |d| = k1 * (1 - b + b * |d| / avgdl)."""
    return K1 * (1.0 - B), K1 * B / avgdl if avgdl > 0 else 0.0


class _RawVocabulary(dict[str, int]):
    """Dạng gõ thô -> số hiệu từ; chỉ chuẩn hóa lần đầu gặp mỗi dạng."""

    def __init__(self) -> None:
        super().__init__()
        self.term_ids: dict[str, int] = {}

    def __missing__(self, raw: str) -> int:
        tid = self.term_ids.setdefault(canonical(raw), len(self.term_ids))
        self[raw] = tid
        return tid


class SegmentBuilder:
    """Gom tài liệu (docID tăng dần) rồi dựng một đoạn trong O(tổng số âm tiết + |T| log |T|)."""

    def __init__(self) -> None:
        self._raw = _RawVocabulary()
        self._ids: list[np.ndarray] = []
        self.doc_ids: list[int] = []

    def add(self, doc_id: int, text: str) -> int:
        """Thêm một tài liệu, trả về số âm tiết."""
        if doc_id < 0 or (self.doc_ids and doc_id <= self.doc_ids[-1]):
            raise ValueError("docID phải không âm và tăng ngặt")
        raw = TOKEN_RE.findall(normalize_text(text))
        ids = np.fromiter(map(self._raw.__getitem__, raw), dtype=np.int32, count=len(raw))
        self._ids.append(ids)
        self.doc_ids.append(doc_id)
        return len(raw)

    def __len__(self) -> int:
        return len(self.doc_ids)

    def build(self) -> Segment:
        if not self.doc_ids:
            raise ValueError("chưa có tài liệu nào")
        term_ids = self._raw.term_ids
        terms = sorted(term_ids)
        order = np.fromiter((term_ids[t] for t in terms), dtype=np.int64, count=len(terms))
        rank = np.empty(len(terms), dtype=np.int32)
        rank[order] = np.arange(len(terms), dtype=np.int32)

        lengths = np.array([ids.size for ids in self._ids], dtype=np.int64)
        ids = rank[np.concatenate(self._ids)] if lengths.sum() else np.empty(0, dtype=np.int32)
        base = self.doc_ids[0]
        rel_docs = np.array(self.doc_ids, dtype=np.int64) - base
        doc_len = np.zeros(int(rel_docs[-1]) + 1, dtype=np.int32)
        doc_len[rel_docs] = lengths

        cf = np.bincount(ids, minlength=len(terms)).astype(np.int64)
        start = np.concatenate([[0], np.cumsum(cf)]).astype(np.int64)
        doc_start = np.concatenate([[0], np.cumsum(lengths)]).astype(np.int64)
        docs, poss = _scatter(ids, doc_start, rel_docs, start)
        df = np.empty(len(terms), dtype=np.int32)
        pos_total = np.empty(len(terms), dtype=np.int64)
        _shapes(start, docs, poss, df, pos_total)

        span = int(doc_len.size)
        offsets = term_offsets(df, cf, pos_total, span)
        words = np.zeros((int(offsets[-1]) + 63) // 64 + 1, dtype=np.uint64)
        _encode_all(words, offsets, start, docs, poss, df, span, pos_total)
        return Segment(base, doc_len, len(self.doc_ids), terms, df, cf, pos_total, words)


# --------------------------------------------------------------------------------------
# Gộp hai đoạn kề nhau, đồng thời bỏ tài liệu đã xóa
# --------------------------------------------------------------------------------------


@njit(cache=True)
def _load_term(words, offset, df, cf, pos_total, span, shift, live, live_base, tmp, docs, poss, size):
    """Giải nén một từ thành các lần xuất hiện (tài liệu, vị trí) của tài liệu còn sống."""
    doc_tmp, tf_tmp, pos_tmp = tmp
    ef_decode(words, offset, df, span, doc_tmp)
    tf_offset = offset + ef_bits(df, span)
    ef_decode(words, tf_offset, df, cf, tf_tmp)
    ef_decode(words, tf_offset + ef_bits(df, cf), cf, pos_total, pos_tmp)
    k = 0
    base = 0
    for i in range(df):
        d = doc_tmp[i] + shift
        g = live_base + d
        alive = (live[g >> 6] >> U(g & 63)) & U(1)
        while k <= tf_tmp[i]:
            if alive:
                docs[size] = d
                poss[size] = pos_tmp[k] - base
                size += 1
            k += 1
        base = pos_tmp[k - 1] + 1
    return size


@njit(cache=True)
def _merge_terms(
    words_a, off_a, df_a, cf_a, pos_a, span_a, map_a,
    words_b, off_b, df_b, cf_b, pos_b, span_b, map_b, shift_b,
    live, base, span, offsets, words, df, cf, pos_total,
):  # fmt: skip
    """Lượt 1 (words rỗng): đo df, cf, pos_total. Lượt 2: ghi bit theo ``offsets``."""
    widest = 1
    for t in range(cf_a.size):
        widest = max(widest, cf_a[t])
    largest_b = 1
    for t in range(cf_b.size):
        largest_b = max(largest_b, cf_b[t])
    tmp = (
        np.empty(max(widest, largest_b), dtype=np.int64),
        np.empty(max(widest, largest_b), dtype=np.int64),
        np.empty(max(widest, largest_b), dtype=np.int64),
    )
    docs = np.empty(widest + largest_b, dtype=np.int32)
    poss = np.empty(widest + largest_b, dtype=np.int32)
    for t in range(df.size):
        size = 0
        a = map_a[t]
        if a >= 0:
            size = _load_term(
                words_a, off_a[a], np.int64(df_a[a]), cf_a[a], pos_a[a], span_a, 0,
                live, base, tmp, docs, poss, size,
            )  # fmt: skip
        b = map_b[t]
        if b >= 0:
            size = _load_term(
                words_b, off_b[b], np.int64(df_b[b]), cf_b[b], pos_b[b], span_b, shift_b,
                live, base, tmp, docs, poss, size,
            )  # fmt: skip
        if words.size == 0:
            df[t], pos_total[t] = _term_shape(docs, poss, 0, size)
            cf[t] = size
        else:
            _encode_term(words, offsets[t], docs, poss, 0, size, np.int64(df[t]), span, pos_total[t])


def merge_segments(
    a: Segment, b: Segment | None, live_words: np.ndarray, order: Callable[[str], Any] | None = None
) -> tuple[Segment, dict[str, int]]:
    """Gộp a với b (b nằm sau a), bỏ tài liệu có bit 0 trong ``live_words``.

    Các từ của đoạn mới xếp theo khóa ``order``, mặc định là thứ tự mã chữ. Trả về đoạn mới và, với mỗi từ, số tài liệu
    đã xóa vừa bị loại khỏi danh sách của từ đó.
    """
    if b is None:
        b = Segment(
            a.base + a.span, np.empty(0, np.int32), 0, [], np.empty(0, np.int32), np.empty(0, np.int64),
            np.empty(0, np.int64), np.zeros(1, np.uint64),
        )  # fmt: skip
    if b.base < a.base + a.span:
        raise ValueError("hai đoạn phải rời nhau và đúng thứ tự")
    terms = sorted(a.vocab.keys() | b.vocab.keys(), key=order)
    map_a = np.fromiter((a.vocab.get(t, -1) for t in terms), dtype=np.int64, count=len(terms))
    map_b = np.fromiter((b.vocab.get(t, -1) for t in terms), dtype=np.int64, count=len(terms))

    shift = b.base - a.base
    span = shift + b.span if b.span else a.span
    doc_len = np.zeros(span, dtype=np.int32)
    doc_len[: a.span] = a.doc_len
    doc_len[shift : shift + b.span] = b.doc_len
    ids = np.arange(a.base, a.base + span, dtype=np.int64)
    alive = ((live_words[ids >> 6] >> (ids & 63).astype(np.uint64)) & np.uint64(1)).astype(bool)
    doc_len[~alive] = 0

    size = len(terms)
    df = np.empty(size, np.int32)
    cf = np.empty(size, np.int64)
    pos_total = np.empty(size, np.int64)

    def run(offsets, words):
        _merge_terms(
            a.words, a.offsets, a.df, a.cf, a.pos_total, a.span, map_a,
            b.words, b.offsets, b.df, b.cf, b.pos_total, b.span, map_b, shift,
            live_words, a.base, span, offsets, words, df, cf, pos_total,
        )  # fmt: skip

    run(np.empty(0, np.int64), np.empty(0, np.uint64))
    before = np.where(map_a >= 0, a.df[map_a], 0) if a.df.size else np.zeros(size, np.int64)
    if b.df.size:
        before = before + np.where(map_b >= 0, b.df[map_b], 0)
    purged = {terms[i]: int(before[i] - df[i]) for i in np.flatnonzero(before != df)}

    keep = np.flatnonzero(cf > 0)
    if keep.size < size:
        terms = [terms[i] for i in keep]
        map_a, map_b, df, cf, pos_total = map_a[keep], map_b[keep], df[keep], cf[keep], pos_total[keep]
    offsets = term_offsets(df, cf, pos_total, span)
    words = np.zeros((int(offsets[-1]) + 63) // 64 + 1, dtype=np.uint64)
    run(offsets, words)
    return Segment(a.base, doc_len, int(alive.sum()), terms, df, cf, pos_total, words), purged
