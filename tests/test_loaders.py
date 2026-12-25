"""F1, R6: đọc TXT, DOCX, PDF; tệp hỏng cho thông báo rõ ràng chứ không làm sập ứng dụng."""

from __future__ import annotations

import io
import unicodedata
import zipfile
from contextlib import suppress
from time import perf_counter

import docx
import pytest
from hypothesis import given
from hypothesis import strategies as st

from visearch.service import loaders
from visearch.service.app import SAMPLES
from visearch.service.loaders import LoadError, load

from .files import blank_pdf, docx_bytes, docx_of, locked_pdf, saved, text_pdf

TEXT = "Trường Đại học Hòa Bình"
OLD_FONT = "Tr\u00adêng §¹i häc Hßa B×nh"  # cùng câu đó gõ bằng phông .VnTime
OLE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + bytes(504)  # phần đầu của .doc, và của .docx đặt mật khẩu


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig", "utf-16", "utf-32"])
def test_text_encodings(encoding: str) -> None:
    assert load("a.txt", TEXT.encode(encoding)) == (TEXT, None)


def test_old_vietnamese_windows_encoding() -> None:
    # cp1258 ghi dấu thanh thành ký tự riêng; kết quả vẫn phải về dạng dựng sẵn.
    data = b"Tr\xfd\xf5\xccng \xd0a\xf2i ho\xf2c"
    assert load("cu.TXT", data) == ("Trường Đại học", None)
    assert load("cu.txt", b"h\xf5n nh\xfd") == ("hơn như", None)


@pytest.mark.parametrize(
    "text",
    [
        "Il aurait dû partir plus tôt. L’été dernier, il était à Paris, où il déjeunait là",
        "São Paulo não tem praias; as ações dos irmãos são boas",
        "Così è più bello: lunedì e venerdì",
        "Mañana el niño comerá; Škoda, Žižek",
        "Copyright © 2024 ACME® Corporation, §3, 5 µm",
    ],
)
def test_western_files_keep_their_letters(text: str) -> None:
    """Tệp 8 bit tiếng nước ngoài không bị nhận nhầm thành tiếng Việt gõ bằng bảng mã cũ."""
    assert load("a.txt", text.encode("cp1252")) == (text, None)


@pytest.mark.parametrize(
    ("name", "data"),
    [
        ("8bit.txt", OLD_FONT.encode("cp1252")),
        ("utf8.txt", OLD_FONT.encode()),
        ("a.docx", docx_bytes(OLD_FONT)),
        ("a.pdf", text_pdf(OLD_FONT.encode("cp1252"))),
    ],
    ids=lambda value: value if isinstance(value, str) else "",
)
def test_old_fonts_become_unicode_and_the_user_is_told(name: str, data: bytes) -> None:
    text, note = load(name, data)
    assert text == TEXT
    assert note is not None
    assert ".VnTime" in note


def test_decomposed_and_invisible_characters_are_cleaned() -> None:
    messy = "\ufeff" + unicodedata.normalize("NFD", TEXT) + "\u200b  \r\n\r\n\r\n\r\nhết\u00ad\r"
    assert load("a.txt", messy.encode()).text == f"{TEXT}\n\nhết"


def test_long_runs_of_blanks_do_not_stall_the_server() -> None:
    started = perf_counter()
    assert load("a.txt", b"xin" + b" " * 40_000 + b"chao \n").text.split() == ["xin", "chao"]
    assert perf_counter() - started < 2, "thời gian phải tỷ lệ với độ dài, không phải bình phương độ dài"


def test_pdf_characters_that_cannot_be_stored() -> None:
    """Ký hiệu toán trong PDF có khi chỉ ứng với nửa cặp ký tự thay thế, hoặc với ký tự NUL."""
    data = text_pdf(b"aXbYc", {"X": "\ud835", "Y": "\x00"})
    assert load("a.pdf", data).text == "a\ufffdb c"


@pytest.mark.parametrize("algorithm", ["RC4-128", "AES-128", "AES-256"])
def test_protected_pdf(algorithm: str) -> None:
    data = text_pdf(b"Quy che")
    assert load("a.pdf", locked_pdf(data, "", algorithm)).text == "Quy che", "chỉ cấm in thì vẫn đọc được"
    with pytest.raises(LoadError, match="mật khẩu"):
        load("a.pdf", locked_pdf(data, "1234", algorithm))


