"""R3: số ca kiểm thử và độ phủ nhánh của lõi.

    python experiments/run_tests.py

Toàn bộ kiểm thử được chạy hai lần: một lần với mã máy như khi sử dụng, một lần tắt biên dịch để bộ đo độ phủ
đếm được từng dòng và từng nhánh của lõi. Lượt nào có ca trượt thì dừng và không ghi kết quả.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from time import perf_counter
from typing import Any
from xml.etree import ElementTree

from common import ROOT, save

COMPILE = "from visearch.core.engine import compile_kernels; compile_kernels()"
# Một tiến trình mỗi nhân thật, để các ca có giới hạn thời gian không chen nhau.
JOBS = max(1, (os.cpu_count() or 2) // 2)


def pytest(*options: str, **settings: str) -> dict[str, Any]:
    """Chạy cả bộ kiểm thử trên nhiều tiến trình; trả về số ca đạt, số ca bỏ qua, số luồng thao tác đã chạy trong
    trình duyệt và thời gian.
    """
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "report.xml"
        command = [sys.executable, "-X", "utf8", "-m", "pytest", "-q", "-n", str(JOBS), f"--junitxml={path}", *options]
        started = perf_counter()
        done = subprocess.run(command, cwd=ROOT, env=os.environ | settings)
        if done.returncode:
            raise SystemExit("Có ca kiểm thử trượt.")
        suites = list(ElementTree.parse(path).getroot().iter("testsuite"))
    cases = [case for suite in suites for case in suite.iter("testcase")]
    done_cases = [case.get("name", "") for case in cases if case.find("skipped") is None]
    return {
        "passed": len(done_cases),
        "skipped": len(cases) - len(done_cases),
        "browser_flows": sum(name.startswith("test_scenario[") for name in done_cases),
        "seconds": round(perf_counter() - started, 1),
    }


def main() -> None:
    # Biên dịch trước một lần, nếu không mọi tiến trình đều tự biên dịch lại cùng một thứ.
    subprocess.run([sys.executable, "-X", "utf8", "-c", COMPILE], cwd=ROOT, check=True)
    compiled = pytest()
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "coverage.json"
        interpreted = pytest(
            "--cov=visearch.core", "--cov-report=", f"--cov-report=json:{path}",
            NUMBA_DISABLE_JIT="1", COVERAGE_FILE=str(Path(folder) / "coverage.db"),
        )  # fmt: skip
        measured = json.loads(path.read_text(encoding="utf-8"))
    modules = {}
    for name, row in sorted(measured["files"].items()):
        counts = row["summary"]
        if counts["num_branches"]:
            modules[Path(name).stem] = {"covered": counts["covered_branches"], "branches": counts["num_branches"]}
    total = measured["totals"]
    branches = {"covered": total["covered_branches"], "branches": total["num_branches"]}
    print(f"  {compiled['passed']} ca đạt trong {compiled['seconds']} s; "
          f"phủ {branches['covered']}/{branches['branches']} nhánh của lõi")  # fmt: skip
    save("tests", {"compiled": compiled, "interpreted": interpreted, "core_branches": branches, "modules": modules})


if __name__ == "__main__":
    main()
