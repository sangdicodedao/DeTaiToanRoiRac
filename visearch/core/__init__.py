"""Thư viện lõi của ViSearch: mọi thuật toán trong mục T1-T6 của đề tài đều tự cài đặt ở đây."""

from __future__ import annotations

import hashlib
import os
import shutil
from pathlib import Path

import numba


def _use_versioned_cache() -> None:
    """Đặt thư mục đệm mã máy của Numba theo mã băm của toàn bộ mã nguồn lõi.

    Mặc định Numba chỉ nhìn ngày sửa của tệp chứa hàm, không nhìn tệp chứa hàm được gọi: sửa
    ``bits.py`` thì ``elias_fano.py`` vẫn chạy mã máy cũ. Gắn mã băm vào đường dẫn thì mọi sửa
    đổi trong lõi đều buộc biên dịch lại.
    """
    folder = Path(__file__).parent
    digest = hashlib.sha256()
    for source in sorted(folder.glob("*.py")):
        digest.update(source.read_bytes())
    parent = _unlimited(Path(os.environ.get("NUMBA_CACHE_DIR") or folder / "__pycache__"))
    current = parent / f"visearch-{digest.hexdigest()[:16]}"
    if not current.exists():
        for stale in set(parent.glob("visearch-*")) - {current}:
            shutil.rmtree(stale, ignore_errors=True)
    numba.config.CACHE_DIR = str(current)  # type: ignore[attr-defined]


def _unlimited(folder: Path) -> Path:
    """Đường dẫn tuyệt đối không bị Windows giới hạn ở 260 ký tự.

    Numba đặt tên tệp đệm dài tới 158 ký tự, nên dự án nằm trong vài thư mục lồng nhau là đủ vượt giới hạn.
    """
    path = str(folder.resolve())
    if os.name != "nt" or path.startswith("\\\\?\\"):
        return Path(path)
    return Path("\\\\?\\UNC" + path[1:] if path.startswith("\\\\") else "\\\\?\\" + path)


def has_machine_code() -> bool:
    """Bản mã nguồn này đã từng được biên dịch trên máy này chưa; chưa thì lần chạy tới phải chờ."""
    return any(Path(getattr(numba.config, "CACHE_DIR")).rglob("*.nbi"))  # noqa: B009


_use_versioned_cache()
