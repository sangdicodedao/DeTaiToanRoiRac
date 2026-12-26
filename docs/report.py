"""Ghi báo cáo Word: python docs/report.py [tệp ra]

Nguồn là các tệp trong docs/bao-cao, viết bằng cú pháp Typst. pandoc đọc nguồn và đổi công thức sang dạng Word sửa
được. Phần còn lại làm ở đây: đánh số chương, bảng, hình, thuật toán và tài liệu tham khảo, nối tham chiếu chéo bằng
trường của Word, định dạng bảng và mã giả, dựng bìa và mục lục.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
import tomllib
from collections import Counter
from collections.abc import Callable, Iterator, Sequence
from copy import deepcopy
from dataclasses import dataclass
from dataclasses import field as attribute
from itertools import cycle
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

import pypandoc
from docx import Document
from docx.document import Document as Doc
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Pt, RGBColor
from docx.table import Table
from docx.text.paragraph import Paragraph
from PIL import ImageFont
from word import (
    DEEP,
    FILL_IN,
    columns,
    edge,
    element,
    keep_rows_whole,
    modern,
    new_document,
    number_pages,
    put,
    repeat_header,
    rules,
    set_font,
)

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "docs" / "bao-cao"
LOGO = ROOT / "docs" / "logo.png"
TEAM = tomllib.loads((ROOT / "docs" / "nhom.toml").read_text(encoding="utf-8"))
TITLE = "Máy tìm kiếm văn bản tiếng Việt với chỉ mục ngược"

FONT, CODE = "Times New Roman", "Consolas"
SIZE, CELL_SIZE, CELL_CODE = 11.5, 10.5, 9
MARGINS = (2, 2, 2, 3)  # trên, phải, dưới, trái, cm
WIDTH = 21 - MARGINS[1] - MARGINS[3]
QUIET = "595959"
RULERS = {  # phông để đo bề ngang chữ: bản của Windows, rồi bản cùng độ rộng trên Linux
    "text": ("times.ttf", "LiberationSerif-Regular.ttf"),
    "bold": ("timesbd.ttf", "LiberationSerif-Bold.ttf"),
    "code": ("consola.ttf", "LiberationMono-Regular.ttf"),
    "math": ("cambria.ttc", "LiberationSerif-Regular.ttf"),
}
FUNCTIONS = {"log", "ln", "min", "max", "mod", "tf", "df", "idf", "cf", "ed", "tok", "top"}

SUMMARY, REFERENCES, ALGORITHM = "Tóm tắt", "Tài liệu tham khảo", "Thuật\u00a0toán"
STATEMENTS = re.compile(r"(Định nghĩa|Định lý|Mệnh đề|Bổ đề|Ví dụ) \d")
NUMBERED = re.compile(r"(?<=ĩa|lý|đề|dụ|ục) (?=T?\d)")  # dấu cách giữa "Định lý", "mục"… và số hiệu

SYMBOL = re.compile(r"(?:\\(?:left|right)(?![a-zA-Z]) ?)?(\\[a-zA-Z]+|\\.|.)", re.S)  # một ký hiệu của công thức TeX
FENCES = {"(": "(", "[": r"\lbrack", "{": r"\{", "⟦": r"\llbracket", "⌊": r"\lfloor", "⌈": r"\lceil", "|": "|"}
FENCES |= {")": ")", "]": r"\rbrack", "}": r"\}", "⟧": r"\rrbracket", "⌋": r"\rfloor", "⌉": r"\rceil"}
TALL = {r"\frac", r"\binom", r"\sum"}
Node = dict[str, Any]


# ---- cây văn bản của pandoc -------------------------------------------------------------------------


def text(words: str) -> Node:
    return {"t": "Str", "c": words}


def raw(xml: str) -> Node:
    return {"t": "RawInline", "c": ["openxml", xml]}


def paragraph(inlines: list[Node]) -> Node:
    return {"t": "Para", "c": inlines}


def styled(style: str, *blocks: Node) -> Node:
    return {"t": "Div", "c": [["", [], [["custom-style", style]]], list(blocks)]}


def plain(value: Any) -> str:
    """Chữ của một khúc cây, bỏ mọi định dạng."""
    if isinstance(value, list):
        return "".join(plain(item) for item in value)
    if not isinstance(value, dict):
        return ""
    if value["t"] in ("Str", "Code", "Math"):
        return value["c"] if value["t"] == "Str" else value["c"][1]
    return " " if value["t"] in ("Space", "SoftBreak", "LineBreak") else plain(value.get("c"))


def nodes(value: Any, kind: str) -> Iterator[Node]:
    """Mọi nút loại ``kind``, theo thứ tự đọc."""
    if isinstance(value, dict):
        if value.get("t") == kind:
            yield value
        value = list(value.values())
    if isinstance(value, list):
        for item in value:
            yield from nodes(item, kind)


def rewrite(value: Any, change: Callable[[Node], list[Node] | None]) -> Any:
    """Bản sao của cây, trong đó mỗi nút được thay bằng danh sách ``change`` trả về; None là giữ nút và đi vào trong."""
    if isinstance(value, dict):
        return {key: rewrite(part, change) for key, part in value.items()}
    if not isinstance(value, list):
        return value
    made: list[Any] = []
    for item in value:
        new = change(item) if isinstance(item, dict) and "t" in item else None
        made += [rewrite(item, change)] if new is None else new
    return made


def run_pandoc(arguments: list[str], given: str) -> str:
    command = [pypandoc.get_pandoc_path(), *arguments]
    done = subprocess.run(command, input=given, cwd=SOURCE, capture_output=True, text=True, encoding="utf-8")
    if done.returncode or done.stderr:
        sys.exit(f"pandoc không đọc được báo cáo:\n{done.stderr}")
    return done.stdout


def read_source() -> list[Node]:
    chapters = sorted(SOURCE.glob("[0-9]*.typ"), key=lambda path: int(path.name.split("-")[0]))
    labelled = (ROOT / "experiments" / "results" / "quality.json").exists()
    parts = [path.read_text(encoding="utf-8") for path in (SOURCE / "mau.typ", *chapters)]
    given = f"#let co-nhan = {str(labelled).lower()}\n" + "\n\n".join(parts)
    return json.loads(run_pandoc(["-f", "typst", "-t", "json"], given))["blocks"]


# ---- đánh số và tham chiếu chéo ---------------------------------------------------------------------


@dataclass
class TableShape:
    """Những điều về một bảng mà pandoc không ghi ra Word."""

    columns: str  # như trong nguồn, ví dụ "(auto, 1.4fr, 1.0fr)"
    ruled: list[int]  # các hàng có đường kẻ ở trên


@dataclass
class Report:
    """Báo cáo đang được dựng: các khối đã sửa và những gì phải làm tiếp sau khi pandoc ghi ra Word."""

    blocks: list[Node] = attribute(default_factory=list)
    links: dict[str, tuple[str, str]] = attribute(default_factory=dict)  # nhãn -> (lời đứng trước, chữ của trường)
    tables: list[TableShape] = attribute(default_factory=list)
    screenshots: list[bool] = attribute(default_factory=list)  # hình thứ i có phải ảnh chụp màn hình không
    marks: int = 1000  # số hiệu bookmark; bắt đầu cao để không trùng với pandoc

    def bookmark(self, label: str, *inside: Node) -> list[Node]:
        self.marks += 1
        start = f'<w:bookmarkStart w:id="{self.marks}" w:name="{label.replace("-", "_")}"/>'
        return [raw(start), *inside, raw(f'<w:bookmarkEnd w:id="{self.marks}"/>')]

    def link(self, label: str) -> list[Node]:
        """Trường REF của Word: đổi số chương hay số bảng rồi nhấn F9 thì các chỗ nhắc tới cũng đổi theo."""
        before, shown = self.links[label]
        how = r"\h \* MERGEFORMAT" if shown.startswith(("Bảng", "Hình", ALGORITHM)) else r"\n \h"
        code = f" REF {label.replace('-', '_')} {how} "
        return [text(before), raw(f'<w:fldSimple w:instr="{code}"><w:r><w:t>{shown}</w:t></w:r></w:fldSimple>')]

    def caption(self, label: str, inlines: list[Node]) -> Node:
        kind, number = self.links[label][1].rsplit("\u00a0", 1)
        bold, series = "<w:rPr><w:b/></w:rPr>", kind.replace("\u00a0", "_")
        name = (
            f'<w:r>{bold}<w:t>{kind}\u00a0</w:t></w:r><w:fldSimple w:instr=" SEQ {series} \\* ARABIC ">'
            f"<w:r>{bold}<w:t>{number}</w:t></w:r></w:fldSimple>"
        )
        return styled("Caption", paragraph([*self.bookmark(label, raw(name)), text("."), {"t": "Space"}, *inlines]))


def pair_labels(blocks: list[Node]) -> list[tuple[Node, str]]:
    """Từng khối kèm nhãn. Typst ghi nhãn ngay sau khối; pandoc để lại một Span rỗng ở đầu đoạn kế tiếp."""
    pairs: list[tuple[Node, str]] = []
    for block in blocks:
        first = block["c"][0] if block["t"] == "Para" else {}
        if first.get("t") == "Span" and first["c"][0][0]:
            pairs[-1] = (pairs[-1][0], first["c"][0][0])
            rest = block["c"][1:]
            while rest and rest[0]["t"] in ("Space", "SoftBreak"):
                rest = rest[1:]
            if not rest:
                continue
            block = paragraph(rest)
        pairs.append((block, ""))
    return pairs


def float_kind(block: Node) -> str:
    if block["t"] == "Table" and block["c"][1][1]:
        mark = next(nodes(block, "Code"), None)  # hàm thuat-toan trong mau.typ ghi dấu này ở ô đầu
        return ALGORITHM if mark and mark["c"][1] == "thuật toán" else "Bảng"
    return "Hình" if block["t"] == "Figure" else ""


def number(report: Report, pairs: list[tuple[Node, str]]) -> list[tuple[Node, str]]:
    """Cho mỗi chương, mục, bảng, hình, thuật toán một số, đúng như Word sẽ tính. Dấu cách trước số không cho ngắt."""
    counts, floats, appendix, made = [0, 0, 0], Counter[str](), False, []
    for block, label in pairs:
        if block["t"] == "Header":
            level, _, inlines = block["c"]
            if (name := plain(inlines)) in (SUMMARY, REFERENCES):
                counts, appendix = [0, 0, 0], name == REFERENCES
            else:
                counts[level - 1] += 1
                counts[level:] = [0] * (3 - level)
            if label:
                place = f"Chương\u00a0{counts[0]}" if level == 1 else ".".join(str(n) for n in counts[:level])
                place = f"Phụ\u00a0lục\u00a0{chr(64 + counts[0])}" if appendix else place
                report.links[label] = ("" if level == 1 else "mục\u00a0", place)
                inlines[:] = report.bookmark(label, *inlines)
        elif kind := float_kind(block):
            floats[kind] += 1
            label = label or f"{kind.replace(chr(0xA0), '_')}_{floats[kind]}"
            report.links[label] = ("", f"{kind}\u00a0{floats[kind]}")
        made.append((block, label))
    return made


def tidy_formula(tex: str) -> str:
    """Tên hàm và tên biến thành chữ đứng; bỏ dấu cách mà pandoc thêm quanh chữ và quanh số thập phân."""
    tex = re.sub(r"\\text\{ ?(tf|df|idf|cf|ed|tok|top|P|NP) ?\}", r"\\operatorname{\1}", tex)
    tex = re.sub(r"\\ ([^\W\d_]+\d+:?)\\ ", r"\\text{\1}", tex)  # chữ có số, như BM25, pandoc để thành biến
    tex = re.sub(r"\\text\{ ?(TF-IDF:|âm|dương|âm tiết|low|high|start) ?\}", r"\\text{\1}", tex)
    for sign, spelled in (("“", "``"), ("”", '"'), ("ℕ", r"\mathbb{N}"), ("ℝ", r"\mathbb{R}")):
        tex = tex.replace(spelled, rf"\text{{{sign}}}")
    for sign, spelled in (("<", "<"), ("≥", r"\geq")):  # chỉ số như trong A_(<i): dấu so sánh thiếu vế trái
        tex = tex.replace(rf"_{{{spelled} ", rf"_{{\text{{{sign}}}")
    return fences(re.sub(r"(?:\\ )?(?<!\d)(\d+,\d+)(?:\\ )?", r"\\text{\1}", tex))


def fences(tex: str) -> str:
    """Dấu ngoặc cao theo nội dung chỉ khi nội dung là phân số hay tổng. Còn lại là chữ thường.

    LibreOffice coi dấu | viết rời là phép "hoặc", không có ngoặc ⌊ ⌋ ⌈ ⌉, và vẽ ngoặc co giãn rất nhạt. Viết chúng
    thành chữ thì LibreOffice và Word hiện như nhau.
    """
    signs = {spelled: sign for sign, spelled in FENCES.items()} | {"⟦": "⟦", "⟧": "⟧"}
    made, waiting = SYMBOL.findall(tex.replace("~|~", r"\mid ")), list[int]()
    for k, part in enumerate(made):
        sign = signs.get(part, "")
        if sign in tuple(")]}⟧⌋⌉") or (sign == "|" and any(made[one] == "|" for one in waiting)):
            start = waiting.pop() if waiting else k
            opening = signs[made[start]]
            if opening + sign not in ("()", "[]", "{}", "⟦⟧", "⌊⌋", "⌈⌉", "||"):
                sys.exit(f"Dấu đóng mở ngoặc không khớp trong công thức: {tex}")
            if TALL.intersection(made[start:k]):
                made[start], made[k] = rf"\left{FENCES[opening]} ", rf"\right{FENCES[sign]} "
            elif opening not in "([{":
                made[start], made[k] = rf"\text{{{opening}}}", rf"\text{{{sign}}}"
        elif sign:
            waiting.append(k)
    return "".join(made).replace(r"\mid ", r"\text{|}")  # chữ đứng, vì LibreOffice in nghiêng dấu này


def references(report: Report, items: list[list[Node]], pairs: list[tuple[Node, str]]) -> list[Node]:
    """Danh mục tài liệu theo thứ tự được nhắc tới lần đầu."""
    known = {}
    for (entry,) in items:
        *words, mark = entry["c"]
        known[mark["c"][0][0]] = words[:-1]
    cited = list(dict.fromkeys(cite["c"][0][0]["citationId"] for block, _ in pairs for cite in nodes(block, "Cite")))
    if missing := known.keys() - set(cited):
        sys.exit(f"Tài liệu tham khảo chưa được nhắc tới trong bài: {', '.join(sorted(missing))}")
    for k, key in enumerate(cited, 1):
        report.links[key] = ("", f"[{k}]")
    return [styled("Tham khảo", paragraph([*report.bookmark(key), *known[key]])) for key in cited]


def table_parts(report: Report, block: Node) -> Node:
    """Lấy độ rộng cột và các đường kẻ ghi kèm trong ô ra khỏi bảng."""
    _, _, sizes, head, bodies, _ = block["c"]
    rows = [*head[1], *(row for body in bodies for row in body[3])]
    shape = TableShape("", [])
    for k, row in enumerate(rows):
        for cell in row[1]:
            for part in cell[4]:
                part["t"] = "Plain"
        first = row[1][0][4][0]["c"] if row[1][0][4] else []
        if first and first[0]["t"] == "Code" and (k == 0 or first[0]["c"][1] == "vạch"):
            mark = first.pop(0)["c"][1]
            if k == 0:
                shape.columns = mark
            else:
                shape.ruled.append(k)
    block["c"][1] = [None, []]
    block["c"][2] = [[size[0], {"t": "ColWidthDefault"}] for size in sizes]
    report.tables.append(shape)
    return block


def compose(blocks: list[Node]) -> Report:
    """Từ cây của pandoc tới cây sẵn sàng để ghi ra Word."""
    report = Report()
    pairs = number(report, pair_labels(blocks))
    titles = [plain(block["c"][2]) if block["t"] == "Header" else "" for block, _ in pairs]
    start = titles.index(REFERENCES)
    entries = references(report, pairs[start + 1][0]["c"], pairs)
    for k, (block, label) in enumerate(pairs):
        if k == start + 1:
            report.blocks += entries
        elif kind := float_kind(block):
            report.blocks += compose_float(report, block, label, kind)
        elif block["t"] == "Table":
            report.blocks.append(table_parts(report, block))
        elif block["t"] == "Para":
            compose_paragraph(report, block)
        else:
            report.blocks.append(block)

    def change(node: Node) -> list[Node] | None:
        if node["t"] == "Link" and "ref" in node["c"][0][1]:
            return report.link(node["c"][2][0][1:])
        if node["t"] == "Cite":
            return report.link(node["c"][0][0]["citationId"])
        if node["t"] == "Math":
            return [{"t": "Math", "c": [node["c"][0], tidy_formula(node["c"][1])]}]
        if node["t"] == "Code" and len(node["c"][1]) > 16:  # cho phép xuống dòng sau dấu gạch chéo của đường dẫn dài
            return [{"t": "Code", "c": [node["c"][0], node["c"][1].replace("/", "/\u200b")]}]
        if node["t"] == "Underline":
            return [{"t": "Span", "c": [["", [], [["custom-style", "Cần điền"]]], node["c"]]}]
        return None

    report.blocks = rewrite(report.blocks, change)
    return report


def compose_float(report: Report, block: Node, label: str, kind: str) -> list[Node]:
    words = block["c"][1][1][0]["c"]
    caption = report.caption(label, words)
    if kind == "Bảng":
        return [caption, table_parts(report, block)]
    if kind == ALGORITHM:
        return [caption, algorithm(report, block)]
    for image in nodes(block, "Image"):
        image["c"][1] = [text(plain(words))]  # lời thay hình cho trình đọc màn hình
        report.screenshots.append(re.search(r"/(tim-|gan-nhan|quan-tri)", image["c"][2][0]) is not None)
    return [styled("Hình", *block["c"][2]), caption]


def algorithm(report: Report, block: Node) -> Node:
    """Mã giả: danh sách lồng nhau trong nguồn thành các dòng đánh số liên tục, dòng con thụt vào một mức."""
    _, _, _, head, bodies, _ = block["c"]
    given, steps = head[1][0][1][0], bodies[0][3][0][1][0]
    lines: list[Node] = []

    def walk(items: list[list[Node]], level: int) -> None:
        for step, *inner in items:
            number = [text(str(len(lines) + 1)), raw("<w:r><w:tab/></w:r>")]
            lines.append(styled(f"Mã giả {level}", paragraph([*number, *step["c"]])))
            for deeper in inner:
                walk(deeper["c"][1], level + 1)

    walk(steps[4][0]["c"][1], 1)
    given[4], steps[4] = [styled("Mã giả", paragraph(given[4][0]["c"][1:]))], lines
    block["c"][1] = [None, []]
    report.tables.append(TableShape(ALGORITHM, []))
    return block


def compose_paragraph(report: Report, block: Node) -> None:
    inlines = block["c"]
    if inlines[-1].get("c", [None, None])[1:] == ["\\square"]:  # hết chứng minh: ô vuông sát lề phải
        end = [raw("<w:r><w:tab/></w:r>"), text("□")]
        inlines = inlines[:-1]
        while inlines and inlines[-1]["t"] in ("Space", "SoftBreak"):
            inlines = inlines[:-1]
        before = report.blocks[-1]
        if not inlines and before["t"] == "Para" and before["c"][-1].get("c", [{}])[0] != {"t": "DisplayMath"}:
            inlines = report.blocks.pop()["c"]
        report.blocks.append(styled("Hết chứng minh", paragraph([*inlines, *end])))
    elif inlines[0]["t"] == "Strong" and STATEMENTS.match(plain(inlines[0])):
        report.blocks.append(styled("Định lý", block))
    else:
        report.blocks.append(block)


# ---- định dạng Word ---------------------------------------------------------------------------------


def template() -> Doc:
    """Tài liệu mẫu cho pandoc: khổ giấy và mọi kiểu đoạn văn."""
    doc = new_document(FONT, SIZE, MARGINS)
    styles = doc.styles

    def style(name: str, size: float, before: float, after: float, base: str = "Normal", **more: Any) -> Any:
        made = styles[name] if name in styles else styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
        if name != base:
            made.base_style = styles[base]
        set_font(made, more.get("font", FONT), size, more.get("color"), more.get("bold"))
        shape = made.paragraph_format
        shape.space_before, shape.space_after = Pt(before), Pt(after)
        shape.line_spacing, shape.alignment = more.get("spacing", 1.12), more.get("align", WD_ALIGN_PARAGRAPH.LEFT)
        shape.keep_with_next = more.get("next", False)
        return made

    both, center = WD_ALIGN_PARAGRAPH.JUSTIFY, WD_ALIGN_PARAGRAPH.CENTER
    style("Normal", SIZE, 0, 3, align=both)  # pandoc dùng kiểu này cho các mục của danh sách
    style("Body Text", SIZE, 0, 6, align=both)
    style("First Paragraph", SIZE, 0, 6, "Body Text", align=both)
    cell = style("Compact", CELL_SIZE, 1.5, 1.5).paragraph_format
    cell.line_spacing_rule = WD_LINE_SPACING.AT_LEAST  # ô chỉ có tên mã vẫn cao bằng ô có chữ thường bên cạnh
    cell.line_spacing = Pt(1.15 * CELL_SIZE)
    style("Heading 1", 17, 20, 8, color=DEEP, bold=True, next=True, spacing=1.0)
    style("Heading 2", 13.5, 13, 6, color=DEEP, bold=True, next=True, spacing=1.0)
    style("Heading 3", 12, 10, 4, color=DEEP, bold=True, next=True, spacing=1.0)
    style("TOC Heading", 17, 26, 8, color=DEEP, bold=True, next=True, spacing=1.0)
    style("Caption", 10.5, 4, 10, color="404040", align=center, spacing=1.0)
    style("Hình", SIZE, 8, 2, align=center, next=True, spacing=1.0)
    style("Định lý", SIZE, 6, 5, "Body Text", align=both)
    end = style("Hết chứng minh", SIZE, 0, 9, "Body Text", align=both)
    end.paragraph_format.tab_stops.add_tab_stop(Cm(WIDTH), WD_TAB_ALIGNMENT.RIGHT)
    listed = style("Tham khảo", 11, 0, 4, spacing=1.05)
    listed.paragraph_format.left_indent, listed.paragraph_format.first_line_indent = Cm(1), Cm(-1)
    style("Mã giả", CELL_SIZE, 2, 2, spacing=1.0)
    for level in (1, 2, 3, 4):
        indent = style(f"Mã giả {level}", CELL_SIZE, 1, 1, spacing=1.0).paragraph_format
        indent.left_indent, indent.first_line_indent = Cm(0.2 + 0.6 * level), Cm(-0.2 - 0.6 * level)
    code = style("Source Code", 8.5, 8, 4, font=CODE, spacing=1.0, next=True)
    line = 'w:val="single" w:sz="4" w:space="4" w:color="A6A6A6"'
    border = parse_xml(f"<w:pBdr {nsdecls('w')}><w:top {line}/><w:bottom {line}/></w:pBdr>")
    put(code.element.get_or_add_pPr(), border, "w:shd", "w:tabs", "w:spacing", "w:ind", "w:jc")
    for level, indent, bold in ((1, 0, True), (2, 0.6, False)):
        styles.add_style(f"toc {level}", WD_STYLE_TYPE.PARAGRAPH, builtin=True)
        entry = style(f"toc {level}", 11, 4 if bold else 0, 1, bold=bold, spacing=1.05)
        entry.paragraph_format.left_indent = Cm(indent)
        entry.paragraph_format.tab_stops.add_tab_stop(Cm(WIDTH), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
    typed = styles.add_style("Verbatim Char", WD_STYLE_TYPE.CHARACTER)
    set_font(typed, CODE, SIZE - 1.5)
    todo = styles.add_style("Cần điền", WD_STYLE_TYPE.CHARACTER)
    todo.font.color.rgb = RGBColor.from_string(FILL_IN)
    return doc


def add_numbering(doc: Doc, levels: list[tuple[str, str, str]]) -> int:
    """Một kiểu đánh số nhiều cấp. Mỗi cấp: (dạng số, chữ hiện ra, kiểu đoạn gắn với cấp đó hoặc rỗng)."""
    numbering = doc.part.numbering_part.element
    fresh = 1 + max(int(node.get(qn("w:abstractNumId"))) for node in numbering.findall(qn("w:abstractNum")))
    made = element("w:abstractNum", abstractNumId=fresh)
    made.append(element("w:multiLevelType", val="multilevel"))
    for k, (form, shown, style) in enumerate(levels):
        level = element("w:lvl", ilvl=k)
        level.extend([element("w:start", val=1), element("w:numFmt", val=form)])
        if style:
            level.append(element("w:pStyle", val=style))
        level.append(element("w:suff", val="tab" if shown.startswith("[") else "space"))
        level.append(element("w:lvlText", val=shown))
        made.append(level)
    numbering.find(qn("w:num")).addprevious(made)
    return numbering.add_num(fresh).numId


def set_number(properties: Any, number_id: int, level: int = 0) -> None:
    made = element("w:numPr")
    made.append(element("w:ilvl", val=level))
    made.append(element("w:numId", val=number_id))
    later = ("pBdr", "shd", "tabs", "spacing", "ind", "contextualSpacing", "jc", "outlineLvl", "rPr")
    put(properties, made, *(f"w:{name}" for name in later))


def number_headings(doc: Doc) -> None:
    styles = {level: doc.styles[f"Heading {level}"] for level in (1, 2, 3)}
    shown = {1: "Chương\u00a0%1.", 2: "%1.%2", 3: "%1.%2.%3"}
    chapters = add_numbering(doc, [("decimal", shown[level], style.style_id) for level, style in styles.items()])
    appendices = add_numbering(doc, [("upperLetter", "Phụ\u00a0lục\u00a0%1.", "")])
    sources = add_numbering(doc, [("decimal", "[%1]", "")])
    for level, style in styles.items():
        set_number(style.element.get_or_add_pPr(), chapters, level - 1)
    set_number(doc.styles["Tham khảo"].element.get_or_add_pPr(), sources)
    after_references = False
    for one in doc.paragraphs:
        if one.style.name == "Heading 1" and (one.text in (SUMMARY, REFERENCES) or after_references):
            set_number(one._p.get_or_add_pPr(), appendices if after_references else 0)
            after_references |= one.text == REFERENCES


def text_width(words: str, size: float, kind: str) -> float:
    """Bề ngang của một dòng chữ, tính bằng cm."""
    for name in RULERS[kind]:
        try:
            return ImageFont.truetype(name, 100).getlength(words) / 100 * size / 72 * 2.54
        except OSError:
            continue
    return len(words) * 0.5 * size / 72 * 2.54


def cell_width(cell: Any) -> float:
    """Bề ngang đủ để dòng dài nhất của ô không bị ngắt."""
    longest = 0.0
    for one in cell.paragraphs:
        line = 0.0
        for run in one._p.iter(qn("w:t"), qn("m:t"), qn("w:br")):
            if run.tag == qn("w:br"):
                longest, line = max(longest, line), 0.0
                continue
            owner = run.getparent()
            code = any(node.get(qn("w:val")) == "VerbatimChar" for node in owner.iter(qn("w:rStyle")))
            bold = owner.find(".//" + qn("w:b")) is not None
            kind = "math" if run.tag == qn("m:t") else "code" if code else "bold" if bold else "text"
            spaced = re.sub(r"([=<>≤≥+−∈∪∩])", r" \1 ", run.text or "") if kind == "math" else run.text or ""
            line += text_width(spaced, CELL_CODE if code else CELL_SIZE, kind) * (1.15 if kind == "math" else 1)
        longest = max(longest, line)
    return longest


def table_widths(table: Table, shape: TableShape) -> list[float]:
    """Cột ``auto`` vừa chữ, các cột ``fr`` chia nhau phần còn lại. Mã giả chiếm hết bề ngang trang."""
    if shape.columns == ALGORITHM:
        return [WIDTH]
    count = len(table.columns)
    listed = re.findall(r"auto|[\d.]+fr", shape.columns)
    listed = listed if len(listed) == count else ["auto"] * count
    padding = 0.42
    natural = [0.0] * count
    for row in table.rows:
        cells = row._tr.tc_lst
        for k, cell in enumerate(row.cells):
            if len(cells) == count and listed[k] == "auto":
                natural[k] = max(natural[k], cell_width(cell) * 1.03 + padding)
    shares = [float(one[:-2]) if one != "auto" else 0.0 for one in listed]
    room = WIDTH - sum(natural)
    if sum(shares):
        return [width or room * share / sum(shares) for width, share in zip(natural, shares, strict=True)]
    return natural if room >= 0 else [width * WIDTH / sum(natural) for width in natural]


def may_break(rows: Sequence[Any], k: int) -> bool:
    """Có được sang trang sau hàng ``k`` không: chỉ bảng dài mới được cắt, mỗi bên phải còn ít nhất ba hàng, và không
    cắt giữa một nhóm hàng.
    """
    return len(rows) > 10 and 3 <= k <= len(rows) - 4 and bool(rows[k + 1].cells[0].text.strip())


def format_tables(doc: Doc, shapes: list[TableShape]) -> None:
    """Ba đường kẻ, cột vừa chữ, không cắt đôi hàng, lặp hàng tiêu đề khi sang trang."""
    ink = "404040"
    for table, shape in zip(doc.tables, shapes, strict=True):
        columns(table, table_widths(table, shape))
        rules(table, {"top": (8, ink), "bottom": (8, ink)})
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        for cell in table.rows[0].cells:
            edge(cell, bottom=(4, ink))
        for k in shape.ruled:
            for cell in table.rows[k].cells:
                edge(cell, top=(4, ink))
        margins = element("w:tblCellMar")
        for side in ("left", "right"):
            margins.append(element(f"w:{side}", w=105, type="dxa"))
        put(table._tbl.tblPr, margins, "w:tblLook")
        for run in table._tbl.iter(qn("w:rPr")):
            if any(one.get(qn("w:val")) == "VerbatimChar" for one in run.findall(qn("w:rStyle"))):
                run.append(element("w:sz", val=round(2 * CELL_CODE)))
        keep_rows_whole(table)
        repeat_header(table)
        rows = list(table.rows)
        for k, row in enumerate(rows[:-1]):
            if shape.columns == ALGORITHM or not may_break(rows, k):
                for one in row._tr.iter(qn("w:p")):
                    Paragraph(one, table).paragraph_format.keep_with_next = True
        after = table._tbl.getnext()
        if after is not None and after.tag == qn("w:p"):
            follow = Paragraph(after, doc)
            if not follow.style.name.startswith("Heading"):
                follow.paragraph_format.space_before = Pt(10)


def format_paragraphs(doc: Doc) -> None:
    """Lời dẫn đi cùng bảng, công thức hoặc khối mã ngay dưới nó. Khối mã theo cỡ chữ của kiểu đoạn, không cắt đôi."""
    listing = doc.styles["Source Code"].style_id
    for one in doc.paragraphs:
        shape, after = one.paragraph_format, one._p.getnext()
        if one.style.style_id == listing:
            for properties in list(one._p.iter(qn("w:rPr"))):
                properties.getparent().remove(properties)
            shape.keep_together = True
        elif after.tag == qn("w:tbl") or (
            after.tag == qn("w:p") and (after.style == listing or after.find(qn("m:oMathPara")) is not None)
        ):
            shape.keep_with_next = True
            if one.style.name == "Caption":
                shape.space_before, shape.space_after = Pt(10), Pt(4)


def shown(node: Any) -> str:
    return "".join(one.text or "" for one in node.iter(qn("m:t")))


def is_operand(node: Any, last: bool) -> bool:
    """Ký hiệu đứng cạnh tên hàm có phải một số hạng không. ``last``: nó đứng trước tên hàm, nên xét chữ cuối."""
    if node.tag != qn("m:r"):
        return node.tag != qn("m:box") and (last or node.tag != qn("m:d"))
    letter = shown(node)[-1 if last else 0]
    if letter == "|" and last:  # dấu | thứ chẵn là dấu đóng
        return sum(shown(one).count("|") for one in (node, *node.itersiblings(preceding=True))) % 2 == 0
    return letter.isalnum() or letter in ("|)]" if last else "|")


def repair_formulas(doc: Doc) -> None:
    """Sửa công thức do pandoc ghi: vài phần tử trái lược đồ OOXML, tên hàm dính vào ký hiệu bên cạnh."""
    body = doc.element.body
    for properties in body.iter(qn("m:rPr")):
        if properties.find(qn("m:nor")) is not None and (kind := properties.find(qn("m:sty"))) is not None:
            properties.remove(kind)
    for column in body.iter(qn("m:mcPr")):
        column.insert(0, column.find(qn("m:count")))
    for run in list(body.iter(qn("m:r"))):  # khoảng trống viết thành chữ, nếu không LibreOffice bỏ mất
        if (words := shown(run)).isspace():
            run.getparent().replace(run, upright(words))
    for words in body.iter(qn("m:t")):  # dấu cách ở hai đầu bị XML bỏ, dấu cách không ngắt thì không
        words.text = re.sub(r"^ | $", "\u00a0", words.text or "")
    for sign in body.iter(qn("m:nary")):  # w(t, d) sau dấu tổng: pandoc chỉ đưa chữ w vào trong
        operand, depth, after = sign.find(qn("m:e")), 0, sign.getnext()
        while after is not None and (depth or after.tag == qn("m:d") or shown(after) == "("):
            depth += (shown(after) == "(") - (shown(after) == ")")
            operand.append(after)
            after = sign.getnext() if depth else None
    for run in [one for one in body.iter(qn("m:r")) if shown(one) in FUNCTIONS]:
        if shown(run) not in ("log", "ln"):  # hai tên này LibreOffice biết là hàm, các tên khác nó viết nghiêng
            run.replace(run.find(qn("m:rPr")), upright("")[0])
        base = run.getparent()
        unit = base.getparent() if base.getparent().tag in (qn("m:sSub"), qn("m:limLow")) else run
        before, after = unit.getprevious(), unit.getnext()
        if before is not None and is_operand(before, last=True):
            unit.addprevious(upright("\u2006"))
        if after is not None and is_operand(after, last=False):
            unit.addnext(upright("\u2006"))
    for part in body.iter(qn("m:num"), qn("m:den")):  # LibreOffice dồn sang trái nếu tử hay mẫu bắt đầu bằng chữ đứng
        if part.find(f"{qn('m:r')}/{qn('m:rPr')}/{qn('m:nor')}") is not None:
            part.insert(0, parse_xml(f"<m:r {nsdecls('m')}><m:t>\u200b</m:t></m:r>"))
    for cell in body.iter(qn("w:tc")):  # công thức đứng một mình thì Word căn giữa; thêm một ký tự không có bề ngang
        for one in cell.iter(qn("w:p")):
            if one.find(qn("m:oMath")) is not None and one.find(qn("w:r")) is None:
                Paragraph(one, doc).add_run("\u200b")


def upright(words: str) -> Any:
    """Chữ đứng trong công thức."""
    return parse_xml(f'<m:r {nsdecls("m")}><m:rPr><m:nor/></m:rPr><m:t xml:space="preserve">{words}</m:t></m:r>')


def format_pictures(doc: Doc, screenshots: list[bool]) -> None:
    """Ảnh sát chữ; ảnh chụp màn hình có viền mảnh."""
    for inline in doc.element.body.iter(qn("wp:inline")):
        for side in "TBLR":
            inline.set(f"dist{side}", "0")
    line = f'<a:ln {nsdecls("a")} w="6350"><a:solidFill><a:srgbClr val="BFBFBF"/></a:solidFill></a:ln>'
    for picture, framed in zip(doc.element.body.iter(qn("pic:spPr")), screenshots, strict=True):
        if framed:
            put(picture, parse_xml(line))


def headings(doc: Doc) -> Iterator[tuple[Paragraph, int, str]]:
    """Từng chương và mục: đoạn văn, cấp, chữ hiện trong mục lục."""
    chapter, section, appendix = 0, 0, False
    for one in doc.paragraphs:
        words = "".join(part.text or "" for part in one._p.iter(qn("w:t"), qn("m:t")))
        if one.style.name == "Heading 2":
            section += 1
            yield one, 2, f"{chapter}.{section} {words}"
        elif one.style.name == "Heading 1" and words in (SUMMARY, REFERENCES):
            chapter, appendix = 0, words == REFERENCES
            yield one, 1, words
        elif one.style.name == "Heading 1":
            chapter, section = chapter + 1, 0
            yield one, 1, f"Phụ lục {chr(64 + chapter)}. {words}" if appendix else f"Chương {chapter}. {words}"


def add_contents(doc: Doc) -> None:
    """Mục lục, đứng trước chương đầu tiên. Số trang điền sau, khi đã dàn chữ."""
    found = [one for one, _, _ in headings(doc)]
    for k, one in enumerate(found):
        start = element("w:bookmarkStart", id=9000 + k, name=f"_Toc{k:09}")
        (one._p.insert(0, start) if one._p.pPr is None else one._p.pPr.addnext(start))
        one._p.append(element("w:bookmarkEnd", id=9000 + k))
    chapter = next(one for one in found if one.style.name == "Heading 1" and one.text != SUMMARY)
    chapter.insert_paragraph_before("Mục lục", style="TOC Heading")
    chapter.paragraph_format.page_break_before = True
    write_contents(doc, [])


def write_contents(doc: Doc, pages: list[int]) -> None:
    """Các dòng của mục lục, nằm trong một trường TOC để Word cập nhật được."""
    title = next(one for one in doc.paragraphs if one.style.name == "TOC Heading")._p
    while (old := title.getnext()).pPr.pStyle.val != doc.styles["Heading 1"].style_id:
        old.getparent().remove(old)
    entries = [(level, words) for _, level, words in headings(doc)]

    def mark(kind: str) -> str:
        return f'<w:r><w:fldChar w:fldCharType="{kind}"/></w:r>'

    def code(words: str) -> str:
        return f'<w:r><w:instrText xml:space="preserve"> {words} </w:instrText></w:r>'

    for k, (level, words) in reversed(list(enumerate(entries))):
        name, style = f"_Toc{k:09}", doc.styles[f"toc {level}"].style_id
        opening = mark("begin") + code(r'TOC \o "1-2" \h \z \u') + mark("separate") if k == 0 else ""
        closing = mark("end") if k + 1 == len(entries) else ""
        shown = f"<w:r><w:t>{pages[k] if pages else ''}</w:t></w:r>"
        number = mark("begin") + code(rf"PAGEREF {name} \h") + mark("separate") + shown + mark("end")
        line = (
            f'<w:p {nsdecls("w")}><w:pPr><w:pStyle w:val="{style}"/></w:pPr>{opening}'
            f'<w:hyperlink w:anchor="{name}" w:history="1"><w:r><w:t>{escape(words)}</w:t></w:r><w:r><w:tab/></w:r>'
            f"{number}</w:hyperlink>{closing}</w:p>"
        )
        title.addnext(parse_xml(line))


def fill_contents(path: Path, pages: list[int]) -> None:
    """Ghi số trang vào mục lục của một báo cáo đã dựng."""
    doc = Document(str(path))
    write_contents(doc, pages)
    doc.save(str(path))


def add_cover(doc: Doc) -> None:
    """Bìa nằm ở một phần riêng, không đánh số trang."""
    first = doc.paragraphs[0]

    def line(words: str, size: float, before: float, bold: bool = False, color: str | None = None) -> Paragraph:
        one = first.insert_paragraph_before(style="Normal")
        one.alignment = WD_ALIGN_PARAGRAPH.CENTER
        one.paragraph_format.space_before, one.paragraph_format.space_after = Pt(before), Pt(2)
        run = one.add_run(words)
        run.font.size, run.font.bold = Pt(size), bold
        if color:
            run.font.color.rgb = RGBColor.from_string(color)
        return one

    line("ĐẠI HỌC QUỐC GIA HÀ NỘI", 13, 0)
    line("TRƯỜNG ĐẠI HỌC VIỆT NHẬT", 13, 0, bold=True)
    if LOGO.exists():
        line("", 12, 26).add_run().add_picture(str(LOGO), height=Cm(3))
    line("Báo cáo đồ án học phần Toán rời rạc", 14, 60 if LOGO.exists() else 120)
    line("Đề tài 04", 14, 0)
    line("ViSearch", 38, 26, bold=True, color=DEEP)
    line(TITLE, 17, 2)
    space = line("", 12, 60)

    teacher = TEAM["giang_vien"]
    people = [("Giảng viên hướng dẫn", teacher or "[nhóm điền]", "")]
    for k, one in enumerate(TEAM["thanh_vien"]):
        people.append(("Nhóm thực hiện" if k == 0 else "", one["ten"], one["ma_sinh_vien"]))
    table = doc.add_table(rows=len(people), cols=3)
    space._p.addnext(table._tbl)
    columns(table, [5.2, 5, 2.8])
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    rules(table, {})
    for row, words in zip(table.rows, people, strict=True):
        for k, (cell, shown) in enumerate(zip(row.cells, words, strict=True)):
            run = cell.paragraphs[0].add_run(shown)
            run.font.size, run.font.bold = Pt(13), k == 1
            if shown.startswith("["):
                run.font.color.rgb = RGBColor.from_string(FILL_IN)
            cell.paragraphs[0].paragraph_format.space_after = Pt(4)

    last = line("Hà Nội, tháng 12 năm 2026", 13, 110)
    body = doc.sections[0]._sectPr
    cover = element("w:sectPr")
    cover.extend(deepcopy(part) for part in body if part.tag in (qn("w:pgSz"), qn("w:pgMar")))
    last._p.get_or_add_pPr().append(cover)
    put(body, element("w:pgNumType", start=1), "w:cols", "w:docGrid")


def build(target: Path) -> None:
    report = compose(read_source())
    tree = json.dumps({"pandoc-api-version": [1, 23], "meta": {}, "blocks": report.blocks})
    with tempfile.TemporaryDirectory() as folder:
        reference, written = Path(folder) / "mau.docx", Path(folder) / "bao-cao.docx"
        template().save(str(reference))
        options = ["--syntax-highlighting=none", f"--reference-doc={reference}", "-o", str(written)]
        run_pandoc(["-f", "json", "-t", "docx", *options], tree)
        doc = Document(str(written))
    modern(doc)
    for one in doc.element.body.iter(qn("w:p")):
        quotes = cycle("“”")  # pandoc đôi khi đóng ngoặc kép bằng dấu mở
        for words in one.iter(qn("w:t")):
            words.text = re.sub("[“”]", lambda _, quotes=quotes: next(quotes), NUMBERED.sub("\u00a0", words.text))
    repair_formulas(doc)
    number_headings(doc)
    format_paragraphs(doc)
    format_tables(doc, report.tables)
    format_pictures(doc, report.screenshots)
    add_contents(doc)
    add_cover(doc)
    number_pages(doc, QUIET)
    info = doc.core_properties
    info.title = f"ViSearch: {TITLE[0].lower()}{TITLE[1:]}"
    info.subject = "Báo cáo đồ án học phần Toán rời rạc, đề tài 04"
    info.author, info.language, info.comments = ", ".join(one["ten"] for one in TEAM["thanh_vien"]), "vi-VN", ""
    doc.save(str(target))


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "docs" / "bao-cao.docx"
    build(out)
    print(f"Đã ghi {out}, {out.stat().st_size / 1e6:.1f} MB")
