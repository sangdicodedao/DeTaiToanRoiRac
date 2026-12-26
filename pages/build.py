"""Dựng bản trực tuyến vào ``dist/``: một trang tĩnh chạy trọn ViSearch trong trình duyệt, đặt được trên GitHub Pages.

    python pages/build.py                       # cần các gói trong requirements-dev.txt, Node.js 22 và Internet
    python -m http.server --directory dist      # rồi mở http://localhost:8000

Python trong trình duyệt là Pyodide. Mã ViSearch giữ nguyên, các gói lấy đúng phiên bản trong constraints.txt; gói nào
có phần viết bằng C thì dùng bản đi kèm Pyodide. Ba việc còn lại nằm ở ba tệp bên cạnh: ``kernels.py`` dịch các hàm
Numba sang WebAssembly, ``corpus.py`` ghi kho ra các tệp tĩnh, ``remote.py`` đọc chúng từng mảnh trong trình duyệt.

Mọi tệp trừ trang mở đầu nằm trong một thư mục mang thời điểm dựng. Trình duyệt còn giữ trang cũ thì không lấy nhầm mã
hay dữ liệu của bản mới.
"""

from __future__ import annotations

import hashlib
import re
import shutil
import subprocess
import sys
import urllib.request
from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "experiments")]

import corpus  # noqa: E402
import prepare_corpus  # noqa: E402
from quality import LUCENE_RUN, read_topics  # noqa: E402

from visearch.service import loaders  # noqa: E402
from visearch.service.app import SAMPLES, STATIC  # noqa: E402
from visearch.service.library import Library  # noqa: E402
from visearch.service.store import Store  # noqa: E402

HERE = Path(__file__).parent
SITE = ROOT / "dist"
DOWNLOADS = ROOT / "data" / "raw" / "pyodide"
ARTICLES = 100_000

PYODIDE = "https://cdn.jsdelivr.net/pyodide/v314.0.8/full"
RUNTIME = {
    "pyodide.mjs": "1bb8cc14f9405aaa7cd4e00c12edd0a8539de9cc026618d6ee5a9663f367dc70",
    "pyodide.asm.mjs": "22514b8be6980e28a02c8b1d6387ce8dfe666fc4edf8d547cff5dce29ff4d972",
    "pyodide.asm.wasm": "e14d49ceca9b4a0e274ea918f3a898de2d3880b6e5573a6cfe1a2267ecc70329",
    "pyodide-lock.json": "5dc2fc119108bc148c7457dc86e7675b5c87e1cafd420b9c34c1eaef7b36c010",
    "python_stdlib.zip": "2bd3394a145bfbbe5bbc9d9d6ab9136abbb986c6fef6c142b3a2962227aa5c28",
}
# Mã Python chia thành ba gói: phần luôn cần, phần đọc tệp Word và phần đọc tệp PDF chỉ tải khi có tệp cần đọc.
COMPILED = {
    "code": (
        "numpy-2.4.6-cp314-cp314-pyemscripten_2026_0_wasm32.whl",
        "a292c1f5d7d8a2208cd5e94fc467604c131cabcd2fc14fed6eefde121e7fabdf",
    ),
    "word": (
        "lxml-6.1.3-cp314-cp314-pyemscripten_2026_0_wasm32.whl",
        "6a0b98f57a538cb6af4868c3499efec2bb52f7ed59fed94b7fbf195d6e40281f",
    ),
    "pdf": (
        "pycryptodome-3.23.0-cp37-abi3-pyemscripten_2026_0_wasm32.whl",
        "67b86abb0de02dceebf422d10fc6e0e3754aea08626d1957e6fe69b75cbf644d",
    ),
}
PACKAGES = {
    "code": "annotated-doc annotated-types anyio fastapi idna opentelemetry-api pydantic pydantic_core python-multipart"
    " starlette typing-inspection typing_extensions",
    "word": "python-docx",
    "pdf": "pypdf",
}
PLATFORM = "--python-version 3.14 --implementation cp --abi cp314 --platform pyemscripten_2026_0_wasm32".split()
UNUSED = re.compile(  # những phần không bao giờ được nạp
    r"\.(pyi|pxd|pxi|h|a)$|/tests/|^Crypto/(PublicKey|SelfTest|Signature)/"
    r"|^numpy/(core|ctypeslib|doc|f2py|fft|polynomial|random|testing|typing)/"
)