PARAGRAPH = "<w:p><w:r><w:t>đầu</w:t></w:r></w:p>"
TOP = f'<w:tr><w:tc><w:tcPr><w:vMerge w:val="restart"/></w:tcPr>{PARAGRAPH}</w:tc></w:tr>'
BELOW = "<w:tr><w:tc><w:tcPr><w:vMerge/></w:tcPr><w:p/></w:tc></w:tr>"


@pytest.mark.parametrize(
    "body",
    [f"<w:tbl>{TOP}{BELOW * 400}</w:tbl>", PARAGRAPH + "<w:p/>" * 500_000],
    ids=["ô gộp dọc 400 hàng", "500 000 đoạn trống"],
)
def test_docx_is_read_in_linear_time(body: str) -> None:
    data = docx_of(body)
    started = perf_counter()
    assert load("a.docx", data).text == "đầu"
    assert perf_counter() - started < 5


def test_docx_keeps_paragraphs_and_tables_in_order() -> None:
    data = docx_bytes("Mở đầu", table=[["Tên", "Tuổi"], ["An", "20"]], after="Kết thúc")
    assert load("a.docx", data).text == "Mở đầu\nTên\tTuổi\nAn\t20\nKết thúc"


def test_docx_reads_merged_cells_once() -> None:
    document = docx.Document()
    grid = document.add_table(rows=3, cols=3)
    grid.cell(0, 0).merge(grid.cell(0, 1)).text = "ngang"
    grid.cell(0, 2).text = "riêng"
    grid.cell(1, 0).merge(grid.cell(2, 0)).text = "dọc"
    for row, text in ((1, "a"), (2, "b")):
        grid.cell(row, 1).text = text
    grid.cell(2, 2).add_table(rows=1, cols=1).cell(0, 0).text = "bảng con"
    assert load("a.docx", saved(document.save)).text == "ngang\triêng\ndọc\ta\nb\t bảng con"


def run(text: str) -> str:
    return f'<w:r><w:t xml:space="preserve">{text}</w:t></w:r>'


def symbol(text: str) -> str:
    return f"<m:r><m:t>{text}</m:t></m:r>"


BOX = f"<w:txbxContent><w:p>{run('Trong hộp')}</w:p></w:txbxContent>"
SQUARE = f"<m:sSup><m:e>{symbol('n')}</m:e><m:sup>{symbol('2')}</m:sup></m:sSup>"
HALF = f"<m:f><m:num>{SQUARE}</m:num><m:den>{symbol('2')}</m:den></m:f>"
ROOT = f"<m:rad><m:deg/><m:e>{symbol('n')}</m:e></m:rad>"
UNION = (
    f'<m:nary><m:naryPr><m:chr m:val="⋃"/></m:naryPr><m:sup>{symbol(chr(0x200B))}</m:sup>'
    f"<m:e>{symbol('A')}</m:e></m:nary>"
)
RANGE = f'<m:d><m:dPr><m:begChr m:val="["/></m:dPr><m:e>{symbol("0;")}{ROOT}</m:e></m:d>'
SUM = (
    f'<m:nary><m:naryPr><m:chr m:val="∑"/></m:naryPr><m:sub>{symbol("i=1")}</m:sub><m:sup>{symbol("n")}</m:sup>'
    f"<m:e>{symbol('x')}</m:e></m:nary>"
)


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        (
            f"<w:p>{run('Họ tên: ')}<w:sdt><w:sdtContent>{run('Nguyễn Văn An')}</w:sdtContent></w:sdt></w:p>",
            "Họ tên: Nguyễn Văn An",
        ),
        (f"<w:sdt><w:sdtContent><w:p>{run('Trang bìa')}</w:p></w:sdtContent></w:sdt>", "Trang bìa"),
        (
            (
                f"<w:p>{run('Điều 1. ')}<w:ins>{run('Phải đeo thẻ')}</w:ins>"
                "<w:del><w:r><w:tab/><w:delText>bản cũ</w:delText></w:r></w:del>"
                f"<w:moveFrom>{run('chỗ cũ')}</w:moveFrom></w:p>"
            ),
            "Điều 1. Phải đeo thẻ",
        ),
        (
            (
                '<w:p xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006">'
                f"{run('Trước')}<w:r><mc:AlternateContent><mc:Choice><w:drawing>{BOX}</w:drawing></mc:Choice>"
                f"<mc:Fallback><w:pict>{BOX}</w:pict></mc:Fallback></mc:AlternateContent></w:r>{run(' sau')}</w:p>"
            ),
            "Trước sau\nTrong hộp",
        ),
        (
            (
                '<w:p><w:pPr><w:tabs><w:tab w:val="left" w:pos="720"/></w:tabs></w:pPr>'
                "<w:r><w:t>a</w:t><w:tab/><w:t>b</w:t><w:br/><w:t>c</w:t></w:r></w:p>"
            ),
            "a\tb\nc",
        ),
        (
            (
                f"<w:p>{run('Tốn ')}<m:oMath>{symbol('O')}<m:d><m:e>{HALF}</m:e></m:d></m:oMath>{run(', k thuộc ')}"
                f"<m:oMath>{RANGE}</m:oMath>{run(', tổng ')}<m:oMathPara><m:oMath>{SUM}</m:oMath></m:oMathPara>"
                f"{run(', hợp ')}<m:oMath>{UNION}</m:oMath></w:p>"
            ),
            "Tốn O(n^2/2), k thuộc [0;√n), tổng ∑i=1^nx, hợp ⋃A",
        ),
    ],
    ids=["ô nhập trong dòng", "khối", "theo dõi thay đổi", "hộp chữ", "tab và xuống dòng", "công thức"],
)
def test_docx_text_inside_wrappers(body: str, expected: str) -> None:
    assert load("a.docx", docx_of(body)).text == expected


