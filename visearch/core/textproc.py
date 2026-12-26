"""Tiền xử lý văn bản tiếng Việt (F1): Unicode, vị trí dấu thanh, tách âm tiết.

Mỗi "từ" của chỉ mục là một âm tiết đã chuẩn hóa. Từ ghép ("đại học") được tìm bằng
truy vấn cụm từ, nên không cần bộ tách từ thống kê.
"""

from __future__ import annotations

import re
import unicodedata
from functools import cache, lru_cache

# Năm dấu thanh ở dạng tổ hợp: huyền, sắc, ngã, hỏi, nặng.
TONE_MARKS = "\u0300\u0301\u0303\u0309\u0323"
_VOWELS = frozenset("aăâeêioôơuưy")
_MARKED_VOWELS = frozenset("ăâêôơư")
_CODAS = frozenset({"", "c", "ch", "m", "n", "ng", "nh", "p", "t"})

# Âm đầu và vần của âm tiết tiếng Việt, viết không có dấu thanh.
_ONSETS = ("", *"b c ch d đ g gh gi h k kh l m n ng ngh nh p ph qu r s t th tr v x".split())
_RIMES = frozenset(
    """
    a ac ach ai am an ang anh ao ap at au ay ăc ăm ăn ăng ăp ăt âc âm ân âng âp ât âu ây
    e ec em en eng eo ep et ê êch êm ên ênh êp êt êu
    i ia ich im in inh ip it iu iêc iêm iên iêng iêp iêt iêu
    o oc oi om on ong op ot oa oac oach oai oam oan oang oanh oao oap oat oay oăc oăm oăn oăng oăt oe oem oen oeo oet
    ooc oong ô ôc ôi ôm ôn ông ôp ôt ơ ơi ơm ơn ơp ơt
    u ua uc ui um un ung up ut uâng uân uât uây uê uêch uênh uêu uôc uôi uôm uôn uông uôt uơ uy uya uych uyn uynh uyp
    uyt uyu uyên uyêt ư ưa ưc ưi ưm ưn ưng ưt ưu ươc ươi ươm ươn ương ươp ươt ươu
    y ych yn ynh yp yt yu yêm yên yêng yêt yêu
    """.split()
)

# Ký tự không hiện ra nhưng cắt đôi âm tiết: gạch nối mềm, khoảng trắng rộng 0, dấu BOM.
_INVISIBLE = "\u00ad\u200b\u200c\u200d\u2060\ufeff"

# Trong một âm tiết đã viết thường: chữ Eth (ð) trông giống đ và rất hay gặp trong văn bản cũ; số mũ và chỉ số
# dưới không có trên bàn phím; "İ".lower() của Python để thừa một dấu chấm tổ hợp.
_LETTERS = str.maketrans("\u00f0⁰¹²³⁴⁵⁶⁷⁸⁹₀₁₂₃₄₅₆₇₈₉", "\u011101234567890123456789", "\u0307")

# Chuẩn hóa từng khúc: hàm NFC của Python chậm bậc hai trên Windows khi văn bản dài vài triệu ký tự. Cắt ngay
# trước một ký tự ASCII thì kết quả không đổi, vì ký tự ASCII không bao giờ ghép với ký tự đứng trước nó.
_CHUNKS = re.compile(r".{1,100000}(?=[\x00-\x7f]|\Z)|.+", re.DOTALL)

TOKEN_RE = re.compile(r"[^\W_]+")
_QUERY_WORD_RE = re.compile(r"(?:[^\W_]|\*)+")

# Phím của hai bộ gõ thông dụng. Dấu huyền, sắc, ngã, hỏi, nặng: Telex gõ f s x r j, VNI gõ 2 1 4 3 5.
_TONE_KEYS = dict(zip("fsxrj21435", TONE_MARKS * 2, strict=True))
_HORNS = (("uo", "ươ"), ("u", "ư"), ("o", "ơ"))
_SHAPE_KEYS = {
    "a": (("a", "â"),),
    "e": (("e", "ê"),),
    "o": (("o", "ô"),),
    "d": (("d", "đ"),),
    "w": (("a", "ă"), *_HORNS),
    "6": (("a", "â"), ("e", "ê"), ("o", "ô")),
    "7": _HORNS,
    "8": (("a", "ă"),),
    "9": (("d", "đ"),),
}


