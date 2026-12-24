"""Nhận ra chữ gõ bằng bảng mã TCVN3 (các phông .VnTime, .VnArial…) và chuyển sang Unicode (F1).

Văn bản cơ quan trước thời Unicode phần lớn dùng bảng mã này. Nó mượn chỗ của ký tự Tây Âu: phông chữ vẽ
"¸" thành "á", "®" thành "đ", nên không có phông đó thì "các" hiện ra là "c¸c". Tệp không ghi bảng mã, vì
vậy phải đoán từ nội dung: đọc theo bảng mã nào ra nhiều âm tiết tiếng Việt hơn thì đó là bảng mã đúng.
"""

from __future__ import annotations

import re
import unicodedata
from functools import lru_cache

from ..core.textproc import TONE_MARKS, tone_position

_CODES = "¡¢£¤¥¦§¨©ª«¬\u00ad®µ¶·¸¹»¼½¾ÆÇÈÉÊËÌÎÏÐÑÒÓÔÕÖ×ØÜÝÞßáâãäåæçèéêëìíîïñòóôõö÷øùúûüýþ"
_LETTERS = "ĂÂÊÔƠƯĐăâêôơưđàảãáạằẳẵắặầẩẫấậèẻẽéẹềểễếệìỉĩíịòỏõóọồổỗốộờởỡớợùủũúụừửữứựỳỷỹýỵ"
_TABLE = str.maketrans(_CODES, _LETTERS)

_WORD = re.compile(f"(?:[^\\W\\d_]|[{_CODES}\u0300-\u036f])+")
_ENCODED = re.compile(f"[a-zA-Z{_CODES}]+")
# Cách viết chỉ TCVN3 mới có: ký hiệu kẹp giữa hai chữ ("c¸c", "kh«ng"), ® hoặc § đứng đầu từ ("®i", "§iÒu"),
# chữ hoa có dấu đứng sau chữ thường ("viÖt"). Không kể "m×n", "x·y", "µm", "¬p", "Word®", "§II": văn bản
# Unicode cũng có.
_SIGN = re.compile("[a-zA-Z][¡-\u00adµ¶¸-¾][a-zA-ZÆ-þ]|[®§][a-z¡-þ]|[a-z][Æ-ÖØ-Þ]")
_CAPITALS = re.compile(r"\b(?=\w*[A-ZĂÂÊÔƠƯĐ]\w*[A-ZĂÂÊÔƠƯĐ])[^\Wa-z]+\b")
_ONSET = re.compile("(?:[bcdđghklmnpqrstvx]|[cgknpt]h|ngh?|tr)?(?=[aăâeêioôơuưy])")


def to_unicode(text: str) -> str:
    """Chuyển các dòng TCVN3 sang Unicode, giữ nguyên các dòng khác.

    Bài không có từ nào chỉ đọc được theo Unicode là bài gõ trọn bằng TCVN3: chuyển cả những dòng quá ngắn
    để tự nhận ra ("Ghi chó").
    """
    scores = _scores(text)
    if 2 in scores and -1 not in scores:
        return decode(text)
    return "\n".join(decode(line) if _is_encoded(line) else line for line in text.split("\n"))


def _is_encoded(line: str) -> bool:
    """Có từ chắc chắn là TCVN3, và đọc theo TCVN3 thì được nhiều âm tiết hơn."""
    scores = _scores(line)
    return 2 in scores and sum(scores) > 0


def _scores(text: str) -> list[int]:
    return [_score(word) for word in _WORD.findall(text)] if _SIGN.search(text) else []


def decode(text: str) -> str:
    """Đọc mọi ký tự theo TCVN3."""
    # Phông chữ hoa (.VnTimeH) dùng chung mã với chữ thường có dấu, nên "CéNG" là "CỘNG".
    return _CAPITALS.sub(lambda match: match.group().upper(), text.translate(_TABLE))


def count_syllables(text: str) -> int:
    """Số âm tiết tiếng Việt viết đúng trong văn bản Unicode."""
    return sum(map(_is_syllable, _WORD.findall(text)))


@lru_cache(maxsize=1 << 16)
def _score(word: str) -> int:
    """-1 nếu từ chỉ đọc được theo Unicode, 1 nếu chỉ đọc được theo TCVN3, 2 nếu còn viết kiểu chỉ TCVN3 có."""
    encoded = _ENCODED.fullmatch(word) is not None and _is_syllable(decode(word))
    score = encoded - _is_syllable(word)
    return 2 if score == 1 and _SIGN.search(word) else score


@lru_cache(maxsize=1 << 16)
def _is_syllable(word: str) -> bool:
    """Từ có viết đúng như một âm tiết tiếng Việt không: âm đầu, vần, dấu thanh, chữ hoa chữ thường."""
    word = word.replace("\u00ad", "")
    if word not in (word.lower(), word.upper(), word.capitalize()):
        return False
    parts = unicodedata.normalize("NFD", word.lower())
    tone = "".join(char for char in parts if char in TONE_MARKS)
    letters = unicodedata.normalize("NFC", "".join(char for char in parts if char not in TONE_MARKS))
    if letters.endswith(("c", "ch", "p", "t")) and tone not in ("\u0301", "\u0323"):  # chỉ đi với sắc, nặng
        return False
    return len(tone) <= 1 and bool(_ONSET.match(letters)) and tone_position(letters) is not None