def main() -> None:
    files = SITE / f"{datetime.now(UTC):%Y%m%d%H%M%S}"
    shutil.rmtree(SITE, ignore_errors=True)
    shutil.copytree(STATIC, files, ignore=shutil.ignore_patterns("index.html"))
    for name in ("page.js", "worker.js"):
        shutil.copy(HERE / name, files)
    (files / "pyodide").mkdir()
    for name, digest in RUNTIME.items():
        shutil.copy(download(name, digest), files / "pyodide")
    pack_code(files)
    subprocess.run([sys.executable, HERE / "kernels.py", files / "kernels.wasm"], check=True)
    prepare_corpus.download()
    with TemporaryDirectory() as name:
        library = build_library(prepare_corpus.articles(ARTICLES), Path(name))
        corpus.write(library, files)
        write_page(files, library.store.count())
        library.close()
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


def pack_code(files: Path) -> None:
    """Gom mã ViSearch và các thư viện, bỏ những phần không dùng tới, biên dịch sẵn rồi nén thành ba gói."""
    with TemporaryDirectory() as name:
        wheels, code = Path(name, "wheels"), Path(name, "code")
        pip = [sys.executable, "-m", "pip", "download", "--quiet", "--no-deps", "--only-binary=:all:", *PLATFORM]
        for part, packages in PACKAGES.items():
            subprocess.run(
                [*pip, "-c", ROOT / "constraints.txt", "--dest", wheels / part, *packages.split()], check=True
            )
            for wheel in [*(wheels / part).iterdir(), download(*COMPILED[part])]:
                with ZipFile(wheel) as packed:
                    packed.extractall(code / part, [name for name in packed.namelist() if not UNUSED.search(name)])
        ours = shutil.ignore_patterns("static", "__pycache__")
        shutil.copytree(ROOT / "visearch", code / "code" / "visearch", ignore=ours)
        for source, target in (("server", "server"), ("remote", "remote"), ("numba_stub", "numba")):
            shutil.copy(HERE / f"{source}.py", code / "code" / f"{target}.py")
        subprocess.run(["node", HERE / "compile.mjs", files / "pyodide", code], check=True)
        for part in PACKAGES:
            with ZipFile(files / f"{part}.zip", "w", ZIP_DEFLATED, compresslevel=9) as packed:
                for path in sorted((code / part).rglob("*")):
                    packed.write(path, path.relative_to(code / part))


def build_library(articles: Iterable[tuple[str, str, str]], folder: Path) -> Library:
    """Kho gồm các bài, bộ tài liệu mẫu và các truy vấn đánh giá, với chỉ mục gộp thành một đoạn."""
    (folder / "runs").mkdir()
    shutil.copy(LUCENE_RUN, folder / "runs" / "lucene.json")
    store = Store(folder / "documents.db")
    store.add_many(articles)
    for topic in read_topics():
        store.add_topic(*topic)
    store.close()
    library = Library(folder)
    for path in sorted(p for p in SAMPLES.iterdir() if p.suffix in loaders.READERS):
        library.add(path.stem, loaders.load(path.name, path.read_bytes()).text, path.name)
    library.compact()
    return library


def write_page(files: Path, total: int) -> None:
    """Trang mở đầu, đặt cạnh thư mục ``files``; ``total`` là số tài liệu có sẵn."""
    page = (HERE / "index.html").read_text(encoding="utf-8")
    page = page.replace("{folder}", files.name).replace("{total}", str(total))
    (files.parent / "index.html").write_text(page, encoding="utf-8")
    shutil.copy(STATIC / "favicon.svg", files.parent)


if __name__ == "__main__":
    main()
