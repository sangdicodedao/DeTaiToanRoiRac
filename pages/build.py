"""Dựng bản trực tuyến vào ``dist/``: một trang tĩnh chạy trọn ViSearch trong trình duyệt, đặt được trên GitHub Pages.

    python pages/build.py                       # cần các gói trong requirements-dev.txt và Internet
    python -m http.server --directory dist      # rồi mở http://localhost:8000

Python trong trình duyệt là Pyodide. Mã ViSearch giữ nguyên; các gói lấy đúng phiên bản trong constraints.txt, trừ numpy
và lxml phải dùng bản đi kèm Pyodide. Trình duyệt không chạy được mã máy của Numba nên không kham nổi 100 000 bài: kho ở
đây gồm phần đầu của những bài đầu tiên trong kho đó và bộ tài liệu mẫu.
"""

from __future__ import annotations

import hashlib
import shutil
import sqlite3
import subprocess
import sys
import urllib.request
from collections.abc import Iterator
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "experiments")]

import prepare_corpus  # noqa: E402
from server import save_trees  # noqa: E402

from visearch.service import loaders  # noqa: E402
from visearch.service.app import SAMPLES, STATIC  # noqa: E402
from visearch.service.library import Library  # noqa: E402
from visearch.service.store import Store  # noqa: E402

HERE = Path(__file__).parent
SITE = ROOT / "dist"
DOWNLOADS = ROOT / "data" / "raw" / "pyodide"

ARTICLES = 2000
LENGTH = 3000  # số ký tự giữ lại của mỗi bài, tính tròn đoạn văn

PYODIDE = "https://cdn.jsdelivr.net/pyodide/v314.0.8/full"
RUNTIME = {
    "pyodide.mjs": "1bb8cc14f9405aaa7cd4e00c12edd0a8539de9cc026618d6ee5a9663f367dc70",
    "pyodide.asm.mjs": "22514b8be6980e28a02c8b1d6387ce8dfe666fc4edf8d547cff5dce29ff4d972",
    "pyodide.asm.wasm": "e14d49ceca9b4a0e274ea918f3a898de2d3880b6e5573a6cfe1a2267ecc70329",
    "pyodide-lock.json": "5dc2fc119108bc148c7457dc86e7675b5c87e1cafd420b9c34c1eaef7b36c010",
    "python_stdlib.zip": "2bd3394a145bfbbe5bbc9d9d6ab9136abbb986c6fef6c142b3a2962227aa5c28",
}
COMPILED = {
    "numpy-2.4.6-cp314-cp314-pyemscripten_2026_0_wasm32.whl": (
        "a292c1f5d7d8a2208cd5e94fc467604c131cabcd2fc14fed6eefde121e7fabdf"
    ),
    "lxml-6.1.3-cp314-cp314-pyemscripten_2026_0_wasm32.whl": (
        "6a0b98f57a538cb6af4868c3499efec2bb52f7ed59fed94b7fbf195d6e40281f"
    ),
}
PLATFORM = "--python-version 3.14 --implementation cp --abi cp314 --platform pyemscripten_2026_0_wasm32".split()
PACKAGES = (
    "annotated-doc annotated-types anyio fastapi idna opentelemetry-api pydantic pydantic_core pypdf python-docx"
    " python-multipart starlette typing-inspection typing_extensions"
).split()


def main() -> None:
    shutil.rmtree(SITE, ignore_errors=True)
    shutil.copytree(STATIC, SITE)
    for name in ("index.html", "page.js", "worker.js"):
        shutil.copy(HERE / name, SITE)
    (SITE / "pyodide").mkdir()
    for name, digest in RUNTIME.items():
        shutil.copy(download(name, digest), SITE / "pyodide")
    pack_code(SITE / "code.zip")
    pack_library(SITE / "library.zip")
    size = sum(path.stat().st_size for path in SITE.rglob("*") if path.is_file())
    print(f"Đã dựng {SITE}, {size / 1e6:.1f} MB.")


def download(name: str, digest: str) -> Path:
    """Tải một tệp của Pyodide nếu chưa có và đối chiếu mã băm."""
    path = DOWNLOADS / name
    if not path.exists():
        DOWNLOADS.mkdir(parents=True, exist_ok=True)
        partial = path.with_name(name + ".part")
        urllib.request.urlretrieve(f"{PYODIDE}/{name}", partial)
        partial.replace(path)
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        sys.exit(f"Tệp {path} không khớp mã băm; hãy xóa và chạy lại.")
    return path


def pack_code(target: Path) -> None:
    """Gói mã ViSearch và mọi thư viện thành một tệp; bỏ những phần chỉ dùng khi phát triển."""
    with TemporaryDirectory() as folder, ZipFile(target, "w", ZIP_DEFLATED, compresslevel=9) as packed:
        pip = [sys.executable, "-m", "pip", "download", "--quiet", "--no-deps", "--only-binary=:all:", *PLATFORM]
        subprocess.run([*pip, "-c", str(ROOT / "constraints.txt"), "--dest", folder, *PACKAGES], check=True)
        for wheel in [*sorted(Path(folder).glob("*.whl")), *(download(*item) for item in COMPILED.items())]:
            with ZipFile(wheel) as unpacked:
                for name in unpacked.namelist():
                    if not name.endswith((".pyi", ".pxd", ".pxi", ".h", ".a")) and "/tests/" not in name:
                        packed.writestr(name, unpacked.read(name))
        for path in sorted((ROOT / "visearch").rglob("*")):
            if path.is_file() and STATIC not in path.parents and "__pycache__" not in path.parts:
                packed.write(path, path.relative_to(ROOT))
        packed.write(HERE / "server.py", "server.py")


def pack_library(target: Path) -> None:
    """Dựng kho cùng chỉ mục và hai cây BK ngay bây giờ, để trình duyệt chỉ việc mở."""
    prepare_corpus.download()
    with TemporaryDirectory() as name:
        folder = Path(name)
        store = Store(folder / "documents.db")
        store.add_many(articles())
        store.close()
        library = Library(folder)
        for path in sorted(p for p in SAMPLES.iterdir() if p.suffix in loaders.READERS):
            library.add(path.stem, loaders.load(path.name, path.read_bytes()).text, path.name)
        library.compact()
        library.warm_up()
        save_trees(library, folder)
        library.close()
        with sqlite3.connect(folder / "documents.db") as db:
            db.execute("PRAGMA journal_mode = DELETE")  # trình duyệt không có bộ nhớ chung mà chế độ WAL cần
        db.close()
        with ZipFile(target, "w", ZIP_DEFLATED, compresslevel=9) as packed:
            for path in sorted(folder.rglob("*")):
                if path.is_file():
                    packed.write(path, path.relative_to(folder))


def articles() -> Iterator[tuple[str, str, str]]:
    for title, text, url in prepare_corpus.articles(ARTICLES):
        yield title, beginning(text), url


def beginning(text: str) -> str:
    """Các đoạn văn đầu tiên, tới khi đủ ``LENGTH`` ký tự."""
    kept, size = [], 0
    for paragraph in text.split("\n\n"):
        if size >= LENGTH:
            break
        kept.append(paragraph)
        size += len(paragraph)
    return "\n\n".join(kept)


if __name__ == "__main__":
    main()
