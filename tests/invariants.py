"""Kiểm bất biến vòng lặp trên chính mã nguồn của lõi, ngay trong lúc hàm đang chạy.

Chứng minh trong báo cáo nói về các biến i, j, k ở đầu mỗi vòng lặp. ``watch`` dừng đúng
ở những dòng đó và đưa các biến cục bộ cho hàm kiểm tra, nên chứng minh và mã không thể lệch nhau.
"""

from __future__ import annotations

import inspect
import sys
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from types import CodeType
from typing import Any

_TOOL = 4  # số hiệu công cụ còn trống của sys.monitoring, không đụng tới bộ đo độ phủ


def source(function: Any) -> Any:
    """Hàm Python gốc của một hạt nhân (khi tắt JIT thì hạt nhân chính là hàm gốc)."""
    return getattr(function, "py_func", function)


class Counter:
    def __init__(self) -> None:
        self.count = 0


@contextmanager
def watch(function: Any, line: str, check: Callable[[dict[str, Any]], None]) -> Iterator[Counter]:
    """Gọi ``check(biến cục bộ)`` mỗi lần ``function`` sắp chạy dòng bắt đầu bằng ``line``."""
    code = source(function).__code__
    lines, first = inspect.getsourcelines(code)
    targets = {first + i for i, text in enumerate(lines) if text.strip().startswith(line)}
    assert len(targets) == 1, f"cần đúng một dòng bắt đầu bằng {line!r}"
    counter = Counter()

    def on_line(_: CodeType, number: int) -> None:
        if number in targets:
            counter.count += 1
            check(dict(sys._getframe(1).f_locals))

    monitoring = sys.monitoring
    monitoring.use_tool_id(_TOOL, "bất biến vòng lặp")
    monitoring.register_callback(_TOOL, monitoring.events.LINE, on_line)
    monitoring.set_local_events(_TOOL, code, monitoring.events.LINE)
    try:
        yield counter
    finally:
        monitoring.set_local_events(_TOOL, code, 0)
        monitoring.register_callback(_TOOL, monitoring.events.LINE, None)
        monitoring.free_tool_id(_TOOL)
