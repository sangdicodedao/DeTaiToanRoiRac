"""Phần Python của bản trực tuyến: ứng dụng ViSearch chạy ngay trong trình duyệt của người xem, không cần máy chủ.

``worker.js`` mở Python trong một luồng riêng của trình duyệt, gọi ``start`` rồi chuyển từng yêu cầu của giao diện cho
hàm nhận được. Trình duyệt không có Numba và không cho Python mở luồng, nên ``_adapt`` thay vài chỗ trước khi nạp phần
còn lại. ``tests/test_pages.py`` kiểm tra rằng bản này trả lời giống hệt bản cài trên máy.
"""

from __future__ import annotations

import asyncio
import pickle
import sys
from collections.abc import Awaitable, Buffer, Callable, MutableMapping
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from visearch.service.library import Library

Headers = list[tuple[str, str]]
Request = tuple[str, str, Headers, Buffer]  # phương thức, địa chỉ, tiêu đề, nội dung
Reply = tuple[int, Headers, bytes]
Message = MutableMapping[str, Any]  # một tin của giao thức ASGI

TREES = "trees.pickle"


def save_trees(library: Library, folder: Path) -> None:
    """Cất hai cây BK của phần chịu lỗi gõ vào kho: dựng lại chúng trong trình duyệt mất hơn một phút."""
    fuzzy = library.engine.fuzzy
    (folder / TREES).write_bytes(pickle.dumps((fuzzy.exact, fuzzy.folded)))


def start(folder: str) -> Callable[[Request], Awaitable[Reply]]:
    """Mở kho trong ``folder`` và trả về hàm trả lời một yêu cầu HTTP."""
    _adapt()
    from fastapi import HTTPException

    from visearch.service import app as service

    service.STATIC.mkdir(exist_ok=True)  # giao diện nằm ngoài Python, ứng dụng chỉ đòi có thư mục này
    app = service.create_app(Path(folder))
    library = app.state.library
    library.engine.fuzzy.exact, library.engine.fuzzy.folded = pickle.loads(Path(folder, TREES).read_bytes())
    library.warm_up()

    def refuse() -> None:
        message = "Gộp cả kho cần mã máy, thứ mà trình duyệt không chạy được. Hãy dùng bản cài trên máy."
        raise HTTPException(501, message)

    vars(library).update(compact=refuse)  # để nguyên thì mọi việc khác phải đứng chờ 40 giây

    async def answer(request: Request) -> Reply:
        """Đưa yêu cầu thẳng vào ứng dụng theo giao thức ASGI."""
        method, target, headers, body = request
        path, _, query = target.partition("?")
        given = [(b"host", b"localhost"), *((name.encode(), value.encode()) for name, value in headers)]
        scope = {"type": "http", "method": method, "path": path, "query_string": query.encode(), "headers": given}
        incoming: list[Message] = [{"type": "http.request", "body": bytes(body)}]  # JavaScript đưa sang memoryview
        sent: list[Message] = []

        async def receive() -> Message:
            return incoming.pop() if incoming else await asyncio.Future()  # người xem không ngắt kết nối giữa chừng

        async def send(message: Message) -> None:
            sent.append(message)

        try:
            await app(scope, receive, send)
        except Exception:
            if not sent:  # có lỗi lạ thì ứng dụng ghi nhật ký, trả lời mã 500 rồi mới ném lại
                raise
        first, *rest = sent
        made = [(name.decode(), value.decode()) for name, value in first["headers"]]
        return first["status"], made, b"".join(part.get("body", b"") for part in rest)

    return answer


def _adapt() -> None:
    numba = ModuleType("numba")
    vars(numba).update(config=SimpleNamespace(), njit=lambda function=None, **_: function or (lambda inner: inner))
    sys.modules["numba"] = numba

    from visearch.core import bits

    vars(bits).update(popcount64=popcount64, ctz64=ctz64, select64=select64, read_bits=read_bits)

    import anyio.to_thread
    from pypdf.errors import DependencyError

    from visearch.core import engine
    from visearch.service import loaders

    async def run_here(function: Callable[..., Any], *args: Any, **_: Any) -> Any:
        return function(*args)

    vars(anyio.to_thread).update(run_sync=run_here)
    vars(engine).update(compile_kernels=lambda: None)  # không có mã máy thì không có gì để biên dịch trước
    kind, read, no_text = loaders.READERS[".pdf"]

    def read_pdf(data: bytes) -> loaders.Loaded:
        try:
            return read(data)
        except DependencyError:  # gói giải mã nặng 2,4 MB, không đáng bắt mọi người xem phải tải
            message = "Bản trực tuyến không mở được PDF mã hóa AES. Hãy dùng bản cài trên máy."
            raise loaders.LoadError(message) from None

    loaders.READERS[".pdf"] = (kind, read_pdf, no_text)


# ---- bốn phép toán bit ----------------------------------------------------------------------------------------
# Bản trong visearch/core/bits.py viết cho mã máy. Khi chỉ có Python thường, chúng chiếm quá nửa thời gian tìm kiếm;
# số nguyên của Python làm cùng việc đó nhanh hơn nhiều lần.


def popcount64(x: int) -> int:
    return int(x).bit_count()


def ctz64(x: int) -> int:
    x = int(x)
    return (x & -x).bit_length() - 1


def select64(x: int, r: int) -> int:
    x = int(x)
    for _ in range(r):
        x &= x - 1  # bỏ bit 1 thấp nhất
    return ctz64(x)


def read_bits(words: Any, pos: int, width: int) -> int:
    pos, width = int(pos), int(width)
    pair = int(words[pos >> 6]) | int(words[(pos >> 6) + 1]) << 64
    return pair >> (pos & 63) & (1 << width) - 1
