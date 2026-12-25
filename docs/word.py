"""Việc dùng chung khi ghi tệp Word: khổ giấy, phông chữ, đường kẻ bảng, số trang."""

from __future__ import annotations

from docx import Document
from docx.document import Document as Doc
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.oxml.xmlchemy import BaseOxmlElement
from docx.shared import Cm, Pt, RGBColor
from docx.styles.style import CharacterStyle
from docx.table import Table, _Cell
from docx.text.paragraph import Paragraph

DEEP = "24485B"  # màu mực của ứng dụng, dùng cho tiêu đề
FILL_IN = "C00000"  # chữ đỏ: chỗ nhóm phải điền


def element(tag: str, **attributes: str | int) -> BaseOxmlElement:
    """Một phần tử WordprocessingML, ví dụ ``element("w:shd", val="clear")``."""
    node = OxmlElement(tag)
    for name, value in attributes.items():
        node.set(qn(f"w:{name}"), str(value))
    return node


def put(parent: BaseOxmlElement, child: BaseOxmlElement, *later: str) -> None:
    """Đặt ``child`` vào ``parent``, thay phần tử cùng tên, trước các phần tử ``later``: Word đòi đúng thứ tự này."""
    for old in parent.findall(child.tag):
        parent.remove(old)
    names = [qn(tag) if ":" in tag[:3] else tag for tag in later]
    after = next((node for node in parent if node.tag in names), None)
    parent.append(child) if after is None else after.addprevious(child)


def set_font(style: CharacterStyle, name: str, size: float, color: str | None = None, bold: bool | None = None) -> None:
    properties = style.element.get_or_add_rPr()
    for old in properties.findall(qn("w:rFonts")):
        properties.remove(old)
    properties.insert(0, element("w:rFonts", ascii=name, hAnsi=name, cs=name, eastAsia=name))
    style.font.size, style.font.bold = Pt(size), bold
    if color:
        style.font.color.rgb = RGBColor.from_string(color)


def new_document(font: str, size: float, margins: tuple[float, float, float, float]) -> Doc:
    """Tài liệu A4 trống. ``margins`` = lề trên, phải, dưới, trái, tính bằng cm."""
    doc = Document()
    section = doc.sections[0]
    section.page_width, section.page_height = Cm(21), Cm(29.7)
    section.top_margin, section.right_margin, section.bottom_margin, section.left_margin = map(Cm, margins)
    section.header_distance = section.footer_distance = Cm(1.1)
    set_font(doc.styles["Normal"], font, size)
    for lang in doc.styles.element.iter(qn("w:lang")):
        lang.set(qn("w:val"), "vi-VN")
    modern(doc)
    return doc


def modern(doc: Doc) -> None:
    """Thiếu dòng này thì Word mở tệp ở chế độ tương thích với bản 2007."""
    settings, compat, office = doc.settings.element, element("w:compat"), "http://schemas.microsoft.com/office/word"
    compat.append(element("w:compatSetting", name="compatibilityMode", uri=office, val=15))
    put(settings, compat, "w:rsids", "m:mathPr", "w:themeFontLang", "w:clrSchemeMapping", "w:decimalSymbol")
    put(settings, element("w:zoom", percent=100), *(node.tag for node in settings))


def field(paragraph: Paragraph, code: str, shown: str = "1") -> None:
    """Trường tự tính của Word, ví dụ số trang hoặc mục lục."""
    for kind in ("begin", "code", "separate", "text", "end"):
        run = paragraph.add_run()
        if kind == "code":
            text = OxmlElement("w:instrText")
            text.set(qn("xml:space"), "preserve")
            text.text = code
            run._r.append(text)
        elif kind == "text":
            run.text = shown
        else:
            run._r.append(element("w:fldChar", fldCharType=kind))


def number_pages(doc: Doc, color: str) -> None:
    """Số trang ở giữa chân trang của phần cuối tài liệu."""
    footer = doc.sections[-1].footer
    footer.is_linked_to_previous = False
    paragraph = footer.paragraphs[0]
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    field(paragraph, "PAGE")
    for run in paragraph.runs:
        run.font.size, run.font.color.rgb = Pt(10), RGBColor.from_string(color)


def shade(cell: _Cell, color: str) -> None:
    put(cell._tc.get_or_add_tcPr(), element("w:shd", val="clear", color="auto", fill=color), "w:tcMar", "w:vAlign")


def _borders(tag: str, lines: dict[str, tuple[int, str]], sides: tuple[str, ...]) -> BaseOxmlElement:
    borders = element(tag)
    for side in sides:
        if side in lines:
            size, color = lines[side]
            borders.append(element(f"w:{side}", val="single" if size else "nil", sz=size, space=0, color=color))
    return borders


def rules(table: Table, lines: dict[str, tuple[int, str]]) -> None:
    """Đường kẻ của cả bảng: {cạnh: (độ dày tính bằng 1/8 pt, màu)}; cạnh không nêu thì không kẻ."""
    sides = ("top", "left", "bottom", "right", "insideH", "insideV")
    made = _borders("w:tblBorders", {side: lines.get(side, (0, "auto")) for side in sides}, sides)
    put(table._tbl.tblPr, made, "w:shd", "w:tblLayout", "w:tblCellMar", "w:tblLook")


def edge(cell: _Cell, **lines: tuple[int, str]) -> None:
    """Đường kẻ riêng của một ô, ví dụ ``edge(cell, bottom=(4, "000000"))``."""
    later = ("w:shd", "w:noWrap", "w:tcMar", "w:textDirection", "w:tcFitText", "w:vAlign", "w:hideMark")
    put(cell._tc.get_or_add_tcPr(), _borders("w:tcBorders", lines, ("top", "left", "bottom", "right")), *later)


def columns(table: Table, widths: list[float]) -> None:
    """Đặt cứng độ rộng cột, tính bằng cm. Ghi ở cả bảng, lưới lẫn từng ô vì mỗi trình đọc tin một nơi."""
    table.autofit = False
    total = element("w:tblW", w=round(sum(widths) * 567), type="dxa")
    put(table._tbl.tblPr, total, "w:jc", "w:tblCellSpacing", "w:tblInd", "w:tblBorders", "w:shd", "w:tblLayout")
    for column, width in zip(table.columns, widths, strict=True):
        column.width = Cm(width)
    for row in table.rows:
        place = 0
        for cell in row._tr.tc_lst:
            span = cell.grid_span
            cell.width = Cm(sum(widths[place : place + span]))
            place += span


def keep_rows_whole(table: Table) -> None:
    for row in table.rows:
        row._tr.get_or_add_trPr().append(element("w:cantSplit"))


def repeat_header(table: Table) -> None:
    properties = table.rows[0]._tr.get_or_add_trPr()
    if properties.find(qn("w:tblHeader")) is None:
        properties.append(element("w:tblHeader"))