def normalize_text(text: str) -> str:
    """Đưa văn bản về dạng dựng sẵn NFC, bỏ ký tự ẩn và sửa chữ Đ gõ nhầm bằng chữ Eth.

    Ký tự ẩn phải bỏ trước khi chuẩn hóa, vì nó có thể nằm giữa một chữ cái và dấu của chữ đó. Hàm này lũy
    đẳng, nên văn bản lấy từ kho ra không cần chuẩn hóa lại.
    """
    if text.isascii():
        return text
    for char in _INVISIBLE:
        text = text.replace(char, "")
    text = "".join(unicodedata.normalize("NFC", chunk) for chunk in _CHUNKS.findall(text))
    return text.replace("\u00d0", "\u0110").replace("\u00f0", "\u0111")


def _split_tone(char: str) -> tuple[str, str]:
    """Tách một ký tự thành (chữ không dấu thanh, dấu thanh hoặc chuỗi rỗng)."""
    parts = unicodedata.normalize("NFD", char)
    tone = "".join(c for c in parts if c in TONE_MARKS)
    if not tone:
        return char, ""
    base = "".join(c for c in parts if c not in TONE_MARKS)
    return unicodedata.normalize("NFC", base), tone


def has_tone(word: str) -> bool:
    """Từ có dấu thanh không; dấu mũ, dấu móc và chữ đ không phải dấu thanh."""
    return any(_split_tone(char)[1] for char in word)


def tone_position(letters: str) -> int | None:
    """Vị trí đặt dấu thanh của một âm tiết đã bỏ dấu thanh; None nếu vần không phải vần tiếng Việt.

    Quy tắc (kiểu cũ: hòa, khỏe, thúy):
      1. có nguyên âm mang dấu phụ (ă â ê ô ơ ư): đặt ở nguyên âm như vậy cuối cùng;
      2. có phụ âm cuối: đặt ở nguyên âm cuối;
      3. âm tiết mở: một hoặc hai nguyên âm đặt ở nguyên âm đầu, ba nguyên âm đặt ở giữa.
    """
    n = len(letters)
    start = 0
    while start < n and letters[start] not in _VOWELS:
        start += 1
    # "qu" luôn là âm đầu; "gi" là âm đầu khi còn nguyên âm đứng sau (già, giếng; khác gì, gìn).
    glide = letters[: start + 1]
    if glide == "qu" or (glide == "gi" and start + 1 < n and letters[start + 1] in _VOWELS):
        start += 1
    end = start
    while end < n and letters[end] in _VOWELS:
        end += 1
    if not 1 <= end - start <= 3 or letters[end:] not in _CODAS:
        return None
    marked = [i for i in range(start, end) if letters[i] in _MARKED_VOWELS]
    if marked:
        return marked[-1]
    if end < n:
        return end - 1
    return start + (1 if end - start == 3 else 0)


def is_syllable(word: str) -> bool:
    """Chữ này có thể là một âm tiết tiếng Việt không: âm đầu và vần đều có thật.

    Dấu thanh không được xét; chữ gõ không dấu ("truong") chỉ cần trùng với một vần đã bỏ dấu.
    """
    letters = "".join(_split_tone(char)[0] for char in word)
    rimes = _bare_rimes() if letters.isascii() else _RIMES
    return any(letters.startswith(onset) and letters[len(onset) :] in rimes for onset in _ONSETS)


@cache
def _bare_rimes() -> frozenset[str]:
    return frozenset(map(strip_diacritics, _RIMES))


def _lowered(raw: str) -> str:
    return unicodedata.normalize("NFC", raw.lower()).translate(_LETTERS)


