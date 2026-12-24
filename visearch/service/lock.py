"""Khóa độc quyền một thư mục kho, để hai tiến trình không cùng ghi đè chỉ mục của nhau."""

from __future__ import annotations

import sys
from pathlib import Path


class LibraryInUse(RuntimeError):
    """Kho đang được một tiến trình khác mở; thông điệp dành cho người dùng."""


class FolderLock:
    """Khóa nằm ở hệ điều hành, gắn với một tệp đang mở: tiến trình tắt kiểu gì khóa cũng tự nhả."""

    def __init__(self, folder: Path) -> None:
        folder.mkdir(parents=True, exist_ok=True)
        self._handle = open(folder / "visearch.lock", "wb")  # noqa: SIM115, tệp mở suốt thời gian giữ khóa
        try:
            _lock(self._handle.fileno())
        except OSError:
            self._handle.close()
            raise LibraryInUse(
                "Kho này đang được mở ở một cửa sổ ViSearch khác. Hãy dùng cửa sổ đó, hoặc tắt nó rồi mở lại."
            ) from None

    def release(self) -> None:
        self._handle.close()


if sys.platform == "win32":
    import msvcrt

    def _lock(descriptor: int) -> None:
        """Khóa byte đầu tiên; khóa được phép nằm ngoài độ dài tệp."""
        msvcrt.locking(descriptor, msvcrt.LK_NBLCK, 1)

else:
    import fcntl

    def _lock(descriptor: int) -> None:
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
