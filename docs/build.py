"""Dựng các tệp nộp kèm trong docs/ từ số đo, mã nguồn và ảnh chụp ứng dụng.

    python docs/build.py

    bao-cao.docx, bao-cao.pdf   báo cáo
    trinh-bay.pptx              slide
    loi-noi.docx                lời nói khớp từng slide, có ảnh thu nhỏ của slide

Số trang trong mục lục, bản PDF và ảnh thu nhỏ do chính Word và PowerPoint làm, nên cần Windows có Office. Máy không
có Office vẫn dựng được bao-cao.docx và trinh-bay.pptx.
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from docx import Document
from pptx import Presentation

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
REPORT, PRINTED, SLIDES, SPEECH = (
    DOCS / f"{name}" for name in ("bao-cao.docx", "bao-cao.pdf", "trinh-bay.pptx", "loi-noi.docx")
)


def load(path: Path) -> Any:
    return (Presentation if path.suffix == ".pptx" else Document)(str(path))


def check(path: Path) -> None:
    """Dừng lại nếu tệp cũ đang mở, hoặc đã được sửa tay: Office tăng ``revision`` mỗi lần lưu, bản dựng thì là 1."""
    if not path.exists():
        return
    try:
        path.open("r+b").close()
    except PermissionError:
        sys.exit(f"docs/{path.name} đang mở. Hãy đóng tệp đó rồi chạy lại.")
    if path.suffix != ".pdf" and load(path).core_properties.revision > 1:
        sys.exit(f"docs/{path.name} đã được sửa tay nên không ghi đè. Muốn dựng bản mới thì đổi tên tệp đó trước.")


def seal(path: Path) -> None:
    made = load(path)
    info = made.core_properties
    info.last_modified_by, info.comments, info.revision = info.author, "", 1
    info.created = info.modified = datetime.now(UTC).replace(tzinfo=None, microsecond=0)
    made.save(str(path))


def run(*command: str | Path) -> None:
    if subprocess.run([str(part) for part in command], cwd=ROOT).returncode:
        sys.exit("Dừng lại vì bước vừa rồi bị lỗi.")


def script(name: str, *paths: str | Path) -> None:
    run(sys.executable, "-X", "utf8", DOCS / name, *paths)


def office(task: str, *paths: str | Path) -> None:
    run("powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", DOCS / "deck" / "office.ps1", task, *paths)


def has_office() -> bool:
    if sys.platform != "win32":
        return False
    import winreg

    try:
        for name in ("Word.Application", "PowerPoint.Application"):
            winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, name).Close()
    except FileNotFoundError:
        return False
    return True


def main() -> None:
    for path in (REPORT, PRINTED, SLIDES, SPEECH):
        check(path)
    script("report.py", REPORT)
    script("deck/slides.py", SLIDES)
    seal(SLIDES)
    if not has_office():
        seal(REPORT)
        print("Máy này không có Word và PowerPoint nên chưa có mục lục, bao-cao.pdf và loi-noi.docx.")
        return
    office("pdf", REPORT, PRINTED)
    seal(REPORT)
    with tempfile.TemporaryDirectory() as pictures:
        office("slides", SLIDES, pictures)
        script("deck/speech.py", pictures, SPEECH)
    seal(SPEECH)


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    main()
