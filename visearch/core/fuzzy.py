"""Khoảng cách Levenshtein có trọng số và cây BK (T6, F4).

Chi phí tính theo nửa đơn vị để luôn là số nguyên: chèn, xóa, thay chữ khác nhau tốn 2 (tức 1);
thay hai chữ chỉ khác dấu thanh tốn 1 (tức 0,5). Hàm chi phí này là một metric trên bảng chữ
(cộng ký hiệu rỗng), nên khoảng cách sinh ra cũng là metric (Định lý 6.1), đó là điều kiện để
cây BK cắt tỉa mà không bỏ sót (Định lý 6.2).
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import NamedTuple

import numpy as np

from .bits import kernel
from .textproc import symbol_codes

UNIT = 2  # một phép sửa thường, tính theo nửa đơn vị
TONE = 1  # phép sửa chỉ đổi dấu thanh


@kernel
def _distance(a, a0, a1, b, b0, b1, row):
    """d(a[a0..a1), b[b0..b1)) bằng quy hoạch động O(|a||b|), chỉ nhớ một hàng.

    Bất biến: sau khi xong vòng i, row[j] là khoảng cách giữa i + 1 chữ đầu của a và j chữ đầu của b.
    """
    m = b1 - b0
    for j in range(m + 1):
        row[j] = UNIT * j
    for i in range(a1 - a0):
        x = a[a0 + i]
        diagonal = row[0]
        row[0] = UNIT * (i + 1)
        for j in range(m):
            y = b[b0 + j]
            cost = 0 if x == y else (TONE if (x >> 3) == (y >> 3) else UNIT)
            best = min(diagonal + cost, row[j] + UNIT, row[j + 1] + UNIT)
            diagonal = row[j + 1]
            row[j + 1] = best
    return row[m]


def distance(a: str, b: str) -> float:
    """Khoảng cách Levenshtein, trong đó lỗi dấu thanh tính 0,5."""
    x = np.array(symbol_codes(a), dtype=np.int32)
    y = np.array(symbol_codes(b), dtype=np.int32)
    row = np.empty(y.size + 1, dtype=np.int64)
    return int(_distance(x, 0, x.size, y, 0, y.size, row)) / UNIT


@kernel
def _insert_many(codes, starts, child, sibling, edge, first, last, row):
    """Chèn lần lượt các nút first..last-1; các từ đôi một khác nhau nên luôn chèn được.

    Bất biến của cây: mọi từ trong cây con theo cạnh nhãn k của nút x cách x đúng k.
    """
    for node in range(first, last):
        child[node] = -1
        sibling[node] = -1
        edge[node] = 0
        if node == 0:
            continue
        current = 0
        while True:
            d = _distance(codes, starts[node], starts[node + 1], codes, starts[current], starts[current + 1], row)
            next_node = child[current]
            while next_node >= 0 and edge[next_node] != d:
                next_node = sibling[next_node]
            if next_node < 0:
                edge[node] = d
                sibling[node] = child[current]
                child[current] = node
                break
            current = next_node


@kernel
def _search(codes, starts, child, sibling, edge, word, radius, row, stack, found, distances):
    """Ghi các nút có d <= radius vào ``found``; trả về (số nút tìm được, số nút đã xét)."""
    count = visited = 0
    top = 1 if child.size > 0 else 0
    stack[0] = 0
    while top > 0:
        top -= 1
        node = stack[top]
        visited += 1
        d = _distance(word, 0, word.size, codes, starts[node], starts[node + 1], row)
        if d <= radius:
            found[count] = node
            distances[count] = d
            count += 1
        # Bất đẳng thức tam giác: con có nhãn k chỉ có thể chứa đáp án khi |d - k| <= radius.
        next_node = child[node]
        while next_node >= 0:
            if d - radius <= edge[next_node] <= d + radius:
                stack[top] = next_node
                top += 1
            next_node = sibling[next_node]
    return count, visited


@kernel
def _visit_order(child, sibling, stack, order):
    """order[k] là nút thứ k mà ``_search`` gặp khi không nhánh nào bị cắt."""
    top = 1
    stack[0] = 0
    count = 0
    while top > 0:
        top -= 1
        node = stack[top]
        order[count] = node
        count += 1
        next_node = child[node]
        while next_node >= 0:
            stack[top] = next_node
            top += 1
            next_node = sibling[next_node]


@kernel
def _renumber(codes, starts, child, sibling, edge, order, place, codes2, starts2, child2, sibling2, edge2):
    """Đánh số lại nút order[k] thành k; hình dạng cây giữ nguyên."""
    for k in range(order.size):
        place[order[k]] = k
    at = 0
    for k in range(order.size):
        node = order[k]
        starts2[k] = at
        for j in range(starts[node], starts[node + 1]):
            codes2[at] = codes[j]
            at += 1
        child2[k] = place[child[node]] if child[node] >= 0 else -1
        sibling2[k] = place[sibling[node]] if sibling[node] >= 0 else -1
        edge2[k] = edge[node]
    starts2[order.size] = at


def codes_of(text: str) -> np.ndarray:
    """``symbol_codes`` của một chuỗi dài. Bảng chữ nhỏ hơn chuỗi nhiều nên mỗi chữ chỉ tính mã một lần."""
    letters = np.frombuffer(text.encode("utf-32-le"), dtype=np.int32)
    table = np.zeros(int(letters.max()) + 1, dtype=np.int32)
    used = np.flatnonzero(np.bincount(letters))
    table[used] = symbol_codes("".join(map(chr, used.tolist())))
    return table[letters]


class Tree(NamedTuple):
    """Các mảng của cây; mỗi lần chèn tạo bộ mới nên luồng đang tìm không bị ảnh hưởng."""

    codes: np.ndarray  # mã chữ của mọi từ, nối tiếp
    starts: np.ndarray  # codes[starts[i] : starts[i + 1]] là từ thứ i
    child: np.ndarray  # con đầu tiên, hoặc -1
    sibling: np.ndarray  # em kế tiếp, hoặc -1
    edge: np.ndarray  # khoảng cách tới nút cha
    longest: int  # độ dài từ dài nhất
    words: list[str]


def _in_visit_order(tree: Tree) -> Tree:
    """Cùng cây ấy, nhưng các nút nằm trong bộ nhớ theo thứ tự ``_search`` đi qua chúng.

    Số nút phải xét không đổi; chỉ là dữ liệu của nút kế tiếp thường đã có sẵn trong bộ nhớ đệm của bộ xử lý.
    """
    n = tree.child.size
    stack, order, place = (np.empty(n, dtype=np.int32) for _ in range(3))
    _visit_order(tree.child, tree.sibling, stack, order)
    codes, starts, child, sibling, edge = (np.empty_like(array) for array in tree[:5])
    _renumber(*tree[:5], order, place, codes, starts, child, sibling, edge)
    words = [tree.words[node] for node in order.tolist()]
    return Tree(codes, starts, child, sibling, edge, tree.longest, words)


class BKTree:
    """Cây Burkhard-Keller trên tập từ, lưu bằng mảng con đầu - em kế; chèn thêm được."""

    def __init__(self, words: Iterable[str] = ()) -> None:
        self._known: set[str] = set()
        none = np.empty(0, dtype=np.int32)
        self._tree = Tree(none, np.zeros(1, dtype=np.int64), none, none, none, 0, [])
        self.extend(words)

    @classmethod
    def grown(cls, tree: Tree, known: set[str]) -> BKTree:
        """Cây đã dựng sẵn từ các từ ``known``."""
        made = cls()
        made._tree, made._known = tree, known
        return made

    @property
    def nodes(self) -> Tree:
        return self._tree

    @property
    def words(self) -> list[str]:
        return self._tree.words

    def __len__(self) -> int:
        return len(self.words)

    def extend(self, words: Iterable[str]) -> None:
        """Chèn các từ chưa có; tốn O(độ sâu) phép tính khoảng cách mỗi từ.

        Cây lớn ít nhất gấp đôi thì các nút được xếp lại một lượt, nên tính trung bình mỗi từ chỉ tốn thêm O(1).
        """
        fresh = [w for w in dict.fromkeys(words) if w and w not in self._known]
        if not fresh:
            return
        old = self._tree
        first, last = len(old.words), len(old.words) + len(fresh)
        lengths = np.fromiter(map(len, fresh), dtype=np.int64, count=len(fresh))
        tree = Tree(
            np.concatenate([old.codes, codes_of("".join(fresh))]),
            np.concatenate([old.starts, old.starts[-1] + np.cumsum(lengths)]),
            _grown(old.child, last),
            _grown(old.sibling, last),
            _grown(old.edge, last),
            max(old.longest, int(lengths.max())),
            old.words + fresh,
        )
        row = np.empty(tree.longest + 1, dtype=np.int64)
        _insert_many(*tree[:5], first, last, row)
        self._known.update(fresh)
        self._tree = _in_visit_order(tree) if last >= 2 * first else tree

    def search(self, word: str, delta: float) -> tuple[list[tuple[str, float]], int]:
        """Mọi từ cách ``word`` không quá ``delta``, kèm số nút phải tính khoảng cách."""
        tree = self._tree
        size = tree.child.size
        code = np.array(symbol_codes(word), dtype=np.int32)
        row = np.empty(tree.longest + 1, dtype=np.int64)
        stack, found, distances = (np.empty(size + 1, dtype=np.int32) for _ in range(3))
        count, visited = _search(*tree[:5], code, round(delta * UNIT), row, stack, found, distances)
        matches = [
            (tree.words[node], d / UNIT)
            for node, d in zip(found[:count].tolist(), distances[:count].tolist(), strict=True)
        ]
        return matches, int(visited)


def _grown(array: np.ndarray, size: int) -> np.ndarray:
    result = np.empty(size, dtype=array.dtype)
    result[: array.size] = array
    return result
