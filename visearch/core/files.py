"""Ghi tệp sao cho lúc nào trên đĩa cũng có bản cũ hoặc bản mới trọn vẹn."""

from __future__ import annotations

import os
import time
from collections.abc import Callable
from pathlib import Path
from typing import BinaryIO

ATTEMPTS = 20
PAUSE = 0.05  # giây


def write_whole(path: Path, write: Callable[[BinaryIO], object]) -> None:
    """Ghi ra tệp tạm, đẩy xuống đĩa, rồi mới đổi tên thành ``path``.

    Trên Windows, chương trình sao lưu, đồng bộ hay diệt vi rút có thể giữ ``path`` trong chốc lát và phép đổi tên bị
    từ chối, nên phải thử lại vài lần.
    """
    temporary = path.with_name(path.name + ".tmp")
    with open(temporary, "wb") as handle:
        write(handle)
        handle.flush()
        os.fsync(handle.fileno())
    for attempt in range(ATTEMPTS):
        try:
            os.replace(temporary, path)
            return
        except PermissionError:
            if attempt == ATTEMPTS - 1:
                raise
            time.sleep(PAUSE)
