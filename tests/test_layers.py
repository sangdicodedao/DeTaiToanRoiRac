"""R1, R2: lõi tự cài và không phụ thuộc vào dịch vụ, giao diện hay thư viện tìm kiếm có sẵn."""

import ast
import sys
from pathlib import Path

import pytest

PACKAGE = Path(__file__).resolve().parents[1] / "visearch"
CORE = sorted((PACKAGE / "core").glob("*.py"))


def imported(path: Path) -> set[str]:
    """Tên gói ngoài cùng của mọi thứ được nhập; phần nhập tương đối giữ nguyên các dấu chấm."""
    names = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names |= {alias.name.split(".")[0] for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            names.add("." * node.level if node.level else (node.module or "").split(".")[0])
    return names


@pytest.mark.parametrize("path", CORE, ids=lambda path: path.stem)
def test_core_needs_only_numpy_and_numba(path):
    foreign = imported(path) - set(sys.stdlib_module_names) - {".", "numpy", "numba"}
    assert not foreign


def test_text_processing_needs_only_the_standard_library():
    """Môi trường chạy Lucene làm đối chứng dùng lại đúng tệp này mà không cài NumPy."""
    assert imported(PACKAGE / "core" / "textproc.py") <= set(sys.stdlib_module_names)


def test_only_the_service_knows_the_web_and_the_database():
    """Trừ lệnh khởi động __main__.py: nó phải nhận ra lỗi mở kho để báo bằng một câu dễ hiểu."""
    outside = [path for path in PACKAGE.rglob("*.py") if path.parent.name != "service" and path.stem != "__main__"]
    for path in outside:
        used = imported(path) & {"fastapi", "starlette", "sqlite3", "pypdf", "docx", "pydantic"}
        assert not used, f"{path.name} dùng {used}"
