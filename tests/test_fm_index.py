"""Phần mở rộng: chỉ mục FM đối chiếu với định nghĩa mảng hậu tố, và tìm theo mẫu đối chiếu với vét cạn."""

from __future__ import annotations

import math
import re
from collections import Counter
from typing import Any

import numpy as np
import pytest
from hypothesis import example, given
from hypothesis import strategies as st

from visearch.core import fm_index
from visearch.core.elias_fano import ef_get
from visearch.core.fm_index import FMIndex, TooBroad, matches
from visearch.core.index import Index
from visearch.core.textproc import strip_diacritics

from .invariants import source, watch

LAST = "\U0010ffff"  # đóng vai dấu #, lớn hơn mọi chữ trong các kiểm thử này

# Ít chữ thì hậu tố trùng nhau dài; "ả" đứng sau "z" trong bảng mã nên thứ tự không phải thứ tự vần.
strings = st.text("abả", max_size=6)
dictionaries = st.lists(strings, max_size=12).map(sorted)
patterns = st.lists(st.text("abả", max_size=3), min_size=2, max_size=5).map("*".join)


def text_of(words: list[str]) -> str:
    """X = $ w_0 $ w_1 $ ... $ w_{m-1} $ #."""
    return "\0".join(["", *words, ""]) + LAST


def suffixes(text: str) -> list[str]:
    """Các hàng, xếp thẳng theo định nghĩa."""
    return sorted(text[i:] for i in range(len(text)))


def matches_by_definition(pattern: str, word: str) -> bool:
    return re.fullmatch(".*".join(map(re.escape, pattern.split("*"))), word) is not None


def codes_of(index: FMIndex, piece: str) -> np.ndarray:
    return np.searchsorted(index.letters, [ord(letter) for letter in piece])


@given(dictionaries)
@example([])
@example([""])
@example(["a" * 40, "a" * 41])
def test_lists_follow_the_definition(words: list[str]) -> None:
    """A_c gồm đúng các hàng mà ký hiệu đứng ngay trước hậu tố là c; C_c đếm hậu tố bắt đầu bằng ký hiệu nhỏ hơn."""
    text = text_of(words)
    rows = {suffix: row for row, suffix in enumerate(suffixes(text))}
    index = FMIndex.of(words)
    low, high, directory, start, width, zeros, shift = index.lists.arrays
    assert (index.n_rows, index.n_words) == (len(text), len(words))
    assert index.letters.tolist() == sorted(set(map(ord, text)) - {ord(LAST)})
    for c, letter in enumerate(map(chr, index.letters.tolist())):
        expected = sorted(rows[text[i + 1 :]] for i in range(len(text) - 1) if text[i] == letter)
        assert start[c] == sum(symbol < letter for symbol in text)
        assert start[c + 1] - start[c] == len(expected)
        here = low, high, directory, width[c], zeros[c], shift[c]
        assert [ef_get(*here, i) for i in range(start[c], start[c + 1])] == expected


@given(dictionaries, strings.filter(bool), strings)
def test_backward_search_invariant(words: list[str], piece: str, after: str) -> None:
    """Định lý 8.1: đầu vòng lặp, [first, last) là đúng các hàng bắt đầu bằng piece[i:] + P."""
    rows, index = suffixes(text_of(words))[:-1], FMIndex.of(words)  # không mảnh nào bắt đầu ở hàng cuối, chỉ có dấu #
    present = "".join(letter for letter in piece if ord(letter) in index.letters)
    if any(ord(letter) not in index.letters for letter in after):
        after = ""

    def holding(prefix: str) -> tuple[int, int]:
        """Khoảng hàng theo định nghĩa; khoảng rỗng nằm ở chỗ ``prefix`` sẽ đứng nếu có mặt."""
        first = sum(row < prefix for row in rows)
        return first, first + sum(row.startswith(prefix) for row in rows)

    def invariant(v: dict[str, Any]) -> None:
        assert (v["first"], v["last"]) == holding(present[v["i"] :] + after)

    with watch(fm_index._extend, "while i > 0", invariant) as loop:
        found = source(fm_index._extend)(*index.lists.arrays, codes_of(index, present), *holding(after))
    assert loop.count == len(present) + 1
    assert found == holding(present + after)


@given(dictionaries)
def test_every_row_leads_to_its_word(words: list[str]) -> None:
    text, index = text_of(words), FMIndex.of(words)
    owner = {}
    for i in range(len(text) - 1):
        if text[i] != "\0":
            owner[text[i:]] = text.count("\0", 0, i) - 1
    expected = [owner[row] for row in suffixes(text) if row in owner]
    out = np.empty(len(expected), dtype=np.int64)
    fm_index._owners(*index.lists.arrays, len(words) + 1, out)
    assert out.tolist() == expected


@given(dictionaries)
@example(["a" * 33, "a" * 33])
def test_suffix_sorting_invariant_and_rounds(words: list[str]) -> None:
    """Đầu mỗi vòng, rank[i] đếm hậu tố nhỏ hơn khi chỉ so ``step`` ký hiệu đầu, coi các dấu $ là đôi một khác nhau."""
    text = text_of(words)
    ends = [i for i, letter in enumerate(text) if letter == "\0"]
    symbols = [(letter, ends.index(i) if letter == "\0" else 0) for i, letter in enumerate(text)]

    def invariant(v: dict[str, Any]) -> None:
        heads = [symbols[i : i + v["step"]] for i in range(len(text))]
        assert v["rank"].tolist() == [sum(other < head for other in heads) for head in heads]
        shared = Counter(v["rank"].tolist())
        assert {i for i, rank in enumerate(v["rank"].tolist()) if shared[rank] > 1} <= set(v["tied"].tolist())

    with watch(fm_index._sort_suffixes, "while tied.size", invariant) as loop:
        FMIndex.of(words)
    longest = max(map(len, words), default=0)
    assert loop.count - 1 <= (1 + math.ceil(math.log2(longest)) if longest else 0)


