"""Kiểm thử đột biến (R3): làm sai từng chỗ nhỏ trong lõi rồi xem bộ kiểm thử có phát hiện không.

    python experiments/mutation.py                      # các mô-đun mặc định
    python experiments/mutation.py setops optimizer     # chỉ những mô-đun này

Mỗi đột biến sửa đúng một chỗ (đổi phép so sánh, phép tính, hằng số, bỏ phép phủ định, bỏ một lệnh...)
trên một bản sao tạm, rồi chạy ``tests/test_<mô-đun>.py`` khi tắt JIT. Kiểm thử trượt hoặc chạy quá
giờ thì đột biến bị "diệt". Kết quả ghi vào ``experiments/results/mutation.json``; đột biến sống sót
được liệt kê để người đọc tự đánh giá là thiếu kiểm thử hay là đột biến tương đương.
"""

from __future__ import annotations

import argparse
import ast
import copy
import json
import os
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Iterable, Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
from functools import partial
from pathlib import Path
from queue import SimpleQueue
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
CORE = Path("visearch/core")
DEFAULT_MODULES = ("setops", "optimizer", "fuzzy", "elias_fano", "ranking", "snippet", "textproc", "fm_index")
SLOWDOWN = 6  # chạy lâu hơn mã gốc từng này lần thì coi như lặp vô hạn, cũng là bị phát hiện

COMPARISONS = {
    ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE, ast.GtE: ast.Gt, ast.Eq: ast.NotEq,
    ast.NotEq: ast.Eq, ast.In: ast.NotIn, ast.NotIn: ast.In, ast.Is: ast.IsNot, ast.IsNot: ast.Is,
}  # fmt: skip
OPERATORS = {
    ast.Add: ast.Sub, ast.Sub: ast.Add, ast.Mult: ast.Add, ast.Div: ast.Mult, ast.FloorDiv: ast.Mult,
    ast.Mod: ast.Mult, ast.LShift: ast.RShift, ast.RShift: ast.LShift, ast.BitAnd: ast.BitOr,
    ast.BitOr: ast.BitAnd,
}  # fmt: skip


@dataclass(frozen=True)
class Mutant:
    line: int
    before: str
    after: str
    source: str


@dataclass(frozen=True)
class Verdict:
    line: int
    before: str
    after: str
    outcome: str  # "diệt", "quá giờ" hoặc "sống"


def variants(node: ast.AST) -> Iterator[ast.AST | None]:
    """Các bản đột biến của một nút; None nghĩa là bỏ hẳn lệnh này."""
    changed = copy.deepcopy(node)
    match changed:
        case ast.Compare():
            for i, operator in enumerate(changed.ops):
                changed.ops[i] = COMPARISONS[type(operator)]()
                yield changed
                changed.ops[i] = operator
        case ast.BinOp() if type(changed.op) in OPERATORS:
            changed.op = OPERATORS[type(changed.op)]()
            yield changed
        case ast.AugAssign():
            yield None
            if type(changed.op) in OPERATORS:
                changed.op = OPERATORS[type(changed.op)]()
                yield changed
        case ast.BoolOp():
            changed.op = ast.Or() if isinstance(changed.op, ast.And) else ast.And()
            yield changed
        case ast.UnaryOp():
            yield changed.operand
        case ast.Constant(value=bool()):
            changed.value = not changed.value
            yield changed
        case ast.Constant(value=int() | float() as value):
            changed.value = value + 1
            yield changed
        case ast.Break():
            yield ast.Continue()
        case ast.Continue():
            yield ast.Break()
        case ast.Expr(value=ast.Call()):
            yield None


def mutable_nodes(tree: ast.AST) -> Iterator[ast.AST]:
    """Mọi nút trong thân hàm, trừ kiểu, decorator và lệnh ``raise`` (chỉ có thông báo lỗi)."""
    match tree:
        case ast.FunctionDef():
            children: Iterable[ast.AST] = [*tree.args.defaults, *tree.body]
        case ast.ClassDef():
            children = tree.body
        case ast.AnnAssign():
            children = [tree.value] if tree.value else []
        case _:
            children = ast.iter_child_nodes(tree)
    for child in children:
        if not isinstance(child, (ast.Raise, ast.Import, ast.ImportFrom)):
            yield child
            yield from mutable_nodes(child)


