"""F3: trích đoạn và tô sáng."""

from __future__ import annotations

from collections.abc import Sequence
from itertools import cycle

import pytest
from hypothesis import example, given
from hypothesis import strategies as st

from visearch.core.snippet import Hit, Piece, highlight, make_snippet, token_bounds
from visearch.core.textproc import TOKEN_RE, canonical, count_tokens, normalize_text, tokenize


def marked(pieces: list[Piece]) -> str:
    return "".join(f"[{p.text}]" if p.hit else p.text for p in pieces)


def find(text: str, *phrases: str) -> list[Hit]:
    """Chỗ khớp của từng cụm từ, dò thẳng trên văn bản."""
    words = tokenize(text)
    found = []
    for leaf, phrase in enumerate(phrases):
        wanted = tokenize(phrase)
        n = len(wanted)
        found += [Hit(i, n, leaf) for i in range(len(words) - n + 1) if words[i : i + n] == wanted]
    return found


@given(st.text(max_size=80))
def test_bounds_point_at_the_original_text(text: str) -> None:
    normalized = normalize_text(text)
    starts, ends = token_bounds(normalized)
    spans = list(zip(starts.tolist(), ends.tolist(), strict=True))
    assert spans == [match.span() for match in TOKEN_RE.finditer(normalized)]
    assert [canonical(normalized[start:end]) for start, end in spans] == tokenize(text)
    assert count_tokens(normalized) == len(spans)


def test_bounds_beyond_the_basic_plane_and_with_broken_characters() -> None:
    """Chữ ngoài mặt phẳng cơ bản, biểu tượng cảm xúc và nửa cặp thay thế (tệp hỏng) không làm lệch vị trí."""
    text = "𠮷野 😀a\ud800b \U00010000"  # chữ cuối là chữ đầu tiên nằm ngoài mặt phẳng cơ bản
    starts, ends = token_bounds(text)
    assert [text[s:e] for s, e in zip(starts, ends, strict=True)] == ["𠮷野", "a", "b", "\U00010000"]


hits = st.lists(st.builds(Hit, st.integers(0, 30), st.integers(1, 3), st.integers(0, 3)), max_size=12)


@given(st.text(max_size=100), hits, st.integers(0, 5))
def test_highlighting_marks_exactly_the_hits(raw: str, found: list[Hit], skipped: int) -> None:
    text = normalize_text(raw)
    pieces = highlight(text, found, skipped)
    assert "".join(piece.text for piece in pieces) == text
    assert all(piece.text for piece in pieces)
    shown = [token for piece in pieces if piece.hit for token in tokenize(piece.text)]
    covered = {i - skipped for hit in found for i in range(hit.first, hit.first + hit.length)}
    assert shown == [token for i, token in enumerate(tokenize(text)) if i in covered]


def test_highlight() -> None:
    text = "Trường Đại học Hà Nội; đại, học."
    assert marked(highlight(text, find(text, "đại học"))) == "Trường [Đại học] Hà Nội; [đại], [học]."
    assert marked(highlight(text, find(text, "nội"))) == "Trường Đại học Hà [Nội]; đại, học."
    assert marked(highlight(text, [])) == text


def test_neighbouring_hits_are_marked_as_one() -> None:
    text = "Chùa  Hà Nội, Hà Nội"
    assert marked(highlight(text, find(text, "hà", "nội", "chùa"))) == "[Chùa  Hà Nội], [Hà Nội]"


def test_hits_in_the_title_are_skipped() -> None:
    """Tên bài và nội dung được lập chỉ mục nối liền nhau; cụm từ có thể vắt qua chỗ nối."""
    title, text = "Đại học", "Hà Nội là thủ đô"
    found = find(f"{title}\n\n{text}", "đại học hà", "thủ đô")
    assert marked(highlight(title, found)) == "[Đại học]"
    assert marked(highlight(text, found, count_tokens(title))) == "[Hà] Nội là [thủ đô]"
    assert marked(make_snippet(text, found, count_tokens(title), width=3)) == "[Hà] Nội là …"


def test_snippet_shows_the_part_covering_most_words() -> None:
    filler = " ".join(["chữ"] * 100)
    text = f"toán {filler} toán rời rạc {filler}"
    shown = marked(make_snippet(text, find(text, "toán", "rời", "rạc"), width=20))
    assert "[toán rời rạc]" in shown
    assert shown.startswith("… ") and shown.endswith(" …")
    before, after = shown.split("[toán rời rạc]")
    assert abs(before.count("chữ") - after.count("chữ")) <= 1, "chỗ khớp nằm giữa đoạn trích"


KEYWORDS = ("a", "b", "c d e")


def windows(size: int, width: int) -> list[tuple[int, int]]:
    return [(low, high) for low in range(size) for high in range(low + 1, min(size, low + width) + 1)]


def leaves(found: Sequence[Hit], low: int, high: int) -> set[int]:
    """Từ khóa có chỗ khớp nằm trọn trong các âm tiết low..high-1."""
    return {hit.leaf for hit in found if low <= hit.first and hit.first + hit.length <= high}


