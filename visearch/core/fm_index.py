"""Chỉ mục FM của từ điển (phần mở rộng của đề tài): tìm mọi từ khớp một mẫu có dấu *.

Viết các từ w_0 <= w_1 <= ... <= w_{m-1} nối nhau, mỗi từ kẹp giữa hai dấu $, rồi khép lại bằng #:

    X = $ w_0 $ w_1 $ ... $ w_{m-1} $ #          ($ nhỏ hơn mọi chữ, # lớn hơn mọi chữ)

Xếp các hậu tố của X theo thứ tự từ điển; hậu tố đứng thứ j gọi là hàng j. Các hậu tố bắt đầu bằng cùng một chuỗi P
chiếm một khoảng hàng liền nhau. Với mỗi ký hiệu c, giữ danh sách tăng ngặt

    A_c = { j : ký hiệu đứng ngay trước hậu tố ở hàng j là c },

tức là chỉ mục ngược của biến đổi Burrows-Wheeler. Nếu P chiếm các hàng [a, b) thì cP chiếm các hàng

    [ C_c + |{ j trong A_c : j < a }|,  C_c + |{ j trong A_c : j < b }| )

với C_c là số hậu tố bắt đầu bằng ký hiệu nhỏ hơn c (Định lý 8.1; Ferragina và Manzini 2000). Mỗi phép đếm là một
phép tìm phần tử nhỏ nhất >= x trên danh sách nén Elias-Fano (T4). Vậy chỉ cần đọc mẫu từ phải sang trái, mỗi chữ tốn
hai phép tìm, không phải duyệt từ điển.

Dấu $ đứng ngay trước w_k nằm ở hàng k, dấu $ đứng ngay sau nó ở hàng k + 1. Nhờ vậy mẫu đầu*đuôi cũng tìm được: tìm
các từ bắt đầu bằng "đầu", dịch khoảng hàng thêm một rồi tìm lùi tiếp "đuôi" (Ferragina và Venturini 2010).
"""

from __future__ import annotations

from collections.abc import Iterable

import numpy as np

from .bits import kernel
from .elias_fano import EliasFanoLists, ef_get, ef_rank

ANY = "*"  # trong mẫu: một dãy chữ bất kỳ, kể cả dãy rỗng
MAX_CANDIDATES = 100_000  # mẫu phải lọc nhiều từ hơn thế thì quá rộng, liệt kê ra cũng không để làm gì
_END = "\0"  # dấu $


class TooBroad(Exception):
    """Mẫu khớp quá nhiều từ."""


@kernel
def _extend(low, high, directory, start, width, zeros, shift, piece, first, last):
    """Các hàng bắt đầu bằng ``piece`` + P, khi P chiếm các hàng [first, last).

    Bất biến: đầu vòng lặp, [first, last) là các hàng bắt đầu bằng piece[i:] + P.
    """
    i = piece.size
    while i > 0:
        i -= 1
        c = piece[i]
        first = ef_rank(low, high, directory, width[c], zeros[c], shift[c], first)
        last = ef_rank(low, high, directory, width[c], zeros[c], shift[c], last)
    return first, last


@kernel
def _owners(low, high, directory, start, width, zeros, shift, first, out):
    """out[i] là số thứ tự của từ chứa chữ đầu của hậu tố ở hàng first + i.

    Phần tử thứ i của A_c là hàng của hậu tố còn lại khi bỏ chữ đầu của hậu tố ở hàng C_c + i. Bỏ dần từng chữ thì tới
    dấu $ đứng sau từ.
    """
    for i in range(out.size):
        row = first + i
        while row >= start[1]:
            c = 0
            after = width.size
            while after - c > 1:  # nhóm cuối cùng bắt đầu không sau hàng này
                middle = (c + after) >> 1
                if start[middle] <= row:
                    c = middle
                else:
                    after = middle
            row = ef_get(low, high, directory, width[c], zeros[c], shift[c], row)
        out[i] = row - 1


def _sort_suffixes(rank: np.ndarray, tied: np.ndarray) -> None:
    """Đưa ``rank`` về hạng cuối cùng của mọi hậu tố bằng cách nhân đôi số ký hiệu được so (Manber và Myers 1993).

    Bất biến: đầu vòng lặp, rank[i] là số hậu tố nhỏ hơn hậu tố i khi chỉ so ``step`` ký hiệu đầu, và mọi hậu tố cùng
    hạng với hậu tố khác đều nằm trong ``tied``. Các dấu $ có sẵn hạng cuối cùng, nên hậu tố nào có dấu $ trong
    ``step`` ký hiệu đầu thì đã có hạng riêng: số vòng không quá 1 + log2 của độ dài từ dài nhất, làm tròn lên.
    """
    step = 1
    while tied.size:
        key = rank[tied] * rank.size + rank[tied + step]
        order = np.argsort(key)
        tied, key = tied[order], key[order]
        place, old = np.arange(key.size), key // rank.size
        opens = np.diff(key, prepend=-1) > 0  # hậu tố đầu tiên của mỗi hạng mới
        opened = np.diff(old, prepend=-1) > 0  # hậu tố đầu tiên của mỗi hạng cũ
        rank[tied] = old + np.maximum.accumulate(opens * place) - np.maximum.accumulate(opened * place)
        tied = tied[~(opens & np.append(opens[1:], True))]
        step *= 2