@pytest.mark.parametrize("path", sorted(SAMPLES.iterdir()), ids=lambda path: path.suffix)
def test_bundled_samples_are_readable(path) -> None:  # type: ignore[no-untyped-def]
    text, note = load(path.name, path.read_bytes())
    assert note is None
    assert len(text.split()) > 50
    assert text == unicodedata.normalize("NFC", text)
    assert "\ufffd" not in text


@pytest.mark.parametrize(
    ("name", "data", "message"),
    [
        ("a.png", b"x", "Chỉ nhận tệp"),
        ("khong-duoi", b"x", "Chỉ nhận tệp"),
        ("a.doc", b"x", "lưu lại thành .docx"),
        ("a.txt", b"", "Tệp rỗng"),
        ("a.txt", b" \n ... ", "không có chữ nào"),
        ("a.txt", b"PK\x03\x04\x00\x00\x01\x02 abc", "không phải văn bản"),
        ("a.txt", "a\x00b".encode("utf-16"), "không phải văn bản"),
        ("a.txt", b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x81\x8d", "không phải văn bản"),
        ("a.txt", b"\xd2\xff\x81\x8d", "bảng mã"),
        ("a.docx", b"khong phai zip", "bị hỏng"),
        ("a.docx", docx_bytes("Nội dung")[:-200], "bị hỏng"),
        ("a.docx", docx_bytes(), "không có chữ nào"),
        ("a.docx", OLE, "đời cũ"),
        ("a.docx", OLE + "EncryptedPackage".encode("utf-16-le"), "mật khẩu"),
        ("a.pdf", b"khong phai pdf", "bị hỏng"),
        ("a.pdf", blank_pdf(), "ảnh quét"),
        ("a.pdf", blank_pdf("bí mật"), "mật khẩu"),
    ],
)
def test_unusable_files_are_explained(name: str, data: bytes, message: str) -> None:
    with pytest.raises(LoadError, match=message):
        load(name, data)


def test_size_limits(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(loaders, "MAX_BYTES", 10)
    with pytest.raises(LoadError, match="Tệp lớn hơn"):
        load("a.txt", b"x" * 11)
    monkeypatch.undo()
    monkeypatch.setattr(loaders, "MAX_UNZIPPED", 1000)
    with pytest.raises(LoadError, match="sau khi giải nén"):
        load("a.docx", docx_bytes("Nội dung"))
    monkeypatch.undo()
    monkeypatch.setattr(loaders, "MAX_XML", 1000)
    with pytest.raises(LoadError, match="Phần chữ"):
        load("a.docx", docx_bytes("Nội dung"))


@given(st.sampled_from([".txt", ".docx", ".pdf"]), st.binary(min_size=1, max_size=300))
def test_random_bytes_never_escape_as_other_errors(suffix: str, data: bytes) -> None:
    try:
        load("tệp" + suffix, data)
    except LoadError as error:
        assert str(error)


@given(st.data())
def test_damaged_archives_never_escape_as_other_errors(data: st.DataObject) -> None:
    content = bytearray(docx_bytes("Nội dung"))
    for position in data.draw(st.lists(st.integers(0, len(content) - 1), min_size=1, max_size=5)):
        content[position] ^= data.draw(st.integers(1, 255))
    with suppress(LoadError):
        load("a.docx", bytes(content))


def test_a_zip_that_is_not_a_document() -> None:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("a.txt", "xin chào")
    with pytest.raises(LoadError, match="bị hỏng"):
        load("a.docx", buffer.getvalue())
