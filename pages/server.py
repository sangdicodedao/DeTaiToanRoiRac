"""Phần Python của bản trực tuyến: ứng dụng ViSearch chạy ngay trong trình duyệt của người xem, không cần máy chủ.

``worker.js`` mở Python trong một luồng riêng của trình duyệt, gọi ``start`` rồi chuyển từng yêu cầu của giao diện cho
hàm nhận được. ``tests/test_pages.py`` kiểm tra rằng bản này trả lời giống hệt bản cài trên máy.
"""

from __future__ import annotations

import asyncio
import importlib
import io
import sys
from collections.abc import Awaitable, Buffer, Callable, MutableMapping, Sequence
from contextvars import ContextVar
from functools import partial
from importlib.machinery import ModuleSpec, PathFinder
from pathlib import Path
from typing import Any
from zipfile import ZipFile

import anyio.to_thread
from fastapi import Request
from fastapi.responses import JSONResponse
from remote import Loader, RemoteLibrary, Source, Unreachable

from visearch.service import app as service
from visearch.service import library as library_module

Headers = list[tuple[str, str]]
Asked = tuple[str, str, Headers, Buffer]  # phương thức, địa chỉ, tiêu đề, nội dung
Reply = tuple[int, Headers, bytes]
Message = MutableMapping[str, Any]  # một tin của giao thức ASGI

PACKAGES = {"docx": "word.zip", "lxml": "word.zip", "pypdf": "pdf.zip"}  # gói đọc tệp chỉ được tải khi có tệp cần đọc
SUGGESTIONS = ("/api/suggest", "/api/titles")  # những câu trả lời nhường cho kết quả tìm kiếm ra trước
GRACE_SECONDS = 0.3  # kho vừa mở thì chờ xem người dùng có gõ sẵn truy vấn nào không rồi mới tải phần còn lại
RETRY_SECONDS = 5.0

_asked: ContextVar[tuple[str, str]] = ContextVar("asked")  # phương thức và đường dẫn của yêu cầu đang xử lý


class Files:
    """Nguồn dữ liệu do ``worker.js`` cung cấp: mỗi lần tải cho ra các byte, hoặc một câu nói vì sao không tải được."""

    def __init__(self, worker: Any) -> None:
        self._worker = worker

    def read(self, name: str, start: int, stop: int | None) -> bytes:
        return self._received(self._worker.read(name, start, stop))

    async def fetch(self, name: str, start: int, stop: int | None) -> bytes:
        return self._received(await self._worker.download(name, start, stop))

    @staticmethod
    def _received(answer: Any) -> bytes:
        if isinstance(answer, str):
            raise Unreachable(answer)
        data: bytes = answer.to_bytes()
        return data


async def start(source: Source, folder: str) -> Callable[[Asked], Awaitable[Reply]]:
    """Mở kho và trả về hàm trả lời một yêu cầu HTTP; tài liệu của người dùng nằm trong ``folder``."""
    loader = Loader(source)
    _adapt(loader)
    base, titles = await asyncio.gather(source.fetch("base.npz", 0, None), source.fetch("titles.idx", 0, None))
    library = RemoteLibrary(Path(folder), loader, base, titles)
    app = service.create_app(library)

    @app.exception_handler(Unreachable)
    async def unreachable(_: Request, error: Unreachable) -> JSONResponse:
        return JSONResponse({"message": str(error)}, 503)

    async def prepare() -> None:
        """Tải nốt từ điển, hai cây BK và danh sách tên bài, trong lúc người dùng đã tìm được."""
        pause = GRACE_SECONDS
        while not library.ready.is_set():
            await asyncio.sleep(pause)
            try:
                await loader.run(library.warm_up, patient=True)
                await loader.run(partial(library.store.complete_title, "a", 1), patient=True)
            except Unreachable:
                pause = RETRY_SECONDS

    app.state.preparing = asyncio.ensure_future(prepare())

    async def answer(asked: Asked) -> Reply:
        """Đưa yêu cầu thẳng vào ứng dụng theo giao thức ASGI."""
        method, target, headers, body = asked
        path, _, query = target.partition("?")
        _asked.set((method, path))
        if path == "/api/suggest":  # cần cây BK, mà chưa có cây thì ứng dụng trả lời là không có gợi ý nào
            await asyncio.wait([app.state.preparing])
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


def _adapt(loader: Loader) -> None:
    """Thay những chỗ mà trình duyệt không làm được như máy thường."""

    async def run_here(function: Callable[..., Any], *args: Any, **_: Any) -> Any:
        """Python trong trình duyệt không mở được luồng: phép đọc chạy theo cách của ``Loader``, lệnh ghi chạy thẳng."""
        work, (method, path) = partial(function, *args), _asked.get()
        return await loader.run(work, patient=path in SUGGESTIONS) if method == "GET" else work()

    vars(anyio.to_thread).update(run_sync=run_here)
    vars(library_module).update(compile_kernels=lambda: None)  # các hạt nhân đã được dịch sẵn
    service.STATIC.mkdir(exist_ok=True)  # giao diện nằm ngoài Python, ứng dụng chỉ đòi có thư mục này
    sys.meta_path.append(_OnDemand(loader))


class _OnDemand:
    """Tải gói thư viện vào lúc mã của ViSearch cần nhập nó mà Python không tìm thấy."""

    def __init__(self, loader: Loader) -> None:
        self._loader = loader

    def find_spec(self, name: str, path: Sequence[str] | None, _: object = None) -> ModuleSpec | None:
        if name not in PACKAGES:
            return None
        self._loader.file(PACKAGES[name], self._unpack)
        importlib.invalidate_caches()
        return PathFinder.find_spec(name, path)

    @staticmethod
    def _unpack(data: bytes) -> None:
        with ZipFile(io.BytesIO(data)) as archive:
            archive.extractall(Path(__file__).parent)
