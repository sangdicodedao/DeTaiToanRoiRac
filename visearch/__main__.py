"""Chạy ứng dụng bằng một lệnh (R7): ``python -m visearch``."""

from __future__ import annotations

import argparse
import errno
import io
import logging
import os
import socket
import sqlite3
import sys
import threading
import webbrowser
from pathlib import Path

import uvicorn

from .service.app import LOCAL_HOSTS, create_app
from .service.library import LibraryInUse


def main() -> int | str:
    """Trả về mã thoát, hoặc lời báo lỗi: ``sys.exit`` in lời đó rồi thoát với mã 1."""
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):  # trên Windows, tệp nhận kết quả mặc định không ghi được dấu
            stream.reconfigure(encoding="utf-8")
    args = _arguments()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    try:
        return _serve(args)
    except KeyboardInterrupt:
        return 0


def _arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="visearch", description="Máy tìm kiếm văn bản tiếng Việt.")
    parser.add_argument(
        "--data",
        type=Path,
        default=Path(os.environ.get("VISEARCH_DATA", "data/kho")),
        help="thư mục chứa kho tài liệu và chỉ mục (mặc định: data/kho)",
    )
    parser.add_argument("--host", default="127.0.0.1", help="địa chỉ lắng nghe (mặc định: 127.0.0.1)")
    parser.add_argument("--port", type=_port, default=8000, help="cổng mạng, 0 là để máy tự chọn (mặc định: 8000)")
    parser.add_argument(
        "--allow-host",
        action="append",
        default=[],
        metavar="TÊN",
        help="tên máy được phép truy cập ngoài localhost; dùng khi mở cho mạng nội bộ",
    )
    parser.add_argument("--no-browser", action="store_true", help="không tự mở trình duyệt")
    return parser.parse_args()


def _port(text: str) -> int:
    if text.isdecimal() and int(text) <= 65535:
        return int(text)
    raise SystemExit(f"Cổng mạng phải là số từ 0 đến 65535, không phải “{text}”.")


def _serve(args: argparse.Namespace) -> int | str:
    """Mở cổng, mở kho, rồi mới báo địa chỉ: người dùng không bị dẫn tới chương trình khác đang giữ cổng đó."""
    try:
        family = socket.AF_INET6 if ":" in args.host else socket.AF_INET
        listener = socket.create_server((args.host, args.port), family=family)
    except OSError as error:
        if error.errno == errno.EADDRINUSE:
            reason = f"Cổng {args.port} đang có chương trình khác dùng, có thể là một cửa sổ ViSearch mở sẵn."
        elif error.errno == errno.EACCES:
            reason = f"Hệ điều hành không cho mở cổng {args.port}."
        else:
            return f"Máy này không có địa chỉ “{args.host}”. Hãy kiểm tra lại --host."
        return f"{reason} Hãy thêm --port 0 để máy tự chọn cổng trống."
    with listener:
        host, port = listener.getsockname()[:2]
        host = {"0.0.0.0": "127.0.0.1", "::": "::1"}.get(host, host)  # hai địa chỉ này không mở bằng trình duyệt được
        host = f"[{host}]" if ":" in host else host
        try:
            app = create_app(args.data, (*LOCAL_HOSTS, host, *args.allow_host))
        except LibraryInUse as error:
            return str(error)
        except (OSError, sqlite3.DatabaseError) as error:
            return _why_not_opened(args.data, error)
        address = f"http://{host}:{port}"
        logging.getLogger("visearch").info("ViSearch đang chạy tại %s (nhấn Ctrl+C để dừng)", address)
        if not args.no_browser:
            threading.Thread(target=webbrowser.open, args=[address], daemon=True).start()
        uvicorn.Server(uvicorn.Config(app, log_level="warning")).run(sockets=[listener])
    return 0


def _why_not_opened(folder: Path, error: OSError | sqlite3.DatabaseError) -> str:
    """Lý do không mở được kho, kèm việc người dùng cần làm."""
    match getattr(error, "sqlite_errorcode", sqlite3.SQLITE_CANTOPEN) & 0xFF:  # byte thấp là loại lỗi của SQLite
        case sqlite3.SQLITE_BUSY:
            return f"Một chương trình khác đang khóa tệp documents.db trong “{folder}”. Hãy đóng nó rồi chạy lại."
        case sqlite3.SQLITE_ERROR | sqlite3.SQLITE_CORRUPT | sqlite3.SQLITE_NOTADB:
            return f"Tệp documents.db trong “{folder}” bị hỏng hoặc không phải kho của ViSearch."
        case _:
            return f"Không mở được kho ở “{folder}”. Đường dẫn này phải là một thư mục ghi được."


if __name__ == "__main__":
    sys.exit(main())
