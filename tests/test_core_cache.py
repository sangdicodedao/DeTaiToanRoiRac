"""Bộ đệm mã máy đi theo mã nguồn: sửa lõi thì không bao giờ chạy phải mã máy cũ."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import numba
import pytest

import visearch.core as core

from .conftest import JIT_ENABLED


def cache_folder() -> Path:
    return Path(getattr(numba.config, "CACHE_DIR"))  # noqa: B009 (numba tạo biến này lúc chạy)


def test_cache_folder_follows_the_source(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(numba.config, "CACHE_DIR", "")
    monkeypatch.setenv("NUMBA_CACHE_DIR", str(tmp_path))
    source = tmp_path / "nguồn"
    source.mkdir()
    (source / "a.py").write_text("x = 1", encoding="utf-8")
    monkeypatch.setattr(core, "__file__", str(source / "__init__.py"))

    core._use_versioned_cache()
    first = cache_folder()
    assert not core.has_machine_code()
    first.mkdir()
    (first / "a.nbi").touch()
    core._use_versioned_cache()
    assert cache_folder() == first
    assert core.has_machine_code()

    (source / "a.py").write_text("x = 2", encoding="utf-8")
    core._use_versioned_cache()
    assert cache_folder() != first
    assert not first.exists(), "bộ đệm của bản mã cũ phải được dọn"
    assert not core.has_machine_code()


@pytest.mark.skipif(not JIT_ENABLED, reason="cần Numba biên dịch thật")
def test_the_project_may_sit_deep_inside_nested_folders(tmp_path: Path) -> None:
    """Windows mặc định chỉ cho đường dẫn 260 ký tự, mà riêng tên tệp đệm của Numba đã dài hơn 100."""
    deep = tmp_path.joinpath(*["thư mục giải nén"] * 14)
    script = """
import numpy as np
from visearch.core.setops import union_merge
a = np.arange(3, dtype=np.int32)
print(union_merge(a, a))
"""
    done = subprocess.run(
        [sys.executable, "-X", "utf8", "-c", script],
        env=os.environ | {"NUMBA_CACHE_DIR": str(deep)},
        cwd=Path(__file__).parents[1],
        capture_output=True,
        encoding="utf-8",
    )
    assert done.stdout == "[0 1 2]\n", done.stderr
    kept = [path for path in core._unlimited(deep).rglob("*.nbi")]
    assert kept and all(len(str(path)) > 260 for path in kept)
