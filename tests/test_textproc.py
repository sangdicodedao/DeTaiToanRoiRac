"""F1: chuẩn hóa Unicode, vị trí dấu thanh, tách âm tiết, bỏ dấu."""

from __future__ import annotations

import re
import unicodedata

import pytest
from hypothesis import given
from hypothesis import strategies as st

from visearch.core import textproc
from visearch.core.textproc import (
    canonical,
    decode_keys,
    has_tone,
    is_syllable,
    normalize_text,
    query_words,
    strip_diacritics,
    symbol_codes,
    tokenize,
)

from .oracle import TONES, without

VIETNAMESE = "aàáảãạăằắẳẵặâầấẩẫậbcdđeèéẻẽẹêềếểễệghiìíỉĩịklmnoòóỏõọôồốổỗộơờớởỡợpqrstuùúủũụưừứửữựvxyỳýỷỹỵ"
syllables = st.text(VIETNAMESE, min_size=1, max_size=8)


@pytest.mark.parametrize(
    ("new_style", "old_style"),
    [
        ("hoà", "hòa"), ("hoá", "hóa"), ("hoả", "hỏa"), ("toạ", "tọa"), ("khoẻ", "khỏe"),
        ("thuý", "thúy"), ("thuỷ", "thủy"), ("uỷ", "ủy"), ("loà", "lòa"), ("xoè", "xòe"),
        ("qủa", "quả"), ("gìơ", "giờ"), ("ngòai", "ngoài"), ("khủyu", "khuỷu"), ("tóan", "toán"),
    ],
)  # fmt: skip
def test_both_tone_placements_become_one(new_style: str, old_style: str) -> None:
    assert canonical(new_style) == canonical(old_style) == old_style
    assert canonical(new_style.upper()) == old_style


@pytest.mark.parametrize(
    "word",
    ["quý", "quả", "già", "giếng", "gì", "gìn", "giữ", "toán", "khuỷu", "ngoằn", "nguyễn", "rượu",
     "khuya", "thuở", "hoàng", "tiếng", "yêu", "ngoài", "khoái", "oái"],
)  # fmt: skip
def test_correct_syllables_do_not_change(word: str) -> None:
    assert canonical(word) == word


@pytest.mark.parametrize("word", ["café", "señor", "müller", "naïve", "résumé", "covid", "x1"])
def test_foreign_words_keep_their_marks(word: str) -> None:
    assert canonical(word) == word


@given(syllables)
def test_canonical_form_is_a_fixed_point_and_ignores_unicode_form(word: str) -> None:
    once = canonical(word)
    assert canonical(once) == once
    assert canonical(unicodedata.normalize("NFD", word)) == once
    assert canonical(word.upper()) == once
    assert strip_diacritics(once) == strip_diacritics(word), "chỉ được dời dấu, không đổi chữ"


@given(st.text(VIETNAMESE + VIETNAMESE.upper() + " .,-_\n", max_size=60))
def test_tokens_do_not_depend_on_composed_or_decomposed_input(text: str) -> None:
    assert tokenize(unicodedata.normalize("NFD", text)) == tokenize(unicodedata.normalize("NFC", text))


def test_tokenize() -> None:
    text = "Trường ĐH Việt-Nhật (VJU), thành lập 21/7/2014; e_mail: Ðại học Hoà Bình."
    assert tokenize(text) == [
        "trường", "đh", "việt", "nhật", "vju", "thành", "lập", "21", "7", "2014",
        "e", "mail", "đại", "học", "hòa", "bình",
    ]  # fmt: skip
    assert tokenize(" ,.;") == []


@pytest.mark.parametrize(
    ("text", "tokens"),
    [
        ("Vi\u200bệt Nam", ["việt", "nam"]),
        ("khoa\u00ad học", ["khoa", "học"]),
        ("\ufeffTên", ["tên"]),
        ("a\u200d\u0301", ["á"]),
        ("120 m² H₂O", ["120", "m2", "h2o"]),
        ("İzmir", ["izmir"]),
        ("Ðà ðại", ["đà", "đại"]),
    ],
)
def test_characters_nobody_can_type_into_a_search_box(text: str, tokens: list[str]) -> None:
    assert tokenize(text) == tokens


@pytest.mark.parametrize(
    ("text", "words"),
    [
        ("Công* Nghệ", ["công*", "nghệ"]),
        ("TH*NG, *Egger!", ["th*ng", "*egger"]),
        ("a**b*** * ** c", ["a*b*", "c"]),
        ("đại-h*", ["đại", "h*"]),
        ("tr\u01b0\u01a1\u0300* hoà", ["trườ*", "hòa"]),
        ("hoà*", ["hoà*"]),  # chưa biết cả từ thì chưa dời được dấu thanh
        ("m²*", ["m2*"]),
        ("_*_", []),
    ],
)
def test_query_words(text: str, words: list[str]) -> None:
    assert query_words(text) == words


