"""Trích đoạn chứa từ khóa và đánh dấu chỗ khớp (F3).

Chỗ khớp lấy từ chỉ mục vị trí (``SearchEngine.hits``), tính theo số thứ tự âm tiết, nên không phải dò lại từ
khóa trong toàn văn. Văn bản chỉ được quét một lượt để đổi số thứ tự âm tiết sang vị trí ký tự.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from functools import cache
from typing import NamedTuple

import numpy as np

SNIPPET_TOKENS = 45

_SENTENCE_END = re.compile(r'[.!?…][)"”’»]*\s|\n')


class Hit(NamedTuple):
    """Một chỗ khớp trong văn bản đã lập chỉ mục."""

    first: int  # số thứ tự âm tiết đầu
    length: int  # số âm tiết
    leaf: int  # số hiệu từ khóa (lá của truy vấn)


@dataclass(frozen=True)
class Piece:
    """Một mẩu văn bản liền nhau; ``hit`` cho biết có tô sáng hay không."""

    text: str
    hit: bool


@cache
def _in_token() -> np.ndarray:
    """Bảng tra: ký tự mã c < 65536 có thuộc lớp [^\\W_] của ``textproc.TOKEN_RE`` hay không."""
    return np.array([chr(code).isalnum() for code in range(1 << 16)])


def token_bounds(normalized: str) -> tuple[np.ndarray, np.ndarray]:
    """Vị trí ký tự đầu và vị trí ngay sau ký tự cuối của từng âm tiết; đầu vào đã qua ``normalize_text``.

    Cắt đúng như ``textproc.TOKEN_RE`` nhưng tính trên cả mảng ký tự, nhanh hơn khoảng mười lần: âm tiết bắt đầu
    hoặc kết thúc đúng ở chỗ hai ký tự kề nhau khác lớp.
    """
    codes = np.frombuffer(normalized.encode("utf-32-le", "surrogatepass"), dtype=np.uint32)
    inside = np.zeros(codes.size + 2, dtype=bool)
    inside[1:-1] = _in_token()[np.minimum(codes, 0xFFFF)]
    for i in np.flatnonzero(codes > 0xFFFF).tolist():
        inside[i + 1] = normalized[i].isalnum()
    edges = np.flatnonzero(inside[1:] != inside[:-1])
    return edges[::2], edges[1::2]


def _inside(hits: Iterable[Hit], skipped: int, size: int) -> list[Hit]:
    """Chỗ khớp rơi vào phần văn bản gồm ``size`` âm tiết, đứng sau ``skipped`` âm tiết khác; đánh số lại từ 0."""
    found = []
    for first, length, leaf in hits:
        low, high = max(0, first - skipped), min(size, first - skipped + length)
        if low < high:
            found.append(Hit(low, high - low, leaf))
    return found


def _best_window(hits: Iterable[Hit], width: int) -> tuple[int, int]:
    """(âm tiết đầu, âm tiết cuối) của cửa sổ tốt nhất dài không quá ``width`` âm tiết.

    Tốt nhất là chứa nhiều từ khóa khác nhau nhất, rồi các từ ấy nối liền nhau đúng thứ tự gõ, rồi kết thúc sớm nhất.
    Số chỗ khớp không được tính: nơi nhắc đi nhắc lại một từ thường là danh sách hoặc mục liên kết ở cuối bài.

    Cửa sổ tốt nhất kết thúc ở cuối một chỗ khớp. Trước mép phải ấy, ``last`` giữ chỗ bắt đầu sau cùng của từng từ
    khóa, nên cửa sổ ngắn nhất còn đủ các từ bắt đầu ở số nhỏ nhất trong đó; ``streak`` đếm các chỗ khớp cuối đang nối
    tiếp nhau theo thứ tự gõ. Không có chỗ khớp nào thì trả về âm tiết đầu văn bản.
    """
    clipped = [Hit(first, min(length, width), leaf) for first, length, leaf in hits]
    last: dict[int, int] = {}
    best, chosen = (0, False), (0, 0)
    streak = reached = previous = 0
    for first, length, leaf in sorted(clipped, key=lambda hit: hit.first + hit.length):
        streak = streak + 1 if first == reached and leaf > previous else 1
        reached, previous = first + length, leaf
        last[leaf] = first
        starts = [start for start in last.values() if start >= reached - width]
        found = len(starts), streak >= len(starts)
        if found > best:
            best, chosen = found, (min(starts), reached - 1)
    return chosen


def _marked(hits: Iterable[Hit]) -> list[int]:
    """Các âm tiết được tô, tăng ngặt."""
    return sorted({i for first, length, _ in hits for i in range(first, first + length)})


def _pieces(text: str, words: Iterable[tuple[int, int]]) -> list[Piece]:
    """Cắt văn bản thành các mẩu xen kẽ, tô các khoảng ký tự ``words`` (rời nhau, tăng dần).

    Hai khoảng chỉ cách nhau khoảng trắng được gộp làm một.
    """
    runs: list[list[int]] = []
    for start, end in words:
        if runs and not text[runs[-1][1] : start].strip():
            runs[-1][1] = end
        else:
            runs.append([start, end])
    pieces = []
    cursor = 0
    for start, end in runs:
        if cursor < start:
            pieces.append(Piece(text[cursor:start], False))
        pieces.append(Piece(text[start:end], True))
        cursor = end
    if cursor < len(text):
        pieces.append(Piece(text[cursor:], False))
    return pieces


def make_snippet(text: str, hits: Iterable[Hit], skipped: int = 0, width: int = SNIPPET_TOKENS) -> list[Piece]:
    """Đoạn trích ``width`` âm tiết phủ được nhiều từ khóa nhất.

    ``skipped`` là số âm tiết của phần đứng trước ``text`` trong văn bản đã lập chỉ mục (tên bài). Chỗ khớp được đặt
    vào giữa để người đọc thấy cả phần trước lẫn phần sau; nếu gần đó có đầu câu thì bắt đầu ở đầu câu.
    """
    starts, ends = token_bounds(text)
    size = int(starts.size)
    if not size:
        return []
    inside = _inside(hits, skipped, size)
    low, high = _best_window(inside, width)
    spare = width - (high - low + 1)
    middle = low - spare // 2
    # Mọi cửa sổ bắt đầu trong khoảng này đều chứa trọn các chỗ khớp đã chọn.
    allowed = range(max(0, low - spare * 3 // 4), low + 1)
    sentences = [i for i in allowed if i == 0 or _SENTENCE_END.search(text, int(ends[i - 1]), int(starts[i]))]
    first = min(sentences, key=lambda i: abs(i - middle), default=middle)
    first = max(0, min(first, size - width))
    last = min(size, first + width) - 1
    start = int(starts[first]) if first else 0
    end = int(ends[last]) if last < size - 1 else len(text)
    shown = [i for i in _marked(inside) if first <= i <= last]
    pieces = _pieces(
        text[start:end].replace("\n", " "),
        zip((starts[shown] - start).tolist(), (ends[shown] - start).tolist(), strict=True),
    )
    if start > 0:
        pieces.insert(0, Piece("… ", False))
    if end < len(text):
        pieces.append(Piece(" …", False))
    return pieces


def highlight(text: str, hits: Iterable[Hit], skipped: int = 0) -> list[Piece]:
    """Toàn văn chia thành các mẩu, đánh dấu mọi chỗ khớp; ``skipped`` như ở ``make_snippet``."""
    starts, ends = token_bounds(text)
    shown = _marked(_inside(hits, skipped, int(starts.size)))
    return _pieces(text, zip(starts[shown].tolist(), ends[shown].tolist(), strict=True))
