"""Dựng báo cáo: python docs/build.py

    docs/bao-cao.docx   nguồn trong docs/bao-cao, số liệu trong experiments/results
    docs/bao-cao.pdf    bản in

Mục lục cần số trang, mà số trang chỉ có khi đã dàn chữ. Word tự làm việc đó; máy không có Word thì dùng LibreOffice.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn
from pypdf import PdfReader
from pypdf.generic import Destination
from report import fill_contents

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
REPORT, PRINTED = DOCS / "bao-cao.docx", DOCS / "bao-cao.pdf"

# LibreOffice vẽ mọi công thức ở cỡ chữ riêng của nó, mặc định 12, không theo cỡ chữ của đoạn văn.
FORMULA_SIZE = """<?xml version="1.0" encoding="UTF-8"?>
<oor:items xmlns:oor="http://openoffice.org/2001/registry">
<item oor:path="/org.openoffice.Office.Math/StandardFormat">
<prop oor:name="BaseSize" oor:op="fuse"><value>11</value></prop></item>
</oor:items>
"""


def check(path: Path) -> None:
    """Dừng lại nếu tệp cũ đang mở, hoặc đã được sửa tay: Word tăng ``revision`` mỗi lần lưu, bản dựng thì là 1."""
    if not path.exists():
        return
    try:
        path.open("r+b").close()
    except PermissionError:
        sys.exit(f"docs/{path.name} đang mở. Hãy đóng tệp đó rồi chạy lại.")
    if path.suffix == ".docx" and Document(str(path)).core_properties.revision > 1:
        sys.exit(f"docs/{path.name} đã được sửa tay nên không ghi đè. Muốn dựng bản mới thì đổi tên tệp đó trước.")


def seal(path: Path) -> None:
    made = Document(str(path))
    info = made.core_properties
    info.last_modified_by, info.comments, info.revision = info.author, "", 1
    info.created = info.modified = datetime.now(UTC).replace(tzinfo=None, microsecond=0)
    made.save(str(path))


def run(*command: str | Path) -> None:
    if subprocess.run([str(part) for part in command], cwd=ROOT).returncode:
        sys.exit("Dừng lại vì bước vừa rồi bị lỗi.")


def has_word() -> bool:
    if sys.platform != "win32":
        return False
    import winreg

    try:
        winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, "Word.Application").Close()
    except FileNotFoundError:
        return False
    return True


def heading_pages(printed: Path) -> list[int]:
    """Số trang của từng chương và mục, đọc từ dấu trang của bản PDF. Bìa không đánh số."""
    reader = PdfReader(printed)

    def walk(outline: list[Destination | list], level: int = 1) -> list[int]:
        found: list[int] = []
        for one in outline:
            if isinstance(one, list):
                found += walk(one, level + 1)
            elif level <= 2:
                found.append(reader.get_destination_page_number(one))
        return found

    return walk(reader.outline)


def libreoffice(program: str) -> None:
    """Xuất PDF, chép số trang vào mục lục, xuất lại, cho tới khi số trang không đổi nữa."""
    pages: list[int] = []
    for _ in range(5):
        fill_contents(REPORT, pages)
        PRINTED.unlink(missing_ok=True)
        with tempfile.TemporaryDirectory() as profile:
            settings = Path(profile) / "user" / "registrymodifications.xcu"
            settings.parent.mkdir()
            settings.write_text(FORMULA_SIZE, encoding="utf-8")
            place = f"-env:UserInstallation={Path(profile).as_uri()}"
            run(program, place, "--headless", "--convert-to", "pdf", "--outdir", DOCS, REPORT)
        if (found := heading_pages(PRINTED)) == pages:
            return check_formulas()
        pages = found
    sys.exit("Số trang trong mục lục không ổn định.")


def check_formulas() -> None:
    """LibreOffice thiếu gói Math thì bỏ mọi công thức mà không báo; gặp công thức không hiểu thì nó in dấu ¿."""
    printed = [page.extract_text() for page in PdfReader(PRINTED).pages]
    body = Document(str(REPORT)).element.body
    prose, formulas = ({sign for node in body.iter(qn(kind)) for sign in node.text or ""} for kind in ("w:t", "m:t"))
    if not (formulas - prose) & set("".join(printed)):
        sys.exit("Bản PDF không có công thức nào. Trên Ubuntu, hãy cài gói libreoffice-math rồi dựng lại.")
    if broken := [str(k) for k, page in enumerate(printed, 1) if "¿" in page]:
        sys.exit(f"LibreOffice không đọc được một công thức ở trang {', '.join(broken)} của tệp PDF.")


def main() -> None:
    check(REPORT)
    check(PRINTED)
    run(sys.executable, "-X", "utf8", DOCS / "report.py", REPORT)
    if has_word():
        run("powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", DOCS / "word.ps1", REPORT, PRINTED)
    elif program := shutil.which("soffice"):
        libreoffice(program)
    else:
        print("Máy này không có Word lẫn LibreOffice nên chưa có mục lục và bao-cao.pdf.")
    seal(REPORT)


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    main()