def mutants(source: str) -> list[Mutant]:
    data = source.encode()
    starts = [0]
    for line in data.splitlines(keepends=True):
        starts.append(starts[-1] + len(line))
    found = []
    for node in mutable_nodes(ast.parse(source)):
        if not isinstance(node, (ast.expr, ast.stmt)):
            continue
        assert node.end_lineno is not None and node.end_col_offset is not None
        begin = starts[node.lineno - 1] + node.col_offset
        end = starts[node.end_lineno - 1] + node.end_col_offset
        for changed in variants(node):
            after = "pass" if changed is None else ast.unparse(changed)
            if isinstance(node, ast.expr):
                after = f"({after})"
            text = (data[:begin] + after.encode() + data[end:]).decode()
            found.append(Mutant(node.lineno, data[begin:end].decode(), after, text))
    return found


def outcome_of(mutant: Mutant, module: str, copies: SimpleQueue[Path], limit: float) -> Verdict:
    folder = copies.get()
    target = folder / CORE / f"{module}.py"
    original = target.read_text(encoding="utf-8")
    environment = os.environ | {
        "NUMBA_DISABLE_JIT": "1",
        "HYPOTHESIS_PROFILE": "mutation",
        "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
    }
    command = [sys.executable, "-B", "-X", "utf8", "-m", "pytest", "-x", "-q", "-p", "no:cacheprovider"]
    try:
        target.write_text(mutant.source, encoding="utf-8")
        run = subprocess.run(
            [*command, f"tests/test_{module}.py"], cwd=folder, env=environment, timeout=limit, capture_output=True
        )
        outcome = "sống" if run.returncode == 0 else "diệt"
    except subprocess.TimeoutExpired:
        outcome = "quá giờ"
    finally:
        target.write_text(original, encoding="utf-8")
        copies.put(folder)
    return Verdict(mutant.line, mutant.before, mutant.after, outcome)


def main() -> None:
    parser = argparse.ArgumentParser(description="Kiểm thử đột biến cho lõi ViSearch.")
    parser.add_argument("modules", nargs="*", default=DEFAULT_MODULES, metavar="mô-đun")
    parser.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) // 2))
    parser.add_argument("--out", type=Path, default=ROOT / "experiments/results/mutation.json")
    args = parser.parse_args()

    report = json.loads(args.out.read_text(encoding="utf-8")) if args.out.exists() else {}
    with tempfile.TemporaryDirectory() as temporary, ThreadPoolExecutor(args.jobs) as pool:
        copies: SimpleQueue[Path] = SimpleQueue()
        for i in range(args.jobs):
            folder = Path(temporary) / str(i)
            for name in ("visearch", "tests"):
                shutil.copytree(ROOT / name, folder / name, ignore=shutil.ignore_patterns("__pycache__"))
            shutil.copy(ROOT / "pyproject.toml", folder)
            copies.put(folder)
        for module in args.modules:
            source = (ROOT / CORE / f"{module}.py").read_text(encoding="utf-8")
            # Chạy mã gốc trên mọi bản sao cùng lúc: vừa kiểm tra là đạt, vừa đo thời gian khi máy bận.
            started = perf_counter()
            unchanged = [Mutant(0, "", "", source)] * args.jobs
            check = partial(outcome_of, module=module, copies=copies, limit=600)
            if any(v.outcome != "sống" for v in pool.map(check, unchanged)):
                sys.exit(f"tests/test_{module}.py đã trượt ngay trên mã gốc")
            limit = SLOWDOWN * (perf_counter() - started)
            check = partial(outcome_of, module=module, copies=copies, limit=limit)
            verdicts = list(pool.map(check, mutants(source)))
            alive = [asdict(v) for v in verdicts if v.outcome == "sống"]
            report[module] = {
                "mutants": len(verdicts),
                "killed": len(verdicts) - len(alive),
                "score": round(1 - len(alive) / len(verdicts), 4),
                "survivors": alive,
                "timeouts": [asdict(v) for v in verdicts if v.outcome == "quá giờ"],
            }
            print(f"{module}: diệt {len(verdicts) - len(alive)}/{len(verdicts)} đột biến", flush=True)
            for v in alive:
                print(f"  dòng {v['line']}: {v['before']!r} thành {v['after']!r}", flush=True)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
