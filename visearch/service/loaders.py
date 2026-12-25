"""Đọc văn bản từ tệp TXT, DOCX, PDF do người dùng tải lên (F1).

Tệp hỏng, sai định dạng hoặc không có chữ đều cho ``LoadError`` kèm lời giải thích cho người dùng;
không ngoại lệ nào của thư viện đọc tệp lọt ra ngoài (R6).
"""

from __future__ import annotations

import codecs
import io
import logging
import re
import zipfile
from collections.abc import Callable, Iterator
from pathlib import PurePath
from typing import Any, NamedTuple

import docx
from docx.oxml.ns import qn
from pypdf import PdfReader

from ..core.textproc import TOKEN_RE, is_syllable, normalize_text, tokenize
from . import tcvn3

MAX_BYTES = 50 * 1024 * 1024
MAX_UNZIPPED = 300 * 1024 * 1024  # chặn tệp DOCX nhỏ nhưng bung ra rất lớn
MAX_XML = 50 * 1024 * 1024  # riêng phần chữ: dựng cây XML tốn máy hơn giải nén nhiều; 1 000 trang chừng 12 MB

OLD_DOC = "Tệp .doc đời cũ không đọc được. Hãy mở bằng Word và lưu lại thành .docx."
_CONVERTED = "Tệp có chữ gõ bằng phông .VnTime đời cũ (bảng mã TCVN3). Phần chữ này đã được chuyển sang Unicode."
_INVISIBLE = re.compile("[\u00ad\u200b-\u200d\u2060\ufeff]")
_CONTROL = re.compile("[\x00-\x08\x0e-\x1f]")

logging.getLogger("pypdf").setLevel(logging.ERROR)


class LoadError(ValueError):
    """Không lấy được văn bản từ tệp; thông điệp dành cho người dùng."""


class Loaded(NamedTuple):
    text: str
    note: str | None = None  # điều người dùng nên biết về cách tệp được đọc


def load(name: str, data: bytes) -> Loaded:
    """Văn bản đã chuẩn hóa Unicode của tệp ``name``."""
    suffix = PurePath(name).suffix.lower()
    if suffix == ".doc":
        raise LoadError(OLD_DOC)
    if suffix not in READERS:
        raise LoadError("Chỉ nhận tệp TXT, DOCX và PDF.")
    if not data:
        raise LoadError("Tệp rỗng.")
    if len(data) > MAX_BYTES:
        raise LoadError(f"Tệp lớn hơn {MAX_BYTES >> 20} MB.")
    kind, reader, no_text = READERS[suffix]
    try:
        text, note = reader(data)
        text = _tidy(text)
    except LoadError:
        raise
    except Exception as error:  # thư viện đọc tệp ném rất nhiều loại ngoại lệ khi tệp hỏng
        raise LoadError(f"Không đọc được: tệp {kind} bị hỏng hoặc sai định dạng.") from error
    if not TOKEN_RE.search(text):
        raise LoadError(no_text)
    return Loaded(text, note)


def _tidy(text: str) -> str:
    # PDF có thể cho ra nửa cặp ký tự thay thế, thứ không ghi được thành UTF-8, và ký tự NUL.
    text = _CONTROL.sub(" ", text).encode("utf-16", "surrogatepass").decode("utf-16", "replace")
    text = _INVISIBLE.sub("", normalize_text(text)).replace("\r\n", "\n").replace("\r", "\n")
    text = "\n".join(line.rstrip() for line in text.split("\n"))
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def _from_old_font(text: str) -> Loaded:
    converted = tcvn3.to_unicode(text)
    return Loaded(converted, _CONVERTED if converted != text else None)


def _read_txt(data: bytes) -> Loaded:
    encoding = _encoding(data)
    if _CONTROL.search(data.decode(encoding, "replace")):
        raise LoadError("Tệp có đuôi .txt nhưng nội dung không phải văn bản.")
    try:
        text = data.decode(encoding)
    except UnicodeDecodeError:
        raise LoadError("Không nhận ra bảng mã. Hãy lưu tệp với mã hóa UTF-8.") from None
    return _from_8_bit(text, data) if encoding == "cp1252" else _from_old_font(text)


def _from_8_bit(western: str, data: bytes) -> Loaded:
    """Tệp 8 bit không ghi bảng mã: đoán giữa TCVN3, tiếng Việt của Windows đời cũ (cp1258) và Tây Âu (cp1252)."""
    vietnamese = data.decode("cp1258", "replace")
    if tcvn3.to_unicode(western) != western:
        old = tcvn3.decode(western)
        if tcvn3.count_syllables(old) > tcvn3.count_syllables(vietnamese):
            return Loaded(old, _CONVERTED)
    # Hai bảng mã còn lại chỉ khác nhau ở ă, đ, ơ, ư và dấu thanh viết rời, nên chỉ xét các từ có những chữ đó:
    # "đường" là âm tiết thật, còn "năo" là chữ "não" của tiếng Bồ Đào Nha bị đọc nhầm.
    words = set(tokenize(vietnamese)) - set(tokenize(western))
    return Loaded(vietnamese if 2 * sum(map(is_syllable, words)) > len(words) else western)


def _encoding(data: bytes) -> str:
    if data.startswith((codecs.BOM_UTF32_LE, codecs.BOM_UTF32_BE)):  # phải xét trước vì mở đầu giống UTF-16
        return "utf-32"
    if data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return "utf-16"
    try:
        data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return "cp1252"  # đọc được mọi tệp 8 bit mà cp1258 đọc được; chọn lại bảng mã ở _from_8_bit
    return "utf-8-sig"