@given(st.lists(st.text("abcdeghiklmnopqrstuvxy", min_size=1, max_size=9), min_size=1, max_size=60).map(sorted))
def test_size_is_bounded_by_the_entropy(words: list[str]) -> None:
    """Mệnh đề 8.2: các danh sách A_c dùng ít hơn n(H0 + 3) bit, kể cả bit 0 mà mỗi danh sách ghi thêm ở cuối."""
    index = FMIndex.of(words)
    size = np.diff(index.lists.start)
    n = index.n_rows
    entropy = float(sum(count * math.log2(n / count) for count in size.tolist()))
    bits = int(index.lists.width @ size) + n - 1 + int(sum(((n - 1) >> index.lists.width) + 1))
    assert bits < entropy + 3 * n
    assert 64 * (index.lists.low.size + index.lists.high.size) <= bits + 4 * 64


@given(patterns, st.text("abả", max_size=9))
def test_greedy_matching_equals_the_definition(pattern: str, word: str) -> None:
    """Bổ đề 8.3."""
    assert matches(pattern, word) == matches_by_definition(pattern, word)


@given(dictionaries, patterns)
@example(["a", "ab", "aba"], "ab*ba")  # hai mảnh không được chồng lên nhau
@example(["banana"], "*an*")  # một từ khớp ở hai chỗ chỉ được kể một lần
@example(["ab"], "a*")  # chữ sau mảnh là hậu tố lớn nhất, nằm ở hàng cuối cùng trước dấu #
@example(["ab"], "*a*")
@example(["a", "b"], "*z*")
def test_candidates_hold_every_match(words: list[str], pattern: str) -> None:
    found = FMIndex.of(words).candidates(pattern).tolist()
    assert found == sorted(set(found))
    kept = [k for k in found if matches(pattern, words[k])]
    assert kept == [k for k, word in enumerate(words) if matches_by_definition(pattern, word)]


@given(dictionaries, patterns, st.integers(0, 8))
def test_only_the_smallest_group_is_listed(words: list[str], pattern: str, most: int) -> None:
    """Nhóm nhỏ nhất vượt trần thì từ chối trước khi liệt kê, không thì trả về không quá ngần ấy từ."""
    head, *inner, tail = pattern.split("*")
    rows = suffixes(text_of(words))
    starting = sum(word.startswith(head) for word in words)
    groups = [starting] + [sum(row.startswith(piece) for row in rows) for piece in inner if piece]
    if tail:
        groups.append(sum(word.startswith(head) and word.endswith(tail) for word in words))
    index = FMIndex.of(words)
    if min(groups) > most:
        with pytest.raises(TooBroad):
            index.candidates(pattern, most)
    else:
        assert index.candidates(pattern, most).size <= min(groups)


def test_listing_starts_only_after_counting(monkeypatch: pytest.MonkeyPatch) -> None:
    """Mẫu quá rộng bị từ chối mà chưa đọc ra từ nào."""
    index = FMIndex.of(sorted(f"a{i}b" for i in range(50)))
    monkeypatch.setattr(fm_index, "_owners", None)
    with pytest.raises(TooBroad):
        index.candidates("*b*", 49)


TEXTS = {
    1: "Thông báo tháng năm, trường Đại học Việt Nhật",
    2: "Thường kỳ: Heidegger, Schwarzenegger",
    3: "đại hội, đãi ngộ, đai lưng, thẳng 한국",
}


@pytest.mark.parametrize(
    ("pattern", "unaccented", "expected"),
    [
        ("th*ng", True, {"thông", "tháng", "thường", "thẳng"}),
        ("th*ng", False, {"thông", "tháng", "thường", "thẳng"}),
        ("dai*", True, {"đại", "đãi", "đai"}),
        ("dai*", False, set()),
        ("đại*", False, {"đại"}),
        ("*ườ*", False, {"trường", "thường"}),
        ("*uo*", True, {"trường", "thường"}),
        ("*egger", True, {"heidegger", "schwarzenegger"}),
        ("한*", False, {"한국"}),
        ("z*", True, set()),
    ],
)
def test_dictionary_patterns(pattern: str, unaccented: bool, expected: set[str]) -> None:
    index = Index()
    index.add_many(TEXTS.items())
    found = index.snapshot.matching(pattern, unaccented)
    assert set(found) == expected
    assert len(found) == len(expected)


@given(st.text("ađàbảeêéoôộơuưyñç한국が*", max_size=8), st.text("ađàbảeêéoôộơuưyñç한국が", max_size=8))
def test_stripping_marks_keeps_every_match(pattern: str, word: str) -> None:
    """Mệnh đề 8.4: bỏ dấu thay từng chữ một, nên từ khớp mẫu thì dạng bỏ dấu của nó khớp mẫu bỏ dấu."""
    assert strip_diacritics(pattern + word) == strip_diacritics(pattern) + strip_diacritics(word)
    if matches_by_definition(pattern, word):
        assert matches_by_definition(strip_diacritics(pattern), strip_diacritics(word))