@given(st.text())
def test_query_words_are_tokens_when_there_is_no_star(text: str) -> None:
    assert query_words(text.replace("*", " ")) == tokenize(text.replace("*", " "))


@given(st.text(max_size=80))
def test_normalizing_twice_changes_nothing(text: str) -> None:
    once = normalize_text(text)
    assert normalize_text(once) == once


@given(st.text(st.sampled_from("aế\u0301\u0323\u0308 ề\u1100\u1161\u11a8é"), max_size=40))
def test_normalizing_in_chunks_equals_normalizing_at_once(text: str) -> None:
    whole = unicodedata.normalize("NFC", text)
    small = re.compile(textproc._CHUNKS.pattern.replace("100000", "3"), re.DOTALL)
    assert "".join(unicodedata.normalize("NFC", chunk) for chunk in small.findall(text)) == whole
    assert normalize_text(text) == whole


@pytest.mark.parametrize(
    "word",
    ["trường", "nguyễn", "khuỷu", "quyết", "quốc", "gì", "giếng", "già", "ngoằn", "ương", "y", "ý", "rượu",
     "truong", "nguyen", "quoc", "duoc", "xoong"],
)  # fmt: skip
def test_real_syllables(word: str) -> None:
    assert is_syllable(word)


@pytest.mark.parametrize("word", ["hocj", "trươnng", "trưongg", "google", "zalo", "kwh", "2024", "ngh", "ăâ", ""])
def test_not_a_syllable(word: str) -> None:
    assert not is_syllable(word)


TELEX = {"ă": "aw", "â": "aa", "ê": "ee", "ô": "oo", "ơ": "ow", "ư": "uw", "đ": "dd"} | dict(
    zip(TONES, "fsxrj", strict=True)
)
VNI = {"ă": "a8", "â": "a6", "ê": "e6", "ô": "o6", "ơ": "o7", "ư": "u7", "đ": "d9"} | dict(
    zip(TONES, "21435", strict=True)
)


def type_with(keys: dict[str, str], word: str, late: bool) -> str:
    """Chuỗi phím gõ ra ``word``; ``late`` để các phím dấu ở cuối từ, mỗi phím một lần, như nhiều người quen làm."""
    letters = marks = tone = ""
    for char in word:
        base = without(char, TONES)
        tone += "".join(keys[mark] for mark in unicodedata.normalize("NFD", char) if mark in TONES)
        typed = keys.get(base, base)
        first, rest = typed[0], typed[1:]
        letters += first + ("" if late else rest)
        marks += "".join(key for key in rest if late and key not in marks)
    return letters + marks + tone


@pytest.mark.parametrize(
    "word",
    ["trường", "đại", "học", "việt", "nguyễn", "khuỷu", "quyết", "ngoài", "hòa", "gì", "thuở", "hoặc", "mưa",
     "được", "nước", "đường", "rượu", "giếng", "quốc", "chiến", "lắm", "ấy", "xoắn", "người", "ử"],
)  # fmt: skip
@pytest.mark.parametrize("keys", [TELEX, VNI])
def test_words_typed_without_an_input_method(word: str, keys: dict[str, str]) -> None:
    assert word in decode_keys(type_with(keys, word, late=False))
    assert word in decode_keys(type_with(keys, word, late=True))


def test_telex_w_alone_is_a_letter() -> None:
    assert decode_keys("trwng") == ["trưng"]
    assert decode_keys("nwowcs") == ["nước"]


@pytest.mark.parametrize("word", ["google", "covid19", "facebook", "h5n1", "2024", "coffee", "ba", "truong", ""])
def test_ordinary_words_are_not_keystrokes(word: str) -> None:
    assert decode_keys(word) == []


@pytest.mark.parametrize(
    ("word", "bare"), [("trường", "truong"), ("đại", "dai"), ("Đặng", "Dang"), ("abc", "abc"), ("ư", "u")]
)
def test_strip_diacritics(word: str, bare: str) -> None:
    assert strip_diacritics(word) == bare


@given(syllables)
def test_only_the_five_marks_are_tones(word: str) -> None:
    assert has_tone(word) == (without(word, TONES) != word)


@pytest.mark.parametrize("letters", ["", "b", "ngh", "aaaa", "abx", "world"])
def test_no_tone_position_without_a_vietnamese_rime(letters: str) -> None:
    assert textproc.tone_position(letters) is None


@given(st.sampled_from(VIETNAMESE), st.sampled_from(VIETNAMESE))
def test_symbol_codes_separate_letter_and_tone(a: str, b: str) -> None:
    (x,), (y,) = symbol_codes(a), symbol_codes(b)
    assert (x == y) == (a == b), "phép mã hóa phải là đơn ánh"
    assert (x >> 3 == y >> 3) == (without(a, TONES) == without(b, TONES))


def test_symbols_outside_vietnamese_are_still_distinct() -> None:
    assert len(set(symbol_codes("a日é9\u0301"))) == 5
