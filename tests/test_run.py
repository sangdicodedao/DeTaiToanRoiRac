"""R7: ``python run.py`` tự dựng môi trường, dù lần trước bị dừng giữa chừng hay lệnh python là bản không dùng được."""

from __future__ import annotations

import shutil
import subprocess
import sys
import venv
from pathlib import Path

import pytest

import run

pytest.importorskip("ensurepip", reason="bản Python này thiếu phần tạo môi trường riêng")

BROKEN = [sys.executable, "-c", "raise SystemExit(1)"]


@pytest.fixture
def project(tmp_path: Path) -> Path:
    """Dự án trống: đúng tệp run.py, không cần gói nào, ứng dụng chỉ in lại các tham số nhận được."""
    folder = tmp_path / "Bài nộp"
    (folder / "visearch").mkdir(parents=True)
    (folder / "visearch" / "__main__.py").write_text("import sys; print(*sys.argv[1:])", encoding="utf-8")
    for name in ("requirements.txt", "constraints.txt"):
        (folder / name).touch()
    shutil.copy(run.__file__, folder)
    return folder


def test_a_launch_after_an_interrupted_one(project: Path) -> None:
    environment = project / ".venv"
    venv.create(environment, with_pip=False)  # lần trước dừng khi đã có Python mà chưa có pip
    leftover = environment / "cu.txt"
    leftover.touch()
    installing = "Đang cài đặt, chỉ làm một lần. Cần Internet và vài phút…\n"
    for output in (installing + "--port 9000\n", "--port 9000\n"):
        command = [sys.executable, str(project / "run.py"), "--port", "9000"]
        done = subprocess.run(command, capture_output=True, encoding="utf-8")
        assert (done.returncode, done.stdout) == (0, output), done.stderr
    assert not leftover.exists()  # phần dở dang có thể là của một bản Python khác nên phải dựng lại từ đầu


def test_an_unusable_python_gives_way_to_another(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(run, "PYTHONS", [["khong-co-lenh-nay"], BROKEN, [sys.executable]])
    assert run.find_python() == [sys.executable]


@pytest.mark.parametrize(
    ("works", "advice"), [("", "cần Python 3.12 trở lên"), (run.SUITABLE, "sudo apt install python3-venv")]
)
def test_what_to_install_when_no_python_will_do(works: str, advice: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(run, "runs", lambda python, code: code == works)
    with pytest.raises(SystemExit, match=advice):
        run.find_python()