class FMIndex:
    """Chỉ mục của một danh sách từ xếp tăng theo mã chữ, được phép trùng nhau."""

    def __init__(self, letters: np.ndarray, lists: EliasFanoLists) -> None:
        self.letters = letters  # bảng chữ, tăng dần; chữ đầu tiên là dấu $
        self.lists = lists  # các danh sách A_c, cùng thứ tự với bảng chữ
        self.n_rows = int(lists.start[-1]) + 1
        self.n_words = int(lists.start[1]) - 1

    @classmethod
    def of(cls, words: Iterable[str]) -> FMIndex:
        """Lập chỉ mục trong O(n log n) cho mỗi vòng sắp hậu tố."""
        codes = np.frombuffer(_END.join(["", *words, ""]).encode("utf-32-le"), dtype=np.int32)
        counts = np.bincount(codes).astype(np.int64)  # trong trình duyệt, số thứ tự của NumPy chỉ dài 32 bit
        letters = np.flatnonzero(counts).astype(np.int32)
        start = np.concatenate([[0], np.cumsum(counts[letters])])
        counts[letters] = start[:-1]
        rank = np.append(counts[codes], codes.size)  # hạng khi chỉ so ký hiệu đầu; dấu # đứng cuối
        ends = codes == 0
        rank[:-1][ends] = np.arange(start[1])
        _sort_suffixes(rank, np.flatnonzero(~ends))
        rows = np.empty(codes.size, dtype=np.int64)
        rows[rank[:-1]] = rank[1:]
        return cls(letters, EliasFanoLists.packed(rows, start, codes.size + 1))

    def _rows(self, piece: str, first: int, last: int) -> tuple[int, int]:
        """Các hàng bắt đầu bằng ``piece`` + P, khi P chiếm các hàng [first, last)."""
        codes = np.frombuffer(piece.encode("utf-32-le"), dtype=np.int32)
        places = np.searchsorted(self.letters, codes)
        if places.max(initial=0) == self.letters.size or np.any(self.letters[places] != codes):
            return 0, 0
        return _extend(*self.lists.arrays, places, first, last)

    def candidates(self, pattern: str, most: int = MAX_CANDIDATES) -> np.ndarray:
        """Số thứ tự, tăng ngặt, của một nhóm từ có đủ mọi từ khớp ``pattern``; người gọi lọc lại bằng ``matches``.

        Mỗi mảnh của mẫu cho một nhóm như vậy. Đếm được từng nhóm mà chưa phải liệt kê từ nào, nên chỉ liệt kê nhóm nhỏ
        nhất; nhóm ấy vẫn lớn hơn ``most`` thì ném ``TooBroad``.
        """
        head, *inner, tail = pattern.split(ANY)
        first, last = self._rows(_END + head, 0, self.n_rows - 1) if head else (0, self.n_words)
        found = [self._rows(piece, 0, self.n_rows - 1) for piece in inner if piece]
        if tail:
            found.append(self._rows(tail, first + 1, last + 1))
        low, high = min(found, key=lambda rows: rows[1] - rows[0], default=(first, last))
        if min(last - first, high - low) > most:
            raise TooBroad
        if last - first <= high - low:
            return np.arange(first, last)
        words = np.empty(high - low, dtype=np.int64)
        _owners(*self.lists.arrays, low, words)
        return np.unique(words)


def matches(pattern: str, word: str) -> bool:
    """``word`` có khớp ``pattern`` không, với ``pattern`` có ít nhất một dấu *.

    Mỗi mảnh ở giữa lấy chỗ khớp sớm nhất nằm sau mảnh trước nó; chọn chỗ muộn hơn không bao giờ có lợi (Bổ đề 8.3).
    """
    head, *inner, tail = pattern.split(ANY)
    at, end = len(head), len(word) - len(tail)
    if at > end or not (word.startswith(head) and word.endswith(tail)):
        return False
    for piece in inner:
        at = word.find(piece, at, end)
        if at < 0:
            return False
        at += len(piece)
    return True
