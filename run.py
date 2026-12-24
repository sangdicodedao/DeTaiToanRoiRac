"""Chạy ViSearch bằng một lệnh: python run.py

Lần đầu, tệp này tạo môi trường riêng trong thư mục .venv và cài các gói trong requirements.txt (cần Internet).
Các lần sau thì chạy ngay. Tham số được chuyển cho ứng dụng, ví dụ: python run.py --port 9000 --data data/viwiki
"""

from __future__ import annotations  # để bản Python đời cũ cũng mở được tệp này

import io
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ENVIRONMENT = ROOT / ".venv"
PYTHON = ENVIRONMENT / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
PIP = ENVIRONMENT / ("Scripts/pip.exe" if os.name == "nt" else "bin/pip")
INSTALLED = ENVIRONMENT / "da-cai.txt"  # chép lại danh sách gói sau khi cài xong; khác đi thì cài lại

# Bản Python mở tệp này có thể quá cũ, hoặc là bản 32 bit hay bản của MSYS2 trên Windows, tức những bản không có
# sẵn gói Numba. Khi đó tìm một bản khác trên máy để dựng môi trường.
VERSIONS = ("3.13", "3.12", "3.14", "3.15")
PYTHONS = [
    [sys.executable],
    *(["py", f"-{v}"] for v in VERSIONS),
    # Phải ghi cả ".exe": Windows coi ".13" trong "python3.13" là phần mở rộng nên không tự thêm.
    *([f"python{v}" + (".exe" if os.name == "nt" else "")] for v in VERSIONS),
]
SUITABLE = (
    "import os, sys, sysconfig; sys.exit(sys.version_info < (3, 12) or "
    "os.name == 'nt' and not sysconfig.get_platform().startswith('win-'))"
)


def runs(python: list[str], code: str) -> bool:
    try:
        return subprocess.run([*python, "-c", code], capture_output=True).returncode == 0
    except OSError:  # máy không có lệnh này
        return False


def find_python() -> list[str]:
    """Lệnh mở bản Python đầu tiên dựng được môi trường."""
    lacking = False
    for python in PYTHONS:
        if runs(python, SUITABLE):
            if runs(python, "import ensurepip"):
                return python
            lacking = True  # Ubuntu và Debian để phần này ở một gói riêng
    if lacking:
        sys.exit("Python trên máy này thiếu phần tạo môi trường riêng. Hãy chạy: sudo apt install python3-venv")
    sys.exit("ViSearch cần Python 3.12 trở lên, bản 64 bit. Tải tại https://python.org")


def install() -> None:
    files = [ROOT / "requirements.txt", ROOT / "constraints.txt"]
    wanted = "\n".join(file.read_text(encoding="utf-8") for file in files)
    if INSTALLED.exists() and INSTALLED.read_text(encoding="utf-8") == wanted:
        return
    print("Đang cài đặt, chỉ làm một lần. Cần Internet và vài phút…", flush=True)
    if not PIP.exists():  # chưa có gì, hoặc lần trước dừng giữa chừng và phần dở dang là của một bản Python khác
        subprocess.run([*find_python(), "-m", "venv", "--clear", str(ENVIRONMENT)], check=True)
    pip = [str(PYTHON), "-m", "pip", "install", "--disable-pip-version-check", "--quiet"]
    subprocess.run([*pip, "-r", str(files[0]), "-c", str(files[1])], check=True)
    INSTALLED.write_text(wanted, encoding="utf-8")


def main() -> int | str:
    try:
        install()
        return subprocess.run([str(PYTHON), "-X", "utf8", "-m", "visearch", *sys.argv[1:]], cwd=ROOT).returncode
    except subprocess.CalledProcessError:
        return "Cài đặt không thành công, lý do ở các dòng trên. Nếu do mất mạng, hãy kết nối lại rồi chạy lại."
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(encoding="utf-8")
    sys.exit(main())