def window_shown(text: str, found: list[Hit], width: int) -> int:
    """Số thứ tự âm tiết đầu của đoạn trích, sau khi kiểm rằng đoạn ấy là một cửa sổ liền nhau, đủ dài."""
    size = len(tokenize(text))
    inner = "".join(piece.text for piece in make_snippet(text, found, width=width))
    words = [int(token[1:]) for token in tokenize(inner)]
    first = words[0]
    assert words == list(range(first, first + min(width, size)))
    assert inner.startswith("… ") == (first > 0)
    return first


@given(
    st.lists(st.sampled_from(["a", "b", "c", "c d e", "x"]), min_size=1, max_size=25).map(" ".join),
    st.lists(st.sampled_from([" ", ", ", ". ", "\n", "… "]), min_size=1, max_size=9),
    st.integers(3, 12),
)
@example("x a x x x x a a a", [" "], 3)  # chỗ sớm hơn thắng chỗ nhắc nhiều lần
@example("a x b x x x x x x x a b", [" "], 5)  # chỗ liền nhau thắng chỗ sớm hơn
@example("b a a x x x x x x x a b", [" "], 5)  # và phải đúng thứ tự
@example("c d e x a b x x x x a b c d e", [" "], 6)  # hai trong ba từ liền nhau thì chưa phải nguyên văn
@example("a b x x x x b x x x x c d e", [" "], 12)  # chỗ đủ từ hơn thắng chỗ liền nhau
def test_snippet_is_the_best_window(pattern: str, separators: list[str], width: int) -> None:
    """Đối chứng vét cạn: nhiều từ khóa nhất, rồi đúng nguyên văn các từ khóa ấy, rồi kết thúc sớm nhất."""
    words = pattern.split()
    found = find(pattern, *KEYWORDS)

    def worth(window: tuple[int, int]) -> tuple[int, bool, int, int]:
        low, high = window
        inside = sorted(leaves(found, low, high))
        return len(inside), " ".join(words[low:high]) == " ".join(KEYWORDS[i] for i in inside), -high, low

    text = "".join(f"w{i}{separator}" for i, separator in zip(range(len(words)), cycle(separators)))
    first = window_shown(text, found, width)
    low, high = max(windows(len(words), width), key=worth)
    assert first <= low < high <= first + width


@given(st.integers(1, 31), hits, st.integers(3, 12))
def test_snippet_covers_as_many_keywords_as_possible(size: int, found: list[Hit], width: int) -> None:
    """Đúng cả khi các chỗ khớp đè lên nhau, chẳng hạn một từ khóa nằm trong một cụm từ khóa khác."""
    found = [hit for hit in found if hit.first + hit.length <= size]
    first = window_shown(" ".join(f"w{i}" for i in range(size)), found, width)
    best = max(len(leaves(found, low, high)) for low, high in windows(size, width))
    assert len(leaves(found, first, first + width)) == best


@pytest.mark.parametrize(
    ("hit", "sentences", "first"),
    [
        (30, [], 25),  # không có đầu câu nào gần đó: chỗ khớp nằm giữa đoạn
        (30, [30], 30),  # câu bắt đầu ngay ở chỗ khớp
        (30, [31], 25),  # bắt đầu ở câu này thì mất chỗ khớp
        (30, [22], 22),  # xa nhất còn được nhận: ba phần tư chỗ trống nằm trước chỗ khớp
        (30, [21], 25),
        (30, [23, 26], 26),  # có hai đầu câu thì lấy cái gần vị trí giữa hơn
        (8, [], 0),  # đầu văn bản cũng là đầu câu
        (58, [], 48),  # sát cuối văn bản: vẫn đủ 12 âm tiết
    ],
)
def test_where_the_snippet_starts(hit: int, sentences: list[int], first: int) -> None:
    text = " ".join(f"w{i}." if i + 1 in sentences else f"w{i}" for i in range(60))
    shown = marked(make_snippet(text, [Hit(hit, 1, 0)], width=12))
    assert f"[w{hit}]" in shown
    assert tokenize(shown) == [f"w{i}" for i in range(first, first + 12)]


def test_hits_in_the_title_do_not_pull_the_snippet() -> None:
    text = " ".join(f"w{i}" for i in range(200))
    shown = marked(make_snippet(text, [Hit(0, 1, 0), Hit(101, 1, 1)], skipped=1, width=13))
    assert "[w100]" in shown


def test_a_phrase_longer_than_the_snippet() -> None:
    text = " ".join(f"w{i}" for i in range(40))
    shown = marked(make_snippet(text, [Hit(10, 20, 0)], width=5))
    assert shown == "… [w10 w11 w12 w13 w14] …"


@pytest.mark.parametrize("text", ["", "...", " \n "])
def test_snippet_of_a_text_without_words(text: str) -> None:
    assert make_snippet(text, [Hit(0, 1, 0)]) == []


def test_snippet_of_a_short_text_keeps_everything() -> None:
    text = "(Dòng một)\nDòng hai."
    assert marked(make_snippet(text, find(text, "hai"))) == "(Dòng một) Dòng [hai]."
    assert marked(make_snippet(text, [])) == "(Dòng một) Dòng hai."


def test_without_hits_the_snippet_is_the_beginning() -> None:
    text = " ".join(f"w{i}" for i in range(9))
    assert marked(make_snippet(text, [], width=3)) == "w0 w1 w2 …"
