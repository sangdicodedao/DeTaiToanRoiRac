"""R6: dùng thử giao diện trong trình duyệt thật, canh những lỗi mà đọc mã không thấy được.

Cần Node từ bản 22 và Chrome hoặc Edge đã cài sẵn; thiếu thì cả tệp này tự bỏ qua. Trình duyệt nằm ở chỗ
lạ thì chỉ đường bằng biến môi trường VISEARCH_BROWSER.

Riêng phần soi khả năng tiếp cận cần thêm axe-core: `npm pack axe-core@4.14.1`, giải nén, rồi đặt VISEARCH_AXE là
đường dẫn tới axe.min.js.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest

import visearch
from visearch.service import loaders
from visearch.service.app import SAMPLES
from visearch.service.library import Library

from .conftest import JIT_ENABLED

HERE = Path(__file__).parent / "browser"
SCENARIOS = re.findall(
    r"^export async function (\w+)", (HERE / "scenarios.mjs").read_text(encoding="utf-8"), re.MULTILINE
)


def find_browser() -> str | None:
    """Đường dẫn tới Chrome, Edge hoặc Chromium trên Windows, macOS và Linux."""
    if chosen := os.environ.get("VISEARCH_BROWSER"):
        return chosen
    roots = [os.environ.get(name) for name in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA")]
    apps = ["Google/Chrome/Application/chrome.exe", "Microsoft/Edge/Application/msedge.exe"]
    installed = [Path(root) / app for app in apps for root in roots if root]
    installed += [
        Path(f"/Applications/{name}.app/Contents/MacOS/{name}")
        for name in ("Google Chrome", "Microsoft Edge", "Chromium")
    ]
    names = ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge")
    return next((str(path) for path in installed if path.is_file()), None) or next(
        filter(None, map(shutil.which, names)), None
    )


def missing() -> str | None:
    """Vì sao chưa chạy được, hoặc None khi đã đủ mọi thứ."""
    if not JIT_ENABLED:
        return "không biên dịch thì máy chủ trả lời quá chậm"
    if (node := shutil.which("node")) is None:
        return "cần Node 22"
    version = subprocess.run([node, "--version"], check=True, capture_output=True, text=True).stdout
    if int(version.strip("v\n").split(".")[0]) < 22:
        return f"cần Node 22, máy này có {version.strip()}"
    return None if find_browser() else "cần Chrome hoặc Edge, hoặc chỉ đường bằng VISEARCH_BROWSER"


REASON = missing()
pytestmark = pytest.mark.skipif(REASON is not None, reason=REASON or "")
needs_axe = pytest.mark.skipif("VISEARCH_AXE" not in os.environ, reason="cần axe-core, chỉ đường bằng VISEARCH_AXE")


def fill(folder: Path) -> None:
    """Kho thử. Các bài thêm vào không có từ nào của năm truy vấn ví dụ ở trang đầu."""
    library = Library(folder)
    for path in sorted(p for p in SAMPLES.iterdir() if p.suffix in loaders.READERS):
        library.add(path.stem, loaders.load(path.name, path.read_bytes()).text, path.name)
    for i in range(45):
        text = f"Thửa ruộng số {i}. " + "Lúa tốt. " * (i % 7 + 1) + "Gió nhẹ. " * i
        library.add(f"Ruộng lúa {i}", text, f"ruong-{i}.txt")
    diary = [f"Ngày {day}, nắng nhẹ, ra đồng tát nước." for day in range(400)]
    for day in (250, 255, 260, 330, 331, 390):
        diary[day] += " Ghé cối xay cuối làng."
    library.add("Nhật ký đồng áng", "\n".join(diary), "nhat-ky.txt")
    long_name = "BAO_CAO_TONG_KET_NAM_HOC_2025_2026_PHONG_DAO_TAO_VA_CONG_TAC_SINH_VIEN_BAN_CHINH_THUC"
    library.add(long_name, "Lúa đã gặt xong.", f"{long_name}.txt")
    for query in ("lúa", 'lúa 14" gió', "nắng nhẹ"):
        library.store.add_topic(query, "")
    library.save()
    library.close()


@pytest.fixture(scope="module")
def address(tmp_path_factory: pytest.TempPathFactory) -> Iterator[str]:
    """Ứng dụng thật, chạy bằng đúng lệnh mà người dùng gõ, trên một cổng trống."""
    folder = tmp_path_factory.mktemp("kho")
    fill(folder)
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    options = f"-X utf8 -m visearch --port {port} --no-browser --data".split()
    command = [sys.executable, *options, str(folder)]
    with subprocess.Popen(command, cwd=Path(visearch.__file__).parents[1]) as server:
        try:
            address = f"http://127.0.0.1:{port}"
            wait_for(address, server)
            yield address
        finally:
            server.terminate()


def wait_for(address: str, server: subprocess.Popen[bytes]) -> None:
    """Chờ máy chủ trả lời và từ điển chịu lỗi gõ dựng xong."""
    for _ in range(600):
        assert server.poll() is None, "máy chủ tự dừng"
        try:
            with urllib.request.urlopen(f"{address}/api/stats") as reply:
                if json.load(reply)["ready"]:
                    return
        except urllib.error.URLError:
            pass
        time.sleep(0.1)
    raise TimeoutError("máy chủ không trả lời")


@contextmanager
def driving(profile: Path, address: str, file: str) -> Iterator[Callable[[str], str | None]]:
    """Mở trình duyệt; đưa ra hàm chạy một tình huống theo tên và trả về lời báo lỗi, hoặc None khi đạt."""
    command = ["node", str(HERE / "driver.mjs"), str(find_browser()), str(profile), address, file]
    with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, encoding="utf-8") as driver:
        assert driver.stdin and driver.stdout
        commands, answers = driver.stdin, driver.stdout
        assert answers.readline() == "sẵn sàng\n", "không mở được trình duyệt"

        def play(name: str) -> str | None:
            assert driver.poll() is None, "trình duyệt đã dừng từ tình huống trước"
            watchdog = threading.Timer(150, driver.kill)
            watchdog.start()
            print(name, file=commands, flush=True)
            answer = answers.readline()
            watchdog.cancel()
            return json.loads(answer)["error"] if answer else "trình duyệt dừng giữa chừng"

        yield play


@pytest.fixture(scope="module")
def play(address: str, tmp_path_factory: pytest.TempPathFactory) -> Iterator[Callable[[str], str | None]]:
    with driving(tmp_path_factory.mktemp("trinh-duyet"), address, "scenarios.mjs") as play:
        yield play


@pytest.mark.parametrize("scenario", SCENARIOS)
def test_scenario(scenario: str, play: Callable[[str], str | None]) -> None:
    if error := play(scenario):
        pytest.fail(error, pytrace=False)


@needs_axe
@pytest.mark.parametrize("screen", ["wideAndLight", "wideAndDark", "narrowAndLight", "narrowAndDark"])
def test_accessibility(screen: str, address: str, tmp_path: Path) -> None:
    with driving(tmp_path, address, "accessibility.mjs") as play:
        if error := play(screen):
            pytest.fail(error, pytrace=False)
