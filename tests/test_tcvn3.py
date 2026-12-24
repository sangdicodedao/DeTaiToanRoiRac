"""F1: chữ gõ bằng bảng mã TCVN3 được nhận ra và chuyển sang Unicode, chữ Unicode giữ nguyên."""

from __future__ import annotations

import pytest

from visearch.service.app import SAMPLES
from visearch.service.loaders import load
from visearch.service.tcvn3 import decode, to_unicode

# Mỗi hàng: các mã theo thứ tự trong bảng, và chữ mà phông TCVN3 vẽ ra ở mã đó.
TABLE = [
    ("¡¢£¤¥¦§", "ĂÂÊÔƠƯĐ"),
    ("¨©ª«¬\u00ad®", "ăâêôơưđ"),
    ("µ¶·¸¹", "àảãáạ"),
    ("»¼½¾Æ", "ằẳẵắặ"),
    ("ÇÈÉÊË", "ầẩẫấậ"),
    ("ÌÎÏÐÑ", "èẻẽéẹ"),
    ("ÒÓÔÕÖ", "ềểễếệ"),
    ("×ØÜÝÞ", "ìỉĩíị"),
    ("ßáâãä", "òỏõóọ"),
    ("åæçèé", "ồổỗốộ"),
    ("êëìíî", "ờởỡớợ"),
    ("ïñòóô", "ùủũúụ"),
    ("õö÷øù", "ừửữứự"),
    ("úûüýþ", "ỳỷỹýỵ"),
]


@pytest.mark.parametrize(("codes", "letters"), TABLE)
def test_every_code_is_known(codes: str, letters: str) -> None:
    assert decode(codes) == letters


@pytest.mark.parametrize(
    ("old", "expected"),
    [
        ("Céng hoµ x· héi chñ nghÜa ViÖt Nam", "Cộng hoà xã hội chủ nghĩa Việt Nam"),
        ("§éc lËp - Tù do - H¹nh phóc", "Độc lập - Tự do - Hạnh phúc"),
        ("Tr\u00adêng §¹i häc, ®iÒu 5 kho¶n 2", "Trường Đại học, điều 5 khoản 2"),
        ("TR\u00adêNG §¹I HäC", "TRƯỜNG ĐẠI HỌC"),  # phông chữ hoa .VnTimeH
    ],
)
def test_old_lines_are_converted(old: str, expected: str) -> None:
    assert to_unicode(old) == expected


@pytest.mark.parametrize("path", sorted(SAMPLES.iterdir()), ids=lambda path: path.stem)
def test_real_documents_survive_the_round_trip(path) -> None:  # type: ignore[no-untyped-def]
    """Bài thật giữ nguyên khi đã là Unicode, và trở về như cũ sau khi gõ lại bằng TCVN3."""
    text = load(path.name, path.read_bytes()).text
    assert to_unicode(text) == text
    code_of = {letter: code for codes, letters in TABLE for code, letter in zip(codes, letters, strict=True)}
    # Bảng mã này không có chữ hoa mang dấu thanh, trừ phông .VnTimeH.
    old = "".join(code_of.get(char) or code_of.get(char.lower()) or char for char in text)
    assert old != text
    assert to_unicode(old).lower() == text.lower()


@pytest.mark.parametrize(
    "line",
    [
        "Windows® và Word® là nhãn hiệu của Microsoft, © 2024",
        "«Không có gì quý hơn độc lập, tự do»",
        "Mẫu dày 5 µm, nặng ½ g, ở 25 °C ± 2; xem §3a và chú thích¹",
        "Ma trận m×n nhân n×p, x·y, ¬p, A\u00adB",
        "Đ\u00adường d\u00adẫn có dấu ngắt từ ẩn",
        "Le théâtre français, né à Orléans, a été créé près de l’hôtel",
        "Über die Größe der Häuser; Åsa går på gatan; ¿Cómo está el niño?",
    ],
)
def test_other_lines_are_left_alone(line: str) -> None:
    assert to_unicode(line) == line
    mixed = f"{line}\nH¹nh phóc\nPhần này đã gõ bằng Unicode"
    assert to_unicode(mixed) == f"{line}\nHạnh phúc\nPhần này đã gõ bằng Unicode"


def test_short_lines_follow_the_rest_of_the_document() -> None:
    assert to_unicode("Ghi chó") == "Ghi chó", "một mình thì không đủ để kết luận"
    assert to_unicode("Tr\u00adêng §¹i häc\nGhi chó") == "Trường Đại học\nGhi chú"
    assert to_unicode("Tr\u00adêng §¹i häc\nGhi chó\nĐã đóng dấu") == "Trường Đại học\nGhi chó\nĐã đóng dấu"
