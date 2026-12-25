"""Tạo tệp DOCX, PDF tối thiểu ngay trong bộ nhớ để thử bộ đọc tệp."""

from __future__ import annotations

import io
from collections.abc import Callable, Mapping

import docx
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls
from pypdf import PdfWriter


def docx_bytes(*paragraphs: str, table: list[list[str]] | None = None, after: str = "") -> bytes:
    document = docx.Document()
    for paragraph in paragraphs:
        document.add_paragraph(paragraph)
    if table:
        grid = document.add_table(rows=len(table), cols=len(table[0]))
        for r, row in enumerate(table):
            for c, text in enumerate(row):
                grid.cell(r, c).text = text
    if after:
        document.add_paragraph(after)
    return saved(document.save)


def docx_of(body: str) -> bytes:
    """Tệp DOCX có thân là đoạn XML cho trước, cho những cấu trúc python-docx không tạo được."""
    document = docx.Document()
    document.element.replace(
        document.element.body, parse_xml(f"<w:body {nsdecls('w', 'm')}>{body}<w:sectPr/></w:body>")
    )
    return saved(document.save)


def text_pdf(codes: bytes, letters: Mapping[str, str] = {}) -> bytes:
    """PDF một trang ghi các mã ký hiệu ``codes``; ``letters`` cho biết ký hiệu nào thật ra là chữ gì."""
    table = " ".join(f"<{ord(c):02x}> <{to.encode('utf-16-be', 'surrogatepass').hex()}>" for c, to in letters.items())
    unicode_map = f"1 begincodespacerange <00> <ff> endcodespacerange {len(letters)} beginbfchar {table} endbfchar"
    objects = [
        b"<</Type/Catalog/Pages 2 0 R>>",
        b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
        b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 600 200]/Contents 4 0 R/Resources<</Font<</F 5 0 R>>>>>>",
        _stream(b"BT /F 12 Tf 20 100 Td (" + codes + b") Tj ET"),
        b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica/Encoding/WinAnsiEncoding/ToUnicode 6 0 R>>",
        _stream(unicode_map.encode()),
    ]
    content, places = b"%PDF-1.4\n", b"0000000000 65535 f \n"
    for number, item in enumerate(objects, 1):
        places += b"%010d 00000 n \n" % len(content)
        content += b"%d 0 obj\n%b\nendobj\n" % (number, item)
    size = len(objects) + 1
    end = b"xref\n0 %d\n%btrailer<</Size %d/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF" % (size, places, size, len(content))
    return content + end


def _stream(content: bytes) -> bytes:
    return b"<</Length %d>>stream\n%b\nendstream" % (len(content), content)


def locked_pdf(data: bytes, password: str, algorithm: str) -> bytes:
    """Bản được bảo vệ của một tệp PDF; ``password`` rỗng thì ai cũng mở được nhưng không được in hay sửa."""
    writer = PdfWriter(clone_from=io.BytesIO(data))
    writer.encrypt(password, "owner", algorithm=algorithm)
    return saved(writer.write)


def blank_pdf(password: str | None = None) -> bytes:
    writer = PdfWriter()
    writer.add_blank_page(200, 200)
    if password is not None:
        writer.encrypt(password)
    return saved(writer.write)


def saved(write: Callable[[io.BytesIO], object]) -> bytes:
    buffer = io.BytesIO()
    write(buffer)
    return buffer.getvalue()
