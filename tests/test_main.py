"""R7: chạy bằng một lệnh, và mỗi trục trặc khi khởi động được nói bằng một câu."""

from __future__ import annotations

import errno
import io
import logging
import runpy
import signal
import socket
import sqlite3
import subprocess
import sys
import webbrowser
from collections.abc import Iterator
from pathlib import Path
from queue import Queue
from typing import Any
from unittest.mock import MagicMock, call
from urllib.request import urlopen

import pytest
import uvicorn
from fastapi.testclient import TestClient

from visearch import __main__ as program
from visearch.service import store
from visearch.service.library import LibraryInUse

ROOT = Path(program.__file__).parents[1]


@pytest.fixture
def started(monkeypatch: pytest.MonkeyPatch) -> Iterator[dict[str, Any]]:
    """Thay máy chủ và trình duyệt bằng bản ghi lại những gì được yêu cầu."""
    calls: dict[str, Any] = {"browser": Queue()}

    def serve(server: uvicorn.Server, sockets: list[socket.socket] | None = None) -> None:
        calls.update(app=server.config.app, sockets=sockets)

    monkeypatch.setattr(uvicorn.Server, "run", serve)
    monkeypatch.setattr(webbrowser, "open", calls["browser"].put)
    yield calls
    if "app" in calls:
        calls["app"].state.library.close()


def run(monkeypatch: pytest.MonkeyPatch, *arguments: str) -> int | str:
    monkeypatch.setattr(sys, "argv", ["visearch", *arguments])
    return program.main()


@pytest.mark.parametrize(
    ("arguments", "listen", "address"),
    [
        ([], ("127.0.0.1", 8000), "http://127.0.0.1:8000"),
        (["--host", "0.0.0.0", "--port", "9000"], ("0.0.0.0", 9000), "http://127.0.0.1:9000"),
        (["--host", "192.0.2.1"], ("192.0.2.1", 8000), "http://192.0.2.1:8000"),
        (["--host", "::"], ("::", 8000), "http://[::1]:8000"),
    ],
)
def test_the_address_shown_can_be_opened(
    started: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    tmp_path: Path,
    arguments: list[str],
    listen: tuple[str, int],
    address: str,
) -> None:
    listener = MagicMock(**{"getsockname.return_value": listen})
    create_server = MagicMock(return_value=listener)
    monkeypatch.setattr(socket, "create_server", create_server)
    monkeypatch.setenv("VISEARCH_DATA", str(tmp_path / "kho"))
    caplog.set_level(logging.INFO)
    assert run(monkeypatch, *arguments) == 0
    family = socket.AF_INET6 if ":" in listen[0] else socket.AF_INET
    assert create_server.call_args == call(listen, family=family)
    assert started["sockets"] == [listener]
    assert started["browser"].get(timeout=30) == address
    assert address in caplog.text
    assert TestClient(started["app"], base_url=address).get("/api/topics").status_code == 200
    assert (tmp_path / "kho" / "documents.db").exists()


