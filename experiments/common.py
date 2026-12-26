"""Phần dùng chung của các thí nghiệm: đường dẫn, thống kê, cấu hình máy, ghi kết quả."""

from __future__ import annotations

import argparse
import gc
import hashlib
import importlib.metadata
import json
import platform
import subprocess
import sys
import tempfile
import urllib.request
from collections.abc import Callable, Iterable, Iterator, Sequence
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from time import perf_counter
from typing import TYPE_CHECKING, Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

if TYPE_CHECKING:
    from visearch.core.engine import SearchEngine

CORPUS = ROOT / "data" / "viwiki"
RESULTS = ROOT / "experiments" / "results"
QUERIES = ROOT / "experiments" / "queries"
SEED = 2026


def fetch(url: str, sha256: str, path: Path) -> Path:
    """Tải một tệp nếu chưa có, rồi đối chiếu mã băm để biết đó đúng là bản đã dùng trong báo cáo."""
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        partial = path.with_suffix(".part")
        print(f"Đang tải {url}")
        urllib.request.urlretrieve(url, partial)
        partial.replace(path)
    with open(path, "rb") as file:
        if hashlib.file_digest(file, "sha256").hexdigest() != sha256:
            sys.exit(f"Tệp {path} không khớp mã băm; hãy xóa và chạy lại.")
    return path


def open_engine(folder: Path = CORPUS) -> SearchEngine:
    """Bộ tìm kiếm trên chỉ mục đã lưu; chỉ đọc nên chạy được cả khi máy chủ đang mở kho."""
    # Nạp lõi ở đây chứ không ở đầu tệp: run_speedup.py phải đổi cờ biên dịch trước khi lõi được nạp.
    from visearch.core.engine import SearchEngine
    from visearch.core.index import Index

    return SearchEngine(Index.load(folder / "index"), Index.load(folder / "titles"))


def summary(values: Iterable[float]) -> dict[str, float]:
    """Trung vị, tứ phân vị, p95 và lớn nhất (R8)."""
    data = np.asarray(list(values), dtype=np.float64)
    q1, median, q3, p95 = np.percentile(data, [25, 50, 75, 95])
    named = {"median": median, "q1": q1, "q3": q3, "p95": p95, "max": data.max(), "mean": data.mean()}
    return {"n": int(data.size), **{name: float(f"{value:.5g}") for name, value in named.items()}}


@contextmanager
def quiet() -> Iterator[None]:
    """Tạm tắt bộ dọn rác của Python để nó không chen vào giữa phép đo."""
    gc.collect()
    gc.disable()
    try:
        yield
    finally:
        gc.enable()


def millis(function: Callable[[], object], repeat: int = 9, target: float = 0.5) -> dict[str, float]:
    """Thời gian một lần gọi, mili giây. Việc quá ngắn được gọi nhiều lần trong mỗi lượt đo."""
    function()
    started = perf_counter()
    function()
    calls = max(1, int(target / 1000 / max(perf_counter() - started, 1e-7)))
    samples = []
    with quiet():
        for _ in range(repeat):
            started = perf_counter()
            for _ in range(calls):
                function()
            samples.append((perf_counter() - started) * 1000 / calls)
    return summary(samples)


def per_query(
    run: Callable[[Any], float], queries: Sequence[Any], repeat: int, reset: Callable[[], None]
) -> list[float]:
    """Trung vị theo từng truy vấn của ``repeat`` lượt chạy qua cả bộ.

    ``reset`` xóa bộ đệm trước từng truy vấn, để không truy vấn nào hưởng phần truy vấn trước đã tính.
    """
    passes = np.empty((repeat, len(queries)))
    with quiet():
        for times in passes:
            for i, query in enumerate(queries):
                reset()
                times[i] = run(query)
    return np.median(passes, axis=0).tolist()


def machine() -> dict[str, Any]:
    if sys.platform == "win32":
        ask = "(Get-CimInstance Win32_Processor).Name; (Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory"
        cpu, memory = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ask], capture_output=True, text=True, check=True
        ).stdout.split("\n")[:2]
    else:
        info = Path("/proc/cpuinfo").read_text().splitlines()
        cpu = next((line.split(":")[1] for line in info if line.startswith("model name")), platform.processor())
        memory = str(int(Path("/proc/meminfo").read_text().split()[1]) * 1024)
    packages = ("numpy", "numba", "llvmlite", "pyroaring")
    return {
        "cpu": cpu.strip(),
        "ram_gb": round(int(memory) / 2**30, 1),
        "os": platform.platform(),
        "python": platform.python_version(),
        **{name: importlib.metadata.version(name) for name in packages},
    }


def save(name: str, data: dict[str, Any]) -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    report = {"measured_at": datetime.now().isoformat(timespec="minutes"), "machine": machine(), **data}
    path = RESULTS / f"{name}.json"
    path.write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"Đã ghi {path.relative_to(ROOT)}")


def load(name: str) -> Any:
    return json.loads((RESULTS / f"{name}.json").read_text(encoding="utf-8"))


def add_lucene_options(parser: argparse.ArgumentParser, required: bool = True) -> None:
    """Hai đường dẫn cần để gọi Lucene; cách dựng chúng nằm ở đầu tệp lucene_baseline.py."""
    parser.add_argument("--lucene-python", type=Path, required=required, help="python của môi trường có Pyserini")
    parser.add_argument("--lucene-index", type=Path, required=required, help="thư mục chỉ mục Lucene")


def ask_lucene(options: argparse.Namespace, queries: Sequence[Sequence[str]], k: int, repeat: int) -> dict[str, Any]:
    """Chạy các truy vấn (mỗi truy vấn là một dãy âm tiết) trên Lucene; trả về báo cáo của lucene_baseline.py."""
    with tempfile.TemporaryDirectory() as folder:
        asked, answered = Path(folder) / "queries.json", Path(folder) / "lucene.json"
        rows = [{"id": number, "terms": list(words)} for number, words in enumerate(queries, 1)]
        asked.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
        command = [
            str(options.lucene_python), "-X", "utf8", str(ROOT / "experiments" / "lucene_baseline.py"), "search",
            "--index", str(options.lucene_index), "--queries", str(asked), "--out", str(answered),
            "-k", str(k), "--repeat", str(repeat),
        ]  # fmt: skip
        done = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if done.returncode:
            raise SystemExit(f"Lucene báo lỗi:\n{done.stderr[-2000:]}")
        return dict(json.loads(answered.read_text(encoding="utf-8")))
