"""R6: mã giao diện chạy thẳng trong trình duyệt, không qua bước dựng nào.

Không có bước dựng thì cũng không có ai báo trước rằng một tên viết sai hay một chuỗi đóng thiếu sẽ làm
cả trang trắng, nên các kiểm tra ở đây thay cho việc đó.
"""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest

import visearch

STATIC = Path(visearch.__file__).parent / "static"
MODULES = sorted((STATIC / "js").glob("*.js"))

_IMPORT = re.compile(r'^import \{([^}]+)\} from "([^"]+)";', re.MULTILINE)
_EXPORT = re.compile(r"^export (?:async )?(?:function|const|class) (\w+)", re.MULTILINE)


def exports(module: Path) -> set[str]:
    source = module.read_text(encoding="utf-8")
    if module.name.startswith("vue"):  # tệp rút gọn: export{gốc as tên,...}
        listed = source[source.rindex("export{") + 7 : source.rindex("}")]
        return {part.split(" as ")[-1].strip() for part in listed.split(",")}
    return set(_EXPORT.findall(source))


@pytest.mark.parametrize("module", MODULES, ids=lambda path: path.name)
def test_every_imported_name_is_exported(module: Path) -> None:
    for names, target in _IMPORT.findall(module.read_text(encoding="utf-8")):
        wanted = {name.strip() for name in names.split(",") if name.strip()}
        assert wanted <= exports((module.parent / target).resolve()), target


def test_every_mentioned_file_exists() -> None:
    page = (STATIC / "index.html").read_text(encoding="utf-8")
    fonts = (STATIC / "fonts.css").read_text(encoding="utf-8")
    mentioned = re.findall(r'(?:href|src)="([^"#]+)"', page) + re.findall(r'url\("?([^")]+)"?\)', fonts)
    assert len(mentioned) >= 5
    for name in mentioned:
        assert "//" not in name, "giao diện phải chạy được khi không có Internet"
        assert (STATIC / name.removeprefix("/static/").removeprefix("./").removeprefix("/")).is_file(), name


def test_every_style_class_is_used() -> None:
    used = "".join(path.read_text(encoding="utf-8") for path in [STATIC / "index.html", *MODULES])
    styles = re.sub(r"/\*.*?\*/", "", (STATIC / "style.css").read_text(encoding="utf-8"), flags=re.DOTALL)
    selectors = re.sub(r"\{[^{}]*\}", " ", styles)
    names = set(re.findall(r"\.([a-z][\w-]*)", selectors))
    # Vue tự thêm các lớp fade-*.
    unused = {name for name in names if not name.startswith("fade-") and not re.search(rf"\b{name}\b", used)}
    assert not unused


@pytest.mark.skipif(shutil.which("node") is None, reason="cần Node để kiểm cú pháp")
@pytest.mark.parametrize("module", MODULES, ids=lambda path: path.name)
def test_syntax(module: Path, tmp_path: Path) -> None:
    copy = tmp_path / f"{module.stem}.mjs"  # đuôi .mjs để Node đọc như mô-đun
    copy.write_bytes(module.read_bytes())
    checked = subprocess.run(["node", "--check", str(copy)], capture_output=True, text=True, encoding="utf-8")
    assert checked.returncode == 0, checked.stderr
