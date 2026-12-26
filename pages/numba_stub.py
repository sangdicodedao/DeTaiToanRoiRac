"""Đứng thay gói Numba trong trình duyệt: hàm có ``@njit`` gọi bản WebAssembly mà ``kernels.py`` đã dịch.

``worker.js`` đưa các bản dịch vào qua ``load`` trước khi mã của ViSearch được nạp. Đối số được ghi vào một khối ô nhớ
8 byte theo đúng thứ tự mà hàm bọc trong ``kernels.py`` đọc. Gặp kiểu đối số chưa dịch thì báo lỗi ngay: chạy tiếp bằng
Python thường vẫn đúng nhưng chậm hàng trăm lần, và sẽ không ai biết vì sao.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from types import SimpleNamespace
from typing import Any

import numpy as np

config = SimpleNamespace()  # visearch.core đặt thư mục đệm của Numba ở đây; trình duyệt không dùng tới

_slots = np.zeros(256, dtype=np.int64)
_block = _slots.ctypes.data
_integers: Any = memoryview(_slots)
_reals: Any = memoryview(_slots.view(np.float64))
_halves: Any = memoryview(_slots.view(np.uint32))  # con trỏ của WebAssembly dài 32 bit

_Version = tuple[Callable[[int], int], str]  # bản dịch, kiểu kết quả
_kernels: dict[str, dict[str, _Version]] = {}  # tên hàm -> kiểu đối số -> bản dịch
_release: Callable[[int], None]


def load(exports: Any, names: Iterable[str], release: Callable[[int], None]) -> None:
    """Nhận các hàm của mô-đun WebAssembly, và hàm ``free`` để trả vùng nhớ của mảng kết quả."""
    global _release
    _release = release
    for name in names:
        function, _, rest = name.partition("(")
        arguments, _, result = rest.partition(")")
        _kernels.setdefault(function, {})[arguments] = getattr(exports, name), result


def njit(function: Callable[..., Any] | None = None, **_: Any) -> Callable[..., Any]:
    if function is None:
        return njit
    name = f"{function.__module__.rpartition('.')[2]}.{function.__name__}"
    versions = _kernels.get(name, {})

    def call(*given: Any) -> Any:
        kinds, place = _write(given)
        found = versions.get(",".join(kinds))
        if found is None:
            wider = _widened(given, kinds, versions)
            if wider is None:
                raise TypeError(f"{name} chưa được dịch cho kiểu ({', '.join(kinds)})")
            return call(*wider)
        run, result = found
        if run(_block):
            raise RuntimeError(f"{name} gặp lỗi khi chạy")
        return _read(result.split("+"), place)

    return call


def _write(given: Iterable[Any]) -> tuple[list[str], int]:
    """Ghi các đối số từ ô 1, vì ô 0 dành cho lời báo lỗi; trả về kiểu của chúng và ô kế tiếp."""
    kinds, place = [], 1
    for value in given:
        if isinstance(value, np.ndarray):
            liable = "" if value.flags.c_contiguous else "rời"  # hàm bọc coi mọi mảng là một khối liền
            kinds.append(f"{value.dtype.str[1:]}{value.ndim}{liable}")
            for number in (value.ctypes.data, *value.shape):
                _integers[place] = number
                place += 1
            continue
        if isinstance(value, bool | np.bool_):
            kinds.append("b")
            _integers[place] = int(value)
        elif isinstance(value, float):
            kinds.append("f")
            _reals[place] = value
        else:
            kinds.append("i")
            _integers[place] = value
        place += 1
    return kinds, place


def _widened(given: Iterable[Any], kinds: list[str], versions: Iterable[str]) -> list[Any] | None:
    """Đổi mảng int32 thành int64 ở những chỗ bản dịch cần int64.

    Số thứ tự do numpy trả về (``flatnonzero``, ``argsort``) dài 32 bit trong trình duyệt nhưng 64 bit trên máy đã dịch.
    """
    for version in versions:
        wanted = version.split(",")
        if len(wanted) != len(kinds):
            continue
        if all(w == k or (w, k) == ("i81", "i41") for w, k in zip(wanted, kinds, strict=True)):
            return [v if w == k else v.astype(np.int64) for v, w, k in zip(given, wanted, kinds, strict=True)]
    return None


class _Memory:
    """Một mảng nằm trong vùng nhớ do bản dịch cấp."""

    def __init__(self, address: int, shape: tuple[int, ...], kind: str) -> None:
        self.__array_interface__ = {"version": 3, "data": (address, False), "shape": shape, "typestr": f"<{kind}"}


def _read(kinds: list[str], place: int) -> Any:
    """Kết quả ghi từ ô ``place``: một giá trị, một bộ giá trị, hoặc None."""
    values: list[Any] = []
    for kind in kinds:
        if kind == "i":
            values.append(_integers[place])
        elif kind == "f":
            values.append(_reals[place])
        elif kind == "b":
            values.append(bool(_integers[place] & 1))
        elif kind != "n":
            # Một mảng của Numba: chủ vùng nhớ, đối tượng Python, số phần tử, cỡ phần tử, địa chỉ, rồi tới các chiều.
            size = int(kind[2:])
            shape = tuple(_integers[place + 4 : place + 4 + size])
            owner, address = _halves[2 * place], _halves[2 * place + 6]
            values.append(np.array(_Memory(address, shape, kind[:2])))
            _release(owner)
            place += 3 + 2 * size
        place += 1
    return tuple(values) if len(values) > 1 else values[0] if values else None
