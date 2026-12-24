"""Tài liệu phải khớp với mã: đoạn mã trích trong docs/giai-thich-ma.md có thật trong mã nguồn."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
GUIDE = (ROOT / "docs" / "giai-thich-ma.md").read_text(encoding="utf-8")
# Mỗi đoạn mã mở đầu bằng một dòng "# tên_tệp.py"; dòng "..." là chỗ đã lược.
QUOTES = re.findall(r"```python\n# (\w+\.py)\n(.*?)```", GUIDE, re.DOTALL)


@pytest.mark.parametrize(("name", "code"), QUOTES, ids=[f"{name}-{i}" for i, (name, _) in enumerate(QUOTES)])
def test_quoted_code_is_in_the_source(name: str, code: str) -> None:
    source = (ROOT / "visearch" / "core" / name).read_text(encoding="utf-8")
    at = 0
    for part in re.split(r"^ *\.\.\.\n", code, flags=re.MULTILINE):
        at = source.find(part, at)
        assert at >= 0, f"{name} không còn đoạn:\n{part}"


def test_every_code_block_names_its_file() -> None:
    assert GUIDE.count("```python") == len(QUOTES) > 20


def test_every_core_file_is_explained() -> None:
    files = {path.name for path in (ROOT / "visearch" / "core").glob("*.py")} - {"__init__.py"}
    assert {name for name in files if f"`{name}`" not in GUIDE} == set()
