"""Lấy chữ của tệp DOCX: đoạn văn, bảng, hộp chữ và công thức."""

from __future__ import annotations

import io
from collections.abc import Iterator
from typing import Any

import docx
from docx.oxml.ns import qn

from .loaders import INVISIBLE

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


def lines(data: bytes) -> Iterator[str]:
    """Từng dòng chữ của tệp."""
    return _lines(docx.Document(io.BytesIO(data)).element.body)


def _lines(container: Any) -> Iterator[str]:
    """Đoạn văn, hộp chữ và bảng theo đúng thứ tự trong tài liệu; ô gộp chỉ đọc một lần.

    Duyệt thẳng cây XML vì python-docx bỏ qua ô điều khiển nội dung, chữ chèn khi theo dõi thay đổi và hộp chữ.
    """
    for item in _nearest(container, _BLOCKS):
        if item.tag == _TABLE:
            for row in _nearest(item, _ROWS):
                cells = (cell for cell in _nearest(row, _CELLS) if cell.vMerge != "continue")
                yield "\t".join(" ".join(_lines(cell)) for cell in cells)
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
                yield from _lines(box)


def _formula(element: Any) -> str:
    """Công thức viết trên một dòng, ví dụ ``n^2/2``. Word ghi ngoặc và dấu tổng trong thuộc tính, không trong chữ."""
    if element.tag == _SYMBOL:
        return INVISIBLE.sub("", element.text or "")  # chỗ trống trong công thức có khi là một ký tự vô hình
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