@lru_cache(maxsize=1 << 18)
def canonical(raw: str) -> str:
    """Dạng chuẩn của một âm tiết: chữ thường, NFC, dấu thanh đặt đúng một vị trí.

    "Hoà", "hòa" và "HÒA" cùng cho "hòa"; "m²" cho "m2". Từ nước ngoài chỉ giữ nguyên chỗ đặt dấu khi vần của nó
    không giống vần tiếng Việt: "señor" không đổi, còn "Zoé" thành "zóe". Truy vấn và tài liệu cùng qua hàm này
    nên vẫn tìm thấy nhau.
    """
    word = _lowered(raw)
    if word.isascii():
        return word
    letters: list[str] = []
    tones: list[tuple[str, str]] = []
    for char in word:
        base, tone = _split_tone(char)
        letters.append(base)
        if tone:
            tones.append((base, tone))
    if len(tones) != 1 or tones[0][0] not in _VOWELS or len(tones[0][1]) != 1:
        return word
    position = tone_position("".join(letters))
    if position is None:
        return word
    letters[position] += tones[0][1]
    return unicodedata.normalize("NFC", "".join(letters))


def decode_keys(word: str) -> list[str]:
    """Âm tiết định viết khi quên bật bộ gõ: "truowngf" (Telex) và "truong72" (VNI) đều cho "trường".

    Một phím dấu phụ có thể thuộc về nhiều chữ đứng trước nó, nên thử hết rồi giữ lại những âm tiết có thật.
    """
    guesses, tone = {""}, ""
    for key in word:
        shaped = {g.replace(a, b) for g in guesses for a, b in _SHAPE_KEYS.get(key, ()) if a in g}
        if key in _TONE_KEYS and any(not _VOWELS.isdisjoint(g) for g in guesses):
            tone = _TONE_KEYS[key]
        elif shaped:
            guesses = shaped
        else:
            guesses = {g + ("ư" if key == "w" else key) for g in guesses}
    found = []
    for letters in sorted(guesses):
        at = tone_position(letters) if is_syllable(letters) else None
        if at is not None:
            found.append(canonical(letters[: at + 1] + tone + letters[at + 1 :]))
    return [syllable for syllable in found if syllable != word]


def tokenize(text: str) -> list[str]:
    """Danh sách âm tiết chuẩn hóa theo thứ tự xuất hiện."""
    return [canonical(raw) for raw in TOKEN_RE.findall(normalize_text(text))]


def query_words(text: str) -> list[str]:
    """Như ``tokenize``, nhưng giữ dấu * dính với chữ: "Công*" cho mẫu "công*".

    Dấu thanh trong mẫu để nguyên chỗ, vì chưa biết cả từ thì chưa biết nó phải nằm đâu.
    """
    found = []
    for raw in _QUERY_WORD_RE.findall(normalize_text(text)):
        if "*" not in raw:
            found.append(canonical(raw))
        elif raw.strip("*"):
            found.append(re.sub(r"\*+", "*", _lowered(raw)))
    return found


def count_tokens(normalized: str) -> int:
    """Số âm tiết của một văn bản ngắn đã chuẩn hóa."""
    return len(TOKEN_RE.findall(normalized))


@lru_cache(maxsize=1 << 18)
def strip_diacritics(word: str) -> str:
    """Bỏ mọi dấu: "trường" thành "truong", "đại" thành "dai"."""
    if word.isascii():
        return word
    parts = unicodedata.normalize("NFD", word)
    bare = "".join(c for c in parts if not unicodedata.combining(c))
    return bare.replace("đ", "d").replace("Đ", "D")


@lru_cache(maxsize=1 << 16)
def _symbol(char: str) -> int:
    base, tone = _split_tone(char)
    if len(base) != 1 or len(tone) != 1:
        return ord(char) * 8
    return ord(base) * 8 + TONE_MARKS.index(tone) + 1


def symbol_codes(word: str) -> list[int]:
    """Mã hóa từng chữ thành ``8 * mã chữ nền + số hiệu dấu thanh`` (dùng cho Levenshtein).

    Phép mã hóa là đơn ánh; hai chữ chỉ khác dấu thanh có cùng thương khi chia cho 8.
    """
    return [_symbol(char) for char in word]
