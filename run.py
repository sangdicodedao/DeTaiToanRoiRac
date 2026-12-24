"""Chạy ViSearch bằng một lệnh: python run.py

Lần đầu, tệp này tạo môi trường riêng trong thư mục .venv và cài các gói trong requirements.txt (cần Internet).
Các lần sau thì chạy ngay. Tham số được chuyển cho ứng dụng, ví dụ: python run.py --port 9000 --data data/viwiki
"""

import os
import subprocess
import sys
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ENVIRONMENT = ROOT / ".venv"
PYTHON = ENVIRONMENT / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
INSTALLED = ENVIRONMENT / "da-cai.txt"  # chép lại danh sách gói sau khi cài xong; khác đi thì cài lại


def install() -> None:
    files = [ROOT / "requirements.txt", ROOT / "constraints.txt"]
    wanted = "\n".join(file.read_text(encoding="utf-8") for file in files)
    if INSTALLED.exists() and INSTALLED.read_text(encoding="utf-8") == wanted:
        return
    print("Đang cài đặt, chỉ làm một lần. Cần Internet và vài phút…", flush=True)
    if not PYTHON.exists():
        venv.create(ENVIRONMENT, with_pip=True)
    pip = [str(PYTHON), "-m", "pip", "install", "--disable-pip-version-check", "--quiet"]
    subprocess.run([*pip, "-r", str(files[0]), "-c", str(files[1])], check=True)
    INSTALLED.write_text(wanted, encoding="utf-8")


def main() -> int | str:
    if sys.version_info < (3, 12):  # noqa: UP036, người dùng có thể mở tệp này bằng Python cũ hơn
        return f"ViSearch cần Python 3.12 trở lên, máy đang dùng {sys.version.split()[0]}. Tải tại https://python.org"
    try:
        install()
        return subprocess.run([str(PYTHON), "-X", "utf8", "-m", "visearch", *sys.argv[1:]], cwd=ROOT).returncode
    except subprocess.CalledProcessError:
        return "Cài đặt không thành công. Hãy kiểm tra kết nối Internet rồi chạy lại."
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