def _read_docx(data: bytes) -> Loaded:
    if data.startswith(b"\xd0\xcf\x11\xe0"):  # tệp ghép OLE: .doc, hoặc .docx đã mã hóa
        if "EncryptedPackage".encode("utf-16-le") in data:
            raise LoadError("Tệp DOCX có mật khẩu. Hãy bỏ mật khẩu rồi tải lại.")
        raise LoadError(OLD_DOC)
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        items = archive.infolist()
    if sum(item.file_size for item in items) > MAX_UNZIPPED:
        raise LoadError(f"Nội dung tệp DOCX sau khi giải nén lớn hơn {MAX_UNZIPPED >> 20} MB.")
    if sum(item.file_size for item in items if item.filename.endswith((".xml", ".rels"))) > MAX_XML:
        raise LoadError(f"Phần chữ của tệp DOCX lớn hơn {MAX_XML >> 20} MB. Hãy tách thành nhiều tệp nhỏ hơn.")
    return _from_old_font("\n".join(_docx_lines(docx.Document(io.BytesIO(data)).element.body)))


_TABLE, _TEXT, _TEXT_BOX = qn("w:tbl"), qn("w:t"), qn("w:txbxContent")
_BREAKS = {
    qn("w:tab"): "\t",
    qn("w:ptab"): "\t",
    qn("w:br"): "\n",
    qn("w:cr"): "\n",
    qn("w:noBreakHyphen"): "-",
}
_FORMULA, _SYMBOL = qn("m:oMath"), qn("m:t")
_BEFORE = {qn("m:den"): "/", qn("m:sup"): "^", qn("m:rad"): "√"}
_BLOCKS, _ROWS, _CELLS = {qn("w:p"), _TABLE}, {qn("w:tr")}, {qn("w:tc")}
_INLINES = {_TEXT, _TEXT_BOX, _FORMULA, *_BREAKS}
# Định dạng đoạn (có w:tab của điểm dừng tab), chữ đã xóa hoặc dời đi, bản dự phòng của hộp chữ.
_SKIPPED = {
    qn("w:pPr"),
    qn("w:del"),
    qn("w:moveFrom"),
    "{http://schemas.openxmlformats.org/markup-compatibility/2006}Fallback",
}


def _docx_lines(container: Any) -> Iterator[str]:
    """Đoạn văn, hộp chữ và bảng theo đúng thứ tự trong tài liệu; ô gộp chỉ đọc một lần.

    Duyệt thẳng cây XML vì python-docx bỏ qua ô điều khiển nội dung, chữ chèn khi theo dõi thay đổi và hộp chữ.
    """
    for item in _nearest(container, _BLOCKS):
        if item.tag == _TABLE:
            for row in _nearest(item, _ROWS):
                cells = (cell for cell in _nearest(row, _CELLS) if cell.vMerge != "continue")
                yield "\t".join(" ".join(_docx_lines(cell)) for cell in cells)
        else:
            text, boxes = [], []
            for part in _nearest(item, _INLINES):
                if part.tag == _TEXT_BOX:
                    boxes.append(part)
                elif part.tag == _FORMULA:
                    text.append(_formula(part))
                else:
                    text.append(_BREAKS.get(part.tag) or part.text or "")
            yield "".join(text)
            for box in boxes:
                yield from _docx_lines(box)


def _formula(element: Any) -> str:
    """Công thức viết trên một dòng, ví dụ ``n^2/2``. Word ghi ngoặc và dấu tổng trong thuộc tính, không trong chữ."""
    if element.tag == _SYMBOL:
        return _INVISIBLE.sub("", element.text or "")  # chỗ trống trong công thức có khi là một ký tự vô hình
    text = ""
    for child in element:
        if child.tag not in _SKIPPED and (inside := _formula(child)):
            text += _BEFORE.get(child.tag, "") + inside
    if element.tag == qn("m:d"):
        return _mark(element, "m:begChr", "(") + text + _mark(element, "m:endChr", ")")
    return _mark(element, "m:chr", "∫") + text if element.tag == qn("m:nary") else text


def _mark(element: Any, name: str, default: str) -> str:
    mark = element.find(f"{element.tag}Pr/{qn(name)}")
    return default if mark is None else mark.get(qn("m:val"), "")


def _nearest(element: Any, tags: set[str]) -> Iterator[Any]:
    """Phần tử con cháu gần nhất có tên trong ``tags``, tìm xuyên qua mọi lớp bọc."""
    for child in element:
        if child.tag in tags:
            yield child
        elif child.tag not in _SKIPPED:
            yield from _nearest(child, tags)


def _read_pdf(data: bytes) -> Loaded:
    reader = PdfReader(io.BytesIO(data))
    if reader.is_encrypted and not reader.decrypt(""):
        raise LoadError("Tệp PDF có mật khẩu. Hãy bỏ mật khẩu rồi tải lại.")
    return _from_old_font("\n\n".join(page.extract_text() for page in reader.pages))


READERS: dict[str, tuple[str, Callable[[bytes], Loaded], str]] = {
    ".txt": ("TXT", _read_txt, "Tệp không có chữ nào."),
    ".docx": ("DOCX", _read_docx, "Tệp DOCX không có chữ nào."),
    ".pdf": (
        "PDF",
        _read_pdf,
        "Tệp PDF không có lớp chữ, có thể là ảnh quét. Hãy nhận dạng chữ (OCR) trước khi tải lên.",
    ),
}