def test_options(started: dict[str, Any], monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    assert run(monkeypatch, "--data", str(tmp_path), "--port", "0", "--no-browser", "--allow-host", "May-Chu") == 0
    assert started["browser"].empty()
    for host, status in {"may-chu": 200, "localhost": 200, "127.0.0.1": 200, "may-khac": 400}.items():
        assert TestClient(started["app"], base_url=f"http://{host}").get("/api/topics").status_code == status, host


def test_serves_until_interrupted(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Địa chỉ mở bằng trình duyệt là của chính máy chủ này; Ctrl+C là cách dừng bình thường."""
    pages = []

    def visit(address: str) -> None:
        try:
            with urlopen(address, timeout=30) as page:
                pages.append(page.read())
        finally:
            signal.raise_signal(signal.SIGINT)

    monkeypatch.setattr(webbrowser, "open", visit)
    assert run(monkeypatch, "--data", str(tmp_path), "--port", "0") == 0
    assert [b"ViSearch" in page for page in pages] == [True]


def test_a_busy_port_is_reported(started: dict[str, Any], monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    with socket.create_server(("127.0.0.1", 0)) as other:
        port = other.getsockname()[1]
        message = run(monkeypatch, "--data", str(tmp_path / "kho"), "--port", str(port))
    assert f"Cổng {port} đang có chương trình khác dùng" in str(message)
    assert started["browser"].empty(), "không dẫn người dùng tới chương trình khác"
    assert not (tmp_path / "kho").exists()


def test_a_forbidden_port_is_reported(started: dict[str, Any], monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(socket, "create_server", MagicMock(side_effect=PermissionError(errno.EACCES, "")))
    assert "không cho mở cổng 80." in str(run(monkeypatch, "--data", str(tmp_path), "--port", "80"))


@pytest.mark.parametrize("port", ["abc", "-1", "70000", "80.5", ""])
def test_a_port_must_be_a_number_in_range(
    started: dict[str, Any], monkeypatch: pytest.MonkeyPatch, tmp_path: Path, port: str
) -> None:
    with pytest.raises(SystemExit, match="Cổng mạng phải là số từ 0 đến 65535"):
        run(monkeypatch, "--data", str(tmp_path), f"--port={port}")


def test_an_address_of_another_machine(
    started: dict[str, Any], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    message = run(monkeypatch, "--data", str(tmp_path), "--host", "192.0.2.1")
    assert "không có địa chỉ “192.0.2.1”" in str(message)


def test_an_unusable_folder(tmp_path: Path) -> None:
    """Người dùng thấy một câu nói rõ lý do, không thấy vết lỗi của Python."""
    file = tmp_path / "documents.db"
    file.write_text("Đây không phải cơ sở dữ liệu.", encoding="utf-8")
    for folder, reason in {file: "phải là một thư mục ghi được", tmp_path: "không phải kho của ViSearch"}.items():
        command = [sys.executable, "-m", "visearch", "--port", "0", "--no-browser", "--data", str(folder)]
        done = subprocess.run(command, cwd=ROOT, capture_output=True, encoding="utf-8", timeout=300, check=False)
        assert done.returncode == 1
        assert reason in done.stderr
        assert "Traceback" not in done.stderr


def test_a_store_locked_by_another_program(
    started: dict[str, Any], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(store, "BUSY_SECONDS", 0.1)
    other = sqlite3.connect(tmp_path / "documents.db", isolation_level=None)
    other.execute("BEGIN EXCLUSIVE")
    message = run(monkeypatch, "--data", str(tmp_path), "--port", "0")
    other.close()
    assert "chương trình khác đang khóa" in str(message)


def test_a_database_of_another_application(
    started: dict[str, Any], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    other = sqlite3.connect(tmp_path / "documents.db")
    other.execute("CREATE TABLE documents (name TEXT)")
    other.close()
    assert "không phải kho của ViSearch" in str(run(monkeypatch, "--data", str(tmp_path), "--port", "0"))


def test_a_folder_in_use(started: dict[str, Any], monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    reason = "Kho này đang được một cửa sổ ViSearch khác mở."
    monkeypatch.setattr(program, "create_app", MagicMock(side_effect=LibraryInUse(reason)))
    assert run(monkeypatch, "--data", str(tmp_path), "--port", "0") == reason


def test_help_can_be_saved_to_a_file(monkeypatch: pytest.MonkeyPatch) -> None:
    """Trên Windows, tệp nhận kết quả mặc định dùng bảng mã không có chữ tiếng Việt."""
    file = io.BytesIO()
    monkeypatch.setattr(sys, "stdout", io.TextIOWrapper(file, encoding="cp1252", write_through=True))
    with pytest.raises(SystemExit) as stop:
        run(monkeypatch, "--help")
    assert stop.value.code == 0
    assert "Máy tìm kiếm văn bản tiếng Việt." in file.getvalue().decode()


def test_running_the_package(started: dict[str, Any], monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(sys, "argv", ["visearch", "--data", str(tmp_path), "--port", "0", "--no-browser"])
    with pytest.warns(RuntimeWarning, match="found in sys.modules"), pytest.raises(SystemExit) as stop:
        runpy.run_module("visearch", run_name="__main__")
    assert stop.value.code == 0
